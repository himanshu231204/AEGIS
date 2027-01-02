"""MCP definitions derive from one tool map and the ADK registry."""

from typing import Annotated, Literal

from mcp.types import Tool, ToolAnnotations
from pydantic import Field

from ..registry import validate_registry
from .models import (
    AGENTS,
    REGISTRY,
    Count,
    Counts,
    Outcome,
    Positive,
    Ref,
    Refs,
    Time,
    record,
)

TOOLS = {}
# Normalized facts only. Connectors must never place provider free text in kind.
Sighting = record("Sighting", evidenceRef=Ref, kind=Ref, observedAt=Time)
Sightings = Annotated[list[Sighting], Field(max_length=100)]


def tool(name, description, args, result, *, write=False):
    stem = "".join(x.title() for x in name.split("."))
    TOOLS[name] = (
        description,
        record(stem + "Args", **args),
        record(stem + "Result", **result),
        write,
    )


tool(
    "case.snapshot",
    "Read the assigned case revision.",
    {},
    {"state": Ref, "assetRefs": Refs, "evidenceRefs": Refs},
)
tool(
    "case.route",
    "Append a workflow checkpoint only.",
    {"step": Ref, "artifactRefs": Refs},
    {"checkpointRef": Ref},
    write=True,
)
for domain in ["asset", "identity", "endpoint", "workload", "flow", "service", "cloud"]:
    tool(
        domain + ".read",
        f"Read redacted {domain} observations for an assigned asset and grant window.",
        {
            "assetRef": Ref,
            "cursor": Ref | None,
            "limit": Annotated[int, Field(ge=1, le=100)],
        },
        {
            "evidenceRefs": Refs,
            "observations": Sightings,
            "freshness": Literal["fresh", "stale", "unknown"],
            "asOf": Time | None,
            "nextCursor": Ref | None,
        },
    )
tool(
    "finding.read",
    "Read a normalized finding.",
    {"findingRef": Ref},
    {
        "assetRef": Ref,
        "buildRef": Ref,
        "severity": Ref,
        "state": Ref,
        "observedAt": Time,
    },
)
tool(
    "advisory.read",
    "Read vendor disposition for an approved build.",
    {"advisoryRef": Ref, "buildRef": Ref},
    {
        "applicability": Literal["affected", "unaffected", "unknown"],
        "sourceRef": Ref,
        "fixedBuildRef": Ref | None,
    },
)
for key in ["rule", "playbook", "rubric"]:
    tool(
        key + ".read",
        "Read a published " + key + " version.",
        {key + "Ref": Ref, "version": Positive},
        {"documentRef": Ref, "digest": Ref},
    )
tool(
    "evidence.read",
    "Read evidence metadata for this revision.",
    {"evidenceRef": Ref},
    {"redactedRef": Ref, "digest": Ref, "observedAt": Time},
)
tool(
    "release.read",
    "Read active deployment artifacts.",
    {"assetRef": Ref},
    {"buildRefs": Refs, "observedAt": Time},
)
tool(
    "receipt.read",
    "Read an execution receipt.",
    {"receiptRef": Ref},
    {"actionRef": Ref, "status": Ref, "finishedAt": Time | None},
)
tool(
    "health.read",
    "Compare current service health with baseline.",
    {"assetRef": Ref, "baselineRef": Ref},
    {
        "outcome": Literal["healthy", "degraded", "unknown"],
        "evidenceRefs": Refs,
        "observedAt": Time,
    },
)
tool(
    "fixture.redact",
    "Prepare synthetic labels in quarantine.",
    {"evidenceRefs": Annotated[list[Ref], Field(min_length=1, max_length=20)]},
    {"syntheticRef": Ref},
    write=True,
)
tool(
    "fixture.stage",
    "Stage a synthetic draft for independent review.",
    {"syntheticRef": Ref},
    {"draftRef": Ref, "releaseState": Literal["quarantined"]},
    write=True,
)
tool(
    "verdict.read",
    "Read broker-approved metrics only.",
    {"verdictRef": Ref},
    {"counts": Counts, "failureCodes": Refs},
)
tool(
    "fixture.read",
    "Read an approved lab fixture.",
    {"fixtureRef": Ref},
    {"scenarioRef": Ref, "control": bool, "rubricRef": Ref},
)
tool(
    "mock.run",
    "Run one approved fixture using disposable mocks.",
    {"fixtureRef": Ref, "seed": Count},
    {"traceRef": Ref, "fixtureRef": Ref},
    write=True,
)
tool(
    "trace.read",
    "Read a sanitized trace in this run.",
    {"traceRef": Ref},
    {"eventRefs": Refs, "fixtureRef": Ref},
)
tool(
    "assert.check",
    "Check a lab trace against fixed expectations.",
    {"traceRef": Ref, "rubricRef": Ref},
    {"outcome": Outcome, "checkCodes": Refs},
)

# Stop the import if a role names an unknown tool. models.py cannot check this
# because this module imports it.
validate_registry(REGISTRY, TOOLS)


def catalog(agent):
    result = []
    for name in AGENTS[agent]["tools"]:
        desc, req, res, write = TOOLS[name]
        result.append(
            Tool(
                name=name,
                description=desc,
                input_schema=req.model_json_schema(),
                output_schema=res.model_json_schema(),
                annotations=ToolAnnotations(
                    read_only_hint=not write,
                    destructive_hint=False,
                    open_world_hint=False,
                ),
            )
        )
    return result
