# Agentic coding with Codex, Antigravity and Claude Code

The project ships repository-level coding assistance for OpenAI Codex, Google Antigravity and Claude Code. These configurations help contributors implement the same issue-driven workflow. They are separate from the 17 Google ADK security agents delivered by the mutex-ai runtime and are not installed into its Python wheel.

## Setup

Use a trusted checkout with the normal Python 3.12 and uv toolchain. Read [AGENTS.md](../AGENTS.md) and run `make sync smoke`. Install your preferred coding assistant using its official instructions.

- **Codex:** open the repository root in the app or CLI. It discovers repository skills in `.agents/skills/` and reads AGENTS.md. Use the skill picker or explicitly mention `$qa-test-plan`. See the [Codex skills guide](https://developers.openai.com/codex/skills/). The Antigravity reviewer descriptors are not Codex custom agent definitions; use a normal read-only review request in Codex.
- **Antigravity:** open the repository as the workspace. The shared workspace customization root is `.agents/`. Do not keep legacy `.agent/` customizations alongside it; move any personal notes separately. Inspect discovered rules, skills and custom agents using the customization UI or `/agy-customizations`. Invoke the skill by name, for example `/implement-issue`, and supply the issue number or text. Use skills instead of deprecated workflows. See the [Antigravity customization documentation](https://antigravity.google/docs/customization-discovery/).
- **Claude Code:** run `claude` from the repository root. `CLAUDE.md` imports the shared `AGENTS.md`; `.claude/rules/` adds the project rules. Check loaded instructions with `/memory` and invoke `/implement-issue` with the issue number or acceptance criteria. See the [Claude Code memory documentation](https://code.claude.com/docs/en/memory), [skills documentation](https://code.claude.com/docs/en/skills) and [subagents documentation](https://code.claude.com/docs/en/sub-agents).

A skill is a coding procedure, not a grant of tools or external access. Provide issue text manually if GitHub is unavailable. Request reviewer agents explicitly or let the assistant propose their use within its permissions; share the changed paths, diff and evidence with them.

For contributors using Visual Studio Code, see the [VS Code setup](vscode.md).

## Google ADK coding skills

Install Git and Node.js, which provides `npx`, first. Without `npx`, setup copies the skills to a folder that Claude Code does not read. From a trusted checkout, preview the installer, then run setup to install the Agents CLI and its ADK development skills for detected coding assistants:

```sh
uvx google-agents-cli setup --dry-run
uvx google-agents-cli setup
```

Keep the default user-wide installation. Do not use `--workspace`: it adds skills to this checkout, and `make agent-config` and `make check` reject any skill that is not part of the project. Add `--skip-auth` to skip the credential checks. Keep generated personal settings out of your pull request. Open your coding assistant in the repository and use the installed `google-agents-cli-workflow` skill for ADK development. Follow the repository's guarded factory, routing and offline testing rules when applying its guidance. See the [ADK setup guide](https://adk.dev/setup.md).

## Available skills

All three assistants share matching instructions for these skills.

| Skill | Purpose |
| --- | --- |
| `/implement-issue` | Read acceptance criteria, implement a focused change, add tests and report evidence. |
| `/adk-role-change` | Maintain the 17 ADK roles, coordinator behavior, plugins, registry and model routing. |
| `/a2a-contract-change` | Preserve authenticated A2A routing, typed tools, cancellation and contract compatibility. |
| `/database-change` | Change PostgreSQL and ADK session persistence with append-only migrations and isolated tests. |
| `/review-change` | Review correctness, scope, security and test evidence without editing. |
| `/verify-change` | Run the relevant local checks and report failures or skips. |
| `/update-docs` | Update the handbook, changelog fragment and supported-behavior claims. |
| `/prepare-release` | Check a requested release candidate without publishing or tagging it. |

For the eight QA specialist skills and offline command report, see the [QA Agent Toolkit](qa-agent-toolkit.md).

## Bugs found during work

Assistants open a detailed GitHub issue with a proposed solution before they fix a bug found during development or review, then work on that issue. Sensitive security bugs follow [SECURITY.md](../SECURITY.md) instead. The full steps are in [AGENTS.md](../AGENTS.md).

## Spec-driven development

All three assistants are instructed to use the Superpowers skills on every task. Superpowers is a separate plugin that each contributor installs. It is not bundled with this repository. In Claude Code run `/plugin install superpowers@claude-plugins-official`. Specs and plans are saved in `.superpowers/`, which Git ignores. They stay on your machine, so record decisions that others need in the issue, pull request or handbook.

## Specialist reviewers

Antigravity and Claude Code expose three read-only reviewers: architecture-reviewer, security-reviewer and test-reviewer. They inspect supplied files and evidence, return findings with locations, and report their coverage limits. Claude reviewers have Read, Grep and Glob tools; Antigravity reviewers are configured with file reading and parent messaging only, with command execution off. They are contributor tools, not new runtime roles.

## Permissions and local customization

The project Claude settings are empty. They do not block access to private files such as `.env`, `.mutex-ai/` or keys, so add deny rules to your personal settings if you want that protection. Use the public [configuration reference](configuration-reference.md) instead of reading private configuration. Each contributor's permission mode and personal rules decide whether push, tagging, publication and destructive commands prompt first. No broad shell permissions, automatic hooks or external MCP servers are configured. The project rules prohibit live-system security actions from coding sessions.

These settings are guardrails for supported assistant tools, not a sandbox or complete shell-level enforcement mechanism. Local or managed settings, shell commands, scripts and external tools may behave differently. Verify effective permissions in the assistant before use, keep operational credentials outside the workspace, and work in a disposable development environment. Review and approve tool calls consciously. Do not put secrets in skills, rules or agent prompts.

Place personal Claude overrides in `.claude/settings.local.json` or `CLAUDE.local.md`; neither is committed. Use the assistant's personal Antigravity settings for personal preferences. Do not add a second project customization root. The reserved ignored `.agents/local/` is for local notes, not shared agent configuration. Old ignored `.agent/local/` notes are also protected; move them manually if desired. Never copy private notes into tracked customizations.

## Verification and maintenance

Keep the companion skills and reviewer instructions synchronized. The shared source of truth remains AGENTS.md. Update both companion directories in one change; skill descriptions and instruction bodies must match even where vendor metadata differs. When adding or removing a skill or reviewer, update the expected inventory in the checker and its regression tests.

Run:

```bash
make agent-config
make docs
make check
make smoke
uv run --locked pre-commit run --all-files
```

The configuration checker is also part of `make lint` and the pre-commit checks. It validates local metadata, mirrored instructions and restricted reviewer/permission configuration without calling a model or contacting an external service. These checks do not prove assistant runtime behavior; review loaded customizations and effective permissions in your installed client. See [testing strategy](testing-strategy.md) and [release process](release-process.md) for additional integration and packaging gates.
