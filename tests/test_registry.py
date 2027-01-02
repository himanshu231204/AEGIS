"""Reject an invalid role registry before anything is built from it."""

import copy
import unittest
from collections import Counter

from mutex_ai.contracts.models import REGISTRY
from mutex_ai.contracts.tools import TOOLS
from mutex_ai.registry import RegistryError, validate_registry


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
}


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

    def test_registry_must_be_a_list(self):
        for entries in (None, {}, "C0", tuple(REGISTRY)):
            with self.subTest(type=type(entries).__name__):
                with self.assertRaises(RegistryError) as caught:
                    validate_registry(entries)
                self.assertEqual(
                    str(caught.exception), "registry: expected a nonempty list"
                )

    def test_unknown_tool_needs_the_tool_names(self):
        change, _ = ISSUE_CASES["unknown tool"]
        self.assertEqual(len(validate_registry(changed(change))), 17)


if __name__ == "__main__":
    unittest.main()
