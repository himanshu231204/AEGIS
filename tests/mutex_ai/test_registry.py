"""Reject an invalid role registry before anything is built from it."""

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import MappingProxyType
from unittest import mock

from google.adk.agents import LlmAgent

from mutex_ai.contracts.models import REGISTRY
from mutex_ai.contracts.tools import TOOLS
from mutex_ai.factory import create
from mutex_ai.paths import DATA, PACKAGE
from mutex_ai.registry import RegistryError, load_registry, validate_registry
from tests.mutex_ai.test_safety import FakeAuthority, LocalModel


def role(entries, code):
    return next(entry for entry in entries if entry["id"] == code)


def changed(change):
    """Return a changed deep copy. The tracked registry is never edited."""
    entries = copy.deepcopy(REGISTRY)
    change(entries)
    return entries


def put(code, field, value):
    return lambda entries: role(entries, code).__setitem__(field, value)


def put_at(index, value):
    return lambda entries: entries.__setitem__(index, value)


def drop(code, field):
    return lambda entries: role(entries, code).pop(field)


def add(code, field, value):
    return lambda entries: role(entries, code)[field].append(value)


def add_role(code, zone, delegates=()):
    def change(entries):
        entries.append(
            {
                **copy.deepcopy(role(entries, "B1")),
                "id": code,
                "zone": zone,
                "skill": f"mutex_ai.{code.lower()}.v1",
                "delegates": list(delegates),
            }
        )

    return change


def both(*changes):
    def change(entries):
        for step in changes:
            step(entries)

    return change


# The five cases named in issue #10.
ISSUE_CASES = {
    "duplicate id": (
        lambda entries: entries.insert(3, copy.deepcopy(entries[2])),
        "registry role B1: duplicate id at entries 2 and 3",
    ),
    "duplicate skill": (
        put("B2", "skill", "mutex_ai.b1.v1"),
        "registry role B2: duplicate skill mutex_ai.b1.v1, also on B1",
    ),
    "unknown tool": (
        add("B1", "tools", "account.disable"),
        "registry role B1: unknown tool account.disable",
    ),
    "cycle": (
        add("B1", "delegates", "B0"),
        "registry role B0: delegation cycle B0 > B1 > B0",
    ),
    "cross-zone edge": (
        add("B0", "delegates", "R1"),
        "registry role B0: cross-zone delegate R1",
    ),
}

STRUCTURE_CASES = {
    "empty list": (list.clear, "registry: expected a nonempty list"),
    "null entry": (put_at(2, None), "registry entry 2: expected an object"),
    "missing id": (drop("B1", "id"), "registry entry 2: id is missing"),
    "malformed id": (put("B1", "id", "../B1"), "registry entry 2: id is invalid"),
    "id with newline": (put("B1", "id", "B1\n"), "registry entry 2: id is invalid"),
    "missing field": (drop("B1", "tools"), "registry role B1: tools is missing"),
    "unknown zone": (put("B1", "zone", "prod"), "registry role B1: zone is invalid"),
    "unknown kind": (put("B1", "kind", "chat"), "registry role B1: kind is invalid"),
    "extra field": (put("B1", "model", "x"), "registry role B1: model is not allowed"),
    "path in name": (put("B1", "name", "../x"), "registry role B1: name is invalid"),
    "text for a list": (
        put("B1", "tools", "asset.read"),
        "registry role B1: tools is invalid",
    ),
    "invalid list item": (add("B1", "tools", 7), "registry role B1: tools is invalid"),
    # Entries 0 and 1 are C0 and B0. Checking rule by rule would report entry 1.
    "lowest entry first": (
        both(put("C0", "zone", "prod"), put_at(1, None)),
        "registry role C0: zone is invalid",
    ),
    "id before other fields": (
        both(put("B1", "zone", "prod"), put("B1", "id", "bad")),
        "registry entry 2: id is invalid",
    ),
}

