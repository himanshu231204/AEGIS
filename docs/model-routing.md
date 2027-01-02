# Model routing with LiteLLM

[Runtime issue](https://github.com/himanshu231204/mutex-ai/issues/1) · [Role map](model-routing.json) · [ADK runtime](low-level-design.md) · [Decision harness](decision-harness.md)

**Architecture decision, 2 January 2027.** mutex-ai uses Google ADK for execution and A2A for delegation. The planned model gateway is LiteLLM. Gemini is optional. No provider, credential or network destination is enabled by this document.

## Resolution

1. The factory loads the [registry](agent-registry.json). Every llm role must resolve to exactly one same-zone profile. Workflow roles C0, B0, P0, P3, P4, R0, R1 and R2 have no chat model.
2. Intersect that profile with tenant policy, data classification, approved region and retention rules. Reject missing grants or empty pools. Never accept a model, base URL or credential from agent input.
3. Bind ADK's Python LiteLlm adapter to a private LiteLLM proxy using a logical alias and a restricted gateway identity. Only the proxy holds upstream credentials. Use separate deployments and network policies for operations and lab. The lab is offline by default.
4. Require tested support for the role's tool calls, structured results, context length and latency budget. Rank eligible deployments by measured task quality, latency and cost. Never silently discard required parameters.
5. Validate returned tool calls and results against the same MCP grants and Pydantic contracts regardless of model. A model switch never changes authorization.

| Alias | Roles | Evaluation focus |
| --- | --- | --- |
| ops.analysis | B1–B4 | Evidence grounding and appropriate abstention |
| ops.planning | B5, P2 | Complete proposals with valid recovery references |
| ops.review | P1, P5 | Unsupported claims and missed regressions |
| lab.quality | R3 | Agreement with reviewed fixture labels |

The JSON file is an mutex-ai role map, not proxy configuration. Bind aliases to concrete versioned deployments in private configuration. Candidate backends include Gemini, GPT, Claude and locally served models. None is presumed interchangeable. An offline double must support the smoke workflow without any provider key.

## Failure and evaluation

Restrict every deployment in an alias pool, including retries and fallback pools, to the same allowed data boundary. If pools differ by tenant or sensitivity, use separate gateway identities and isolated pools. Enforce the restriction inside the proxy as well as the client. No global default or wildcard. Fallbacks start empty.

For a transient timeout or rate limit, allow one bounded retry or equivalent approved fallback within the original deadline. Disable nested retries. Do not switch providers on policy denial, invalid credentials or malformed output. Never replay a tool effect. If no eligible deployment remains, mark the assessment incomplete and notify the reviewer. Preserve mandatory escalation.

Record opaque job ID, policy version, alias, resolved deployment version, route reason, latency, token cost and validation outcome. Keep prompts and evidence out of routing logs. Pin a single deployment during controlled comparisons and record fallback runs separately. Use ADK Eval, local assertions and approved sanitized Langfuse comparisons before changing a binding.

## Jev and release checks

TypeSafe AI Jev remains an optional shadow classifier behind its typed System One interface. No chat fallback may substitute for a Jev Choice result. If unavailable, skip the shadow prediction and preserve the rule baseline.

- Run C0 → B0 → B1 twice with two offline backends behind the same alias. Change only configuration. Verify the same A2A contract and B1 permissions.
- Inject a timeout on a local-only request. Assert zero calls to a hosted provider and zero repeated tool effects.
- Reject unknown aliases, duplicate role bindings, missing model capabilities and lab-to-operations credentials.
- Verify no default Gemini dependency. Test approved live deployments separately before enabling them.

## Integration references

[ADK LiteLLM adapter](https://adk.dev/agents/models/litellm/) · [LiteLLM router](https://docs.litellm.ai/docs/routing) · [Proxy configuration](https://docs.litellm.ai/docs/proxy/configs) · [Jev Choice](https://docs.typesafe.ai/primitives/choice)
