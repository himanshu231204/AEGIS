# Spec-driven development

Specs and plans written with the [Superpowers](https://github.com/obra/superpowers) skills live here. They record the intent behind a change. The [engineering handbook](../docs/README.md) and [decision log](../docs/decisions.md) remain the source of truth for how the system works.

| Path | Contents | In Git |
| --- | --- | --- |
| `specs/YYYY-MM-DD-<topic>-design.md` | Approved design: goals, non-goals, approaches and structure | Yes |
| `plans/YYYY-MM-DD-<feature>.md` | Implementation plan with small, testable tasks | Yes |
| `brainstorm/`, `sdd/` | Session scratch files created by the skills | No |

## Workflow

1. **Spec:** use the brainstorming skill, agree on the design and save it in `specs/`.
2. **Plan:** use the writing-plans skill, link the spec and save the plan in `plans/`.
3. **Build:** follow the plan with the test-driven-development skill.
4. **Verify:** use the verification-before-completion skill and report actual results.

The skills save to `docs/superpowers/` by default. Use the paths above instead. A small fix or a question needs no spec or plan. Keep credentials, private evidence and incident data out of these files.
