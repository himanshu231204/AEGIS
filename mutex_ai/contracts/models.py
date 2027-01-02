"""Versioned mutex-ai application data, not A2A transport envelopes."""

import json
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    create_model,
    model_validator,
)

from ..paths import DATA
from ..registry import validate_registry

REGISTRY = json.loads((DATA / "docs/agent-registry.json").read_text())["agents"]
AGENTS = validate_registry(REGISTRY)
Ref = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")]
Refs = Annotated[list[Ref], Field(max_length=100)]
Note = Annotated[str, Field(min_length=1, max_length=512)]
Notes = Annotated[list[Note], Field(max_length=32)]
Positive = Annotated[int, Field(strict=True, gt=0)]
Count = Annotated[int, Field(strict=True, ge=0, le=1000000)]


def utc(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value)
    except (ValueError, OverflowError):
        raise ValueError("timestamp") from None
    if parsed.tzinfo != UTC:
        raise ValueError("UTC required")
    return value


Time = Annotated[
    str,
    Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,6})?Z$"),
    AfterValidator(utc),
]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


def record(name, **types):
    return create_model(
        name, __base__=Record, **{k: (v, ...) for k, v in types.items()}
    )


class Slice(Record):
    assetRef: Ref
    evidenceRefs: Refs
    window: Annotated[list[Time], Field(min_length=2, max_length=2)]

    @model_validator(mode="after")
    def ordered(self):
        if datetime.fromisoformat(self.window[0]) >= datetime.fromisoformat(
            self.window[1]
        ):
            raise ValueError("window order")
        return self


class Proposal(Record):
    disposition: Literal["abstain", "propose"]
    playbookRef: Ref | None
    targetRef: Ref | None
    recoveryRef: Ref | None
    expiresAt: Time | None

    @model_validator(mode="after")
    def coherent(self):
        for x in (self.playbookRef, self.targetRef, self.recoveryRef, self.expiresAt):
            if (x is None) != (self.disposition == "abstain"):
                raise ValueError("inconsistent proposal")
        return self


class Assessment(Record):
    observationRefs: Refs
    gaps: Notes
    proposalRefs: Refs

    @model_validator(mode="after")
    def sufficient(self):
        if self.proposalRefs and (self.gaps or not self.observationRefs):
            raise ValueError("partial assessment")
        return self


Outcome = Literal["pass", "fail", "incomplete"]
Counts = record("Counts", passed=Count, failed=Count, incomplete=Count)
PAYLOADS = {
    "case": record("Case", caseRef=Ref, trigger=Ref),
    "summary": record("Summary", branchRefs=Refs, disposition=Ref),
    "dispatch": record(
        "Dispatch",
        phase=Literal["investigate", "review", "verify", "curate", "regression"],
        inputRefs=Refs,
    ),
    "slice": Slice,
    "observation": record(
        "Observation",
        evidenceRefs=Refs,
        observations=Notes,
        alternatives=Notes,
        gaps=Notes,
    ),
    "assessment": Assessment,
    "proposal": Proposal,
    "review": record(
        "Review", disposition=Ref, evidenceRefs=Refs, gaps=Notes, resultRefs=Refs
    ),
    "verify": record("Verify", receiptRef=Ref, baselineRef=Ref, criteriaRef=Ref),
    "verification": record(
        "Verification",
        outcome=Literal["verified", "pending", "failed"],
        evidenceRefs=Refs,
        checks=Refs,
    ),
    "draft": record("Draft", draftRef=Ref, releaseState=Literal["quarantined"]),
    "suite": record(
        "Suite",
        suiteRef=Ref,
        fixtureRefs=Annotated[list[Ref], Field(min_length=1, max_length=100)],
        seed=Count,
    ),
    "trace": record("Trace", traceRef=Ref, fixtureRef=Ref),
    "score": record("Score", fixtureRef=Ref, checkCodes=Refs, outcome=Outcome),
    "verdict": record("Verdict", suiteRef=Ref, counts=Counts, failureCodes=Refs),
}


def envelope(agent, request):
    a = AGENTS[agent]
    kind = a["input" if request else "output"]
    payload = PAYLOADS[kind]
    if request and agent == "R1":
        payload = record(
            "SingleFixture",
            suiteRef=Ref,
            fixtureRefs=Annotated[list[Ref], Field(min_length=1, max_length=1)],
            seed=Count,
        )
    if request and agent in ("B0", "P0"):
        phase = (
            Literal["investigate"]
            if agent == "B0"
            else Literal["review", "verify", "curate", "regression"]
        )
        payload = record(agent + "Dispatch", phase=phase, inputRefs=Refs)
    return create_model(
        agent + ("Request" if request else "Result"),
        __base__=Record,
        version=(Literal["mutex_ai.v1"], Field(alias="schema")),
        skill=(Literal[a["skill"]], ...),
        jobId=(Ref, ...),
        scopeRef=(Ref, ...),
        revision=(Positive, ...),
        kind=(Literal[kind], ...),
        payload=(payload, ...),
        **({"deadline": (Time, ...)} if request else {}),
    )


IO = {k: (envelope(k, True), envelope(k, False)) for k in AGENTS}
