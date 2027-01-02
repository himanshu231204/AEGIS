# Configuration reference

[Settings](../aegis_runtime/config.py) are immutable after validation. The [CLI](../aegis_runtime/__main__.py) check command reads the repository .env with environment overrides. It validates configuration without connecting to PostgreSQL. Start with [.env.example](../.env.example). Neither production nor live inference is supported.

## Runtime settings

| Variable | Default | Accepted values and constraints |
| --- | --- | --- |
| AEGIS_PROFILE | offline | offline or development |
| AEGIS_ZONE | operations | operations or lab |
| AEGIS_MODEL | offline | offline only |
| AEGIS_ISSUER | unset | Development requires https://ZONE.localhost with the selected zone substituted |
| AEGIS_AUDIENCE | unset | Development requires aegis:ZONE:agent for the same zone |
| AEGIS_CARDS | {} | JSON object keyed by registered same-zone role. Each pin has url and a 64-character lowercase hexadecimal digest |
| AEGIS_DATABASE_DSN | unset | Secret local PostgreSQL connection string. Development requires host, port, dbname, user and password only |
| AEGIS_TIMEOUT_SECONDS | 60 | Integer from 1 to 60 |
| AEGIS_MAX_TOOLS | 8 | Integer from 0 to 100 |
| AEGIS_MAX_MODELS | 6 | Integer from 0 to 100 |
| AEGIS_LOG_LEVEL | INFO | INFO, WARNING or ERROR |

Offline forbids a DSN, issuer, audience and nonempty cards. Development cards require HTTPS on the zone localhost name at `/ROLE/.well-known/agent-card.json` with no user information, query or fragment. Missing pins deny lookup. Configuration validation alone does not authenticate a peer.

Development uses 127.0.0.1 with aegis_operations on 55431 or aegis_lab on 55432. Database commands take an explicit zone and construct local settings with [generated passwords](secrets-management.md). Do not store credentials in examples.

## Test-only controls

| Variable | Scope |
| --- | --- |
| AEGIS_TEST_ADMIN_DSN | Disposable PostgreSQL administrator access for integration tests only |
| AEGIS_BENCHMARK | Set to 1 by the integration and benchmark targets |
| AEGIS_FAILOVER_SSH | Optional trusted test host alias for the [independent worker exercise](distributed-execution.md) |

Keep these out of .env. Run `make smoke` for an offline configuration and SDK check.