GRAPH_CASES = {
    "repeated tool": (
        add("B1", "tools", "asset.read"),
        "registry role B1: duplicate tools entry asset.read",
    ),
    "repeated session key": (
        add("B1", "session_keys", "signin_refs"),
        "registry role B1: duplicate session_keys entry signin_refs",
    ),
    "repeated delegate": (
        add("B0", "delegates", "B1"),
        "registry role B0: duplicate delegates entry B1",
    ),
    "unknown delegate": (
        add("B0", "delegates", "B9"),
        "registry role B0: unknown delegate B9",
    ),
    # Rules run in table order, each over the whole registry. C0 comes before B0.
    "unknown delegate before cross-zone": (
        both(add("C0", "delegates", "R1"), add("B0", "delegates", "B9")),
        "registry role B0: unknown delegate B9",
    ),
    "unknown tool before unknown delegate": (
        both(add("B1", "tools", "account.disable"), add("B0", "delegates", "B9")),
        "registry role B1: unknown tool account.disable",
    ),
    "self delegate": (
        add("B1", "delegates", "B1"),
        "registry role B1: delegation cycle B1 > B1",
    ),
    "cycle outside both roots": (
        both(
            add_role("B6", "operations", ["B7"]), add_role("B7", "operations", ["B6"])
        ),
        "registry role B6: delegation cycle B6 > B7 > B6",
    ),
    "missing operations root": (
        lambda entries: entries.remove(role(entries, "C0")),
        "registry: missing root C0",
    ),
    "missing lab root": (
        lambda entries: entries.remove(role(entries, "R0")),
        "registry: missing root R0",
    ),
    "root in the wrong zone": (
        both(put("C0", "delegates", []), put("C0", "zone", "lab")),
        "registry role C0: root must be in operations",
    ),
    "root with a caller": (
        add_role("R4", "lab", ["R0"]),
        "registry role R0: root has caller R4",
    ),
    "second caller": (
        add("P0", "delegates", "B1"),
        "registry role B1: expected one caller, found B0, P0",
    ),
    "orphan role": (
        add_role("B6", "operations"),
        "registry role B6: expected one caller, found none",
    ),
    "specialist with a delegate": (
        both(add_role("B6", "operations"), add("B1", "delegates", "B6")),
        "registry role B1: llm role cannot delegate",
    ),
    "root without a workflow": (
        put("C0", "kind", "llm"),
        "registry role C0: llm role cannot delegate",
    ),
}

NO_AGENTS = "registry: expected an object with an agents list"
FILE_CASES = {
    "missing agents": ("{}", NO_AGENTS),
    "list at the top": ("[]", NO_AGENTS),
    "null at the top": ("null", NO_AGENTS),
    "malformed JSON": ('{"agents": [}', "registry: invalid JSON at line 1 column 13"),
    "repeated agents": (
        '{"agents": [], "agents": []}',
        "registry: duplicate key agents",
    ),
    "repeated id": (
        '{"agents": [{"id": "Z9", "id": "B1"}]}',
        "registry: duplicate key id",
    ),
    "repeated tools": (
        '{"agents": [{"id": "B1", "tools": ["asset.read"], "tools": []}]}',
        "registry role B1: duplicate key tools",
    ),
    "repeated key with a malformed id": (
        '{"agents": [{"id": "../B1", "tools": [], "tools": []}]}',
        "registry: duplicate key tools",
    ),
}


# Blank, padded, multiline, invisible and prefixed text. "\x1c" is whitespace in
# Python but not in the regex engine, and "\u0430" looks like a Latin "a".
BAD_TEXT = (
    *("", " ", "\t\n", "\x1c", "\x00", "\u00a0", "\u200b"),
    *("notes ", " notes", "notes\n", "\nnotes", "no\ntes", "notes\u200b"),
    *("Notes", "1_notes", "_notes", "notes-1", "app:notes", "\u0430notes"),
)


