# Configuration reference

[Settings](../mutex_ai/config.py) are immutable after validation. The [CLI](../mutex_ai/__main__.py) check command reads the repository .env with environment overrides. It validates configuration without connecting to PostgreSQL. Start with [.env.example](../.env.example). Neither production nor live inference is supported.

## Runtime settings

| Variable | Default | Accepted values and constraints |
| --- | --- | --- |
| MUTEX_AI_PROFILE | offline | offline or development |
| MUTEX_AI_ZONE | operations | operations or lab |
| MUTEX_AI_MODEL | offline | offline only |
| MUTEX_AI_ISSUER | unset | Development requires https://ZONE.localhost with the selected zone substituted |
| MUTEX_AI_AUDIENCE | unset | Development requires mutex_ai:ZONE:agent for the same zone |
| MUTEX_AI_CARDS | {} | JSON object keyed by registered same-zone role. Each pin has url and a 64-character lowercase hexadecimal digest |
| MUTEX_AI_DATABASE_DSN | unset | Secret local PostgreSQL connection string. Development requires host, port, dbname, user and password only |
| MUTEX_AI_TIMEOUT_SECONDS | 60 | Integer from 1 to 60 |
| MUTEX_AI_MAX_TOOLS | 8 | Integer from 0 to 100 |
| MUTEX_AI_MAX_MODELS | 6 | Integer from 0 to 100 |
| MUTEX_AI_LOG_LEVEL | INFO | INFO, WARNING or ERROR |

Offline forbids a DSN, issuer, audience and nonempty cards. Development cards require HTTPS on the zone localhost name at `/ROLE/.well-known/agent-card.json` with no user information, query or fragment. Missing pins deny lookup. Configuration validation alone does not authenticate a peer.

Development uses 127.0.0.1 with mutex_ai_operations on 55431 or mutex_ai_lab on 55432. Database commands take an explicit zone and construct local settings with [generated passwords](secrets-management.md). Do not store credentials in examples.

## Test-only controls

| Variable | Scope |
| --- | --- |
| MUTEX_AI_TEST_ADMIN_DSN | Disposable PostgreSQL administrator access for integration tests only |
| MUTEX_AI_BENCHMARK | Set to 1 by the integration and benchmark targets |
| MUTEX_AI_FAILOVER_SSH | Optional trusted test host alias for the [independent worker exercise](distributed-execution.md) |

Keep these out of .env. Run `make smoke` for an offline configuration and SDK check.
