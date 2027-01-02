# mutex-ai

Guarded runtime for scoped, multi-agent security investigations, built on Google ADK, A2A and MCP.

> **Pre-alpha development snapshot.** It supports offline and local development only. No production agents, live models or hosted service are included. Interfaces change without notice. Do not connect it to live systems.

The package contains the guarded ADK application factory and safety plugins, the PostgreSQL policy service, supervisor and case service, remote cancellation, a signed sign-in connector, typed contracts and SQL migrations.

```bash
pip install --pre mutex-ai
python -m mutex_ai check
```

Python 3.12 is required. Dependencies are pinned, so install it in its own virtual environment. Settings use the `MUTEX_AI_` prefix and are read from the environment or a `.env` file in the current directory.

See the [documentation](https://github.com/himanshu231204/mutex-ai/blob/main/docs/README.md), [release gates](https://github.com/himanshu231204/mutex-ai/blob/main/docs/production-readiness.md) and [security policy](https://github.com/himanshu231204/mutex-ai/blob/main/SECURITY.md).

Licensed under Apache 2.0.
