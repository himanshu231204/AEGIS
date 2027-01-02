# Glossary

| Term | Meaning in mutex-ai |
| --- | --- |
| ADK | Google Agent Development Kit, the execution framework for all 17 roles |
| A2A | Agent2Agent, the authenticated peer protocol using HTTP+JSON even on one host |
| Agent Card | A peer description whose location, identity and digest require verification |
| MCP | Model Context Protocol, the typed tool boundary with independent authorization |
| C0 | Commander that routes operations cases to Blue or Purple |
| B0, P0, R0 | Blue investigation, Purple review and isolated Red evaluation coordinators |
| Graph | One coordinator's deterministic routing and joining logic. Peer calls still use A2A |
| Zone | Operations or lab, with separate identities, databases and network authority |
| Case revision | Immutable investigation snapshot used to reject outdated work |
| Grant | Expiring permission limited to a task, resource and operation |
| Lease and fence | Temporary worker ownership and the generation checked before a commit |
| Receipt | Durable record used to reconcile a committed effect across retries |
| Coverage | Evidence freshness relative to the expected asset register |
| Session | ADK state for a bounded task. Durable memory requires separate review |
| LiteLLM | Planned gateway for routing approved model aliases |
| Jev | Optional shadow decision model with no live authorization authority |
| SLI, SLO and SLA | Measured indicator, internal objective and external commitment |
| RTO and RPO | Recovery time objective and recovery point objective |
| SBOM | Software bill of materials for a specific build |

See [roles](teams.md), [A2A](a2a.md), [policy](policy.md) and [execution](supervisor.md) for detailed contracts.
