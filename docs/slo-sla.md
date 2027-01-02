# Service objectives and agreements

No production service agreement exists. The service owner and on-call lead must sign thresholds, observation windows, exclusions and escalation contacts before a pilot. The 60-second local task ceiling is a timeout, not a measured service objective.

| Indicator | Calculation | Required decision |
| --- | --- | --- |
| Investigation availability | Valid admitted investigations returning a usable result before deadline divided by all valid admitted investigations | Minimum ratio, deadline and reporting window |
| Admission health | Authorized requests accepted divided by eligible requests | Allowed rejection rate and peak load |
| Coverage | Assets with current evidence divided by expected assets in the approved register | Minimum fraction and maximum age per source |
| Timeliness | p50, p95 and p99 from admission to terminal outcome, with timeout count | Maximum p95 at named concurrency |
| Reviewer delivery | Time from confirmed urgent signal to human acknowledgement | Maximum delay and secondary contact |
| RTO | Time from disruption to validated service restoration | Maximum duration per zone |
| RPO | Gap from disruption back to the latest consistent recovered commit | Maximum tolerable data loss per store |

Report counts beside ratios. Empty denominators are unknown. Report incomplete evidence and timeouts separately. Include retries in original task latency and count each logical task once. Track rejected admission independently to expose overload.

## Error budget example

For a fictional 99.5% objective over 10,000 eligible investigations the budget is 50 unsuccessful investigations. At 40 failures, 80% is consumed. At exhaustion pause expansion and review reliability with the service owner. Integrity violations always stop rollout regardless of remaining budget.

Record the approved targets, workload, reporting interval, maintenance rules, owner and review date in the restricted release record. Revisit after material load or topology changes. Publish an SLA only after measured results and explicit service commitments are approved.
