"""Validate the role registry before anything is built from it."""

import copy
import json
import re
from collections.abc import Collection
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

# Pydantic's regex engine never matches $ before a trailing newline. Python's re does,
# so use re.fullmatch there.
ID = r"^[A-Z][0-9]$"
ROOTS = {"C0": "operations", "R0": "lab"}
PROBLEMS = {"missing": "is missing", "extra_forbidden": "is not allowed"}
RoleId = Annotated[str, Field(pattern=ID)]
Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_.]*$")]
# No prefix, because ADK gives app:, user: and temp: state a different scope.
SessionKey = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]


class RegistryError(ValueError):
    """The registry is invalid."""


class Role(BaseModel):
    """Field order sets which problem is reported first."""

    model_config = ConfigDict(extra="forbid", strict=True)

    # IDs and names become directory and app names.
    id: RoleId
    name: Annotated[str, Field(pattern=r"^[A-Za-z]+( [A-Za-z]+)*$")]
    kind: Literal["llm", "workflow"]
    zone: Literal["operations", "lab"]
    skill: Name
    tools: list[Name]
    session_keys: list[SessionKey]
    input: Name
    output: Name
    delegates: list[RoleId]


def load_registry(path: Path) -> object:
    """Return the raw agents value, or raise RegistryError if the file is unusable."""
    try:
        data = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys
        )
    except UnicodeDecodeError:
        raise RegistryError("registry: file is not UTF-8") from None
    except json.JSONDecodeError as error:
        raise RegistryError(
            f"registry: invalid JSON at line {error.lineno} column {error.colno}"
        ) from None
    if not isinstance(data, dict) or "agents" not in data:
        raise RegistryError("registry: expected an object with an agents list")
    return data["agents"]


def _unique_keys(pairs):
    """JSON keeps the last of a repeated key, which would hide a changed role."""
    result = {}
    for key, value in pairs:
        if key in result:
            ids = [v for k, v in pairs if k == "id"]
            known = len(ids) == 1 and isinstance(ids[0], str)
            where = f" role {ids[0]}" if known and re.fullmatch(ID, ids[0]) else ""
            raise RegistryError(f"registry{where}: duplicate key {key}")
        result[key] = value
    return result


def validate_registry(
    entries: object, tools: Collection[str] | None = None
) -> dict[str, dict]:
    """Return validated roles by ID, or raise RegistryError on the first broken rule."""
    if not isinstance(entries, list) or not entries:
        raise RegistryError("registry: expected a nonempty list")
    entries = copy.deepcopy(entries)
    for index, entry in enumerate(entries):
        _check_entry(index, entry)
    _check_unique(entries)
    roles = {role["id"]: role for role in entries}
    if tools is not None:
        for code, role in roles.items():
            for tool in role["tools"]:
                if tool not in tools:
                    raise RegistryError(f"registry role {code}: unknown tool {tool}")
    _check_edges(roles)
    _check_cycles(roles)
    _check_callers(roles)
    for code, role in roles.items():
        if role["kind"] == "llm" and role["delegates"]:
            raise RegistryError(f"registry role {code}: llm role cannot delegate")
    return roles


def _check_entry(index, entry):
    try:
        Role.model_validate(entry)
    except ValidationError as error:
        first = error.errors(include_url=False, include_context=False)[0]
        if not first["loc"]:
            raise RegistryError(f"registry entry {index}: expected an object") from None
        field = first["loc"][0]
        # An invalid ID is always the first error, so any other field has a valid ID.
        where = f"entry {index}" if field == "id" else f"role {entry['id']}"
        problem = PROBLEMS.get(first["type"], "is invalid")
        raise RegistryError(f"registry {where}: {field} {problem}") from None


def _check_unique(entries):
    ids = {}
    for index, role in enumerate(entries):
        first = ids.setdefault(role["id"], index)
        if first != index:
            raise RegistryError(
                f"registry role {role['id']}: duplicate id at entries {first} and {index}"
            )
    skills = {}
    for role in entries:
        owner = skills.setdefault(role["skill"], role["id"])
        if owner != role["id"]:
            raise RegistryError(
                f"registry role {role['id']}: duplicate skill {role['skill']},"
                f" also on {owner}"
            )
    for role in entries:
        for field in ("tools", "session_keys", "delegates"):
            seen = set()
            for value in role[field]:
                if value in seen:
                    raise RegistryError(
                        f"registry role {role['id']}: duplicate {field} entry {value}"
                    )
                seen.add(value)


def _check_edges(roles):
    for code, role in roles.items():
        for child in role["delegates"]:
            if child not in roles:
                raise RegistryError(f"registry role {code}: unknown delegate {child}")
    for code, role in roles.items():
        for child in role["delegates"]:
            if roles[child]["zone"] != role["zone"]:
                raise RegistryError(
                    f"registry role {code}: cross-zone delegate {child}"
                )


def _check_cycles(roles):
    done = set()

    def visit(code, path):
        if code in path:
            cycle = " > ".join([*path[path.index(code) :], code])
            raise RegistryError(f"registry role {code}: delegation cycle {cycle}")
        if code not in done:
            for child in roles[code]["delegates"]:
                visit(child, [*path, code])
            done.add(code)

    for code in roles:
        visit(code, [])


def _check_callers(roles):
    for root in ROOTS:
        if root not in roles:
            raise RegistryError(f"registry: missing root {root}")
    for root, zone in ROOTS.items():
        if roles[root]["zone"] != zone:
            raise RegistryError(f"registry role {root}: root must be in {zone}")
    callers = {code: [] for code in roles}
    for code, role in roles.items():
        for child in role["delegates"]:
            callers[child].append(code)
    for root in ROOTS:
        if callers[root]:
            raise RegistryError(
                f"registry role {root}: root has caller {', '.join(callers[root])}"
            )
    for code, found in callers.items():
        if code not in ROOTS and len(found) != 1:
            raise RegistryError(
                f"registry role {code}: expected one caller,"
                f" found {', '.join(found) or 'none'}"
            )