class ValidatorTests(unittest.TestCase):
    def test_current_registry(self):
        before = copy.deepcopy(REGISTRY)
        for tools in (None, TOOLS):
            with self.subTest(tools=tools is not None):
                roles = validate_registry(REGISTRY, tools)
                self.assertEqual(roles, {entry["id"]: entry for entry in REGISTRY})
                self.assertEqual(
                    Counter(entry["zone"] for entry in roles.values()),
                    {"operations": 13, "lab": 4},
                )
        self.assertEqual(REGISTRY, before)

    def test_result_is_a_snapshot(self):
        entries = copy.deepcopy(REGISTRY)
        roles = validate_registry(entries, TOOLS)
        role(entries, "B1")["tools"].clear()
        entries.clear()
        self.assertEqual(roles["B1"]["tools"], ["identity.read", "asset.read"])
        self.assertEqual(len(roles), 17)

    def test_invalid_registries(self):
        for cases in (ISSUE_CASES, STRUCTURE_CASES, GRAPH_CASES):
            for name, (change, message) in cases.items():
                with self.subTest(name):
                    with self.assertRaises(RegistryError) as caught:
                        validate_registry(changed(change), TOOLS)
                    self.assertEqual(str(caught.exception), message)

    def assert_invalid(self, field, value):
        # Without tool names, only the field's own rule can reject a tool.
        for tools in (None, TOOLS):
            with self.subTest(field=field, value=value, tools=tools is not None):
                with self.assertRaises(RegistryError) as caught:
                    validate_registry(changed(put("B1", field, value)), tools)
                self.assertEqual(
                    str(caught.exception), f"registry role B1: {field} is invalid"
                )

    def test_text_must_be_a_plain_name(self):
        for text in BAD_TEXT:
            for field in ("skill", "input", "output"):
                self.assert_invalid(field, text)
            for field in ("tools", "session_keys", "delegates"):
                self.assert_invalid(field, [text])

    def test_session_keys_cannot_use_shared_or_temporary_state(self):
        for key in ("app:notes", "user:notes", "temp:notes", "notes.1"):
            self.assert_invalid("session_keys", [key])

    def test_session_keys_allow_digits_and_single_letters(self):
        keys = ["a", "notes_1"]
        roles = validate_registry(changed(put("B1", "session_keys", keys)), TOOLS)
        self.assertEqual(roles["B1"]["session_keys"], keys)

    def test_padding_cannot_hide_a_duplicate_skill(self):
        self.assert_invalid("skill", "mutex_ai.b2.v1 ")

    def test_registry_must_be_a_list(self):
        # A mapping proxy cannot be copied, so the type is checked first.
        for entries in (None, {}, "C0", tuple(REGISTRY), MappingProxyType({})):
            with self.subTest(type=type(entries).__name__):
                with self.assertRaises(RegistryError) as caught:
                    validate_registry(entries)
                self.assertEqual(
                    str(caught.exception), "registry: expected a nonempty list"
                )

    def test_unknown_tool_needs_the_tool_names(self):
        change, _ = ISSUE_CASES["unknown tool"]
        self.assertEqual(len(validate_registry(changed(change))), 17)


class LoadTests(unittest.TestCase):
    def test_current_file(self):
        self.assertEqual(load_registry(DATA / "docs/agent-registry.json"), REGISTRY)

    def test_invalid_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "registry.json"
            for name, (text, message) in FILE_CASES.items():
                with self.subTest(name):
                    path.write_text(text, encoding="utf-8")
                    with self.assertRaises(RegistryError) as caught:
                        load_registry(path)
                    self.assertEqual(str(caught.exception), message)

    def test_file_must_be_utf8(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "registry.json"
            path.write_bytes(b"\xff\xfe")
            with self.assertRaises(RegistryError) as caught:
                load_registry(path)
            self.assertEqual(str(caught.exception), "registry: file is not UTF-8")


class ImportTests(unittest.TestCase):
    """Import a temporary copy of the package with a changed registry."""

    def run_import(self, module, change=lambda entries: None, text=None):
        if text is None:
            text = json.dumps({"agents": changed(change)})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(
                PACKAGE,
                root / "mutex_ai",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            (root / "docs").mkdir()
            (root / "docs/agent-registry.json").write_text(text, encoding="utf-8")
            code = f"import {module}; print(mutex_ai.__file__)"
            result = subprocess.run(
                [sys.executable, "-c", code],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if result.returncode == 0:
                # Prove the copy was imported, not the installed checkout.
                loaded = Path(result.stdout.strip()).resolve()
                self.assertTrue(loaded.is_relative_to(root.resolve()), loaded)
            return result

    def assert_stopped(self, module, change, message, text=None):
        result = self.run_import(module, change, text)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(
            result.stderr.strip().splitlines()[-1],
            f"mutex_ai.registry.RegistryError: {message}",
        )

    def test_current_registry_imports(self):
        result = self.run_import("mutex_ai.contracts.tools")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_duplicate_id_stops_the_models(self):
        self.assert_stopped("mutex_ai.contracts.models", *ISSUE_CASES["duplicate id"])

    def test_unknown_tool_stops_the_tools(self):
        self.assert_stopped("mutex_ai.contracts.tools", *ISSUE_CASES["unknown tool"])

    def test_validation_runs_before_the_map_is_built(self):
        # Building the map first would raise KeyError instead.
        self.assert_stopped("mutex_ai.contracts.models", *STRUCTURE_CASES["missing id"])

    def test_invalid_file_stops_the_models(self):
        text, message = FILE_CASES["repeated tools"]
        self.assert_stopped("mutex_ai.contracts.models", None, message, text)


class FactoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.authority = FakeAuthority()
        self.built = []

    def builder(self, *names):
        def named(name):
            async def tool():
                """Return nothing."""

            tool.__name__ = name
            return tool

        def build(code, text, route):
            self.built.append(code)
            return LlmAgent(
                name=code,
                model=LocalModel(model=route),
                instruction=text,
                tools=[named(name) for name in names],
            )

        return build

    async def create(self, entries, *names):
        with mock.patch("mutex_ai.factory.REGISTRY", entries):
            return await create(
                "B1",
                zone="operations",
                authority=self.authority,
                builder=self.builder(*names),
            )

    async def test_invalid_registry_builds_nothing(self):
        self.authority.ready = mock.AsyncMock(return_value=True)
        for name, (change, message) in ISSUE_CASES.items():
            with self.subTest(name):
                with self.assertRaises(RegistryError) as caught:
                    await self.create(changed(change), "identity_read")
                self.assertEqual(str(caught.exception), message)
        self.assertEqual(self.built, [])
        self.authority.ready.assert_not_awaited()

    async def test_factory_uses_the_validated_role(self):
        narrowed = changed(
            both(
                put("B1", "tools", ["identity.read"]),
                put("B1", "session_keys", ["signin_refs"]),
            )
        )
        with self.assertRaisesRegex(ValueError, "^unregistered tool$"):
            await self.create(narrowed, "asset_read")
        app = await self.create(narrowed, "identity_read")
        self.assertEqual(app.plugins[0].controls.tools, {"identity.read"})
        self.assertEqual(app.plugins[0].controls.session_keys, {"signin_refs"})

    async def test_change_during_the_build_is_ignored(self):
        entries = copy.deepcopy(REGISTRY)

        async def ready(zone, code):
            role(entries, "B1")["tools"].remove("asset.read")
            return True

        self.authority.ready = ready
        app = await self.create(entries, "identity_read", "asset_read")
        self.assertEqual(role(entries, "B1")["tools"], ["identity.read"])
        self.assertEqual(app.plugins[0].controls.tools, {"identity.read", "asset.read"})


if __name__ == "__main__":
    unittest.main()
