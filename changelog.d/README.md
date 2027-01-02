# Changelog entries

Each pull request adds one small file here instead of editing `CHANGELOG.md`, so pull requests do not conflict with each other. The files are merged into `CHANGELOG.md` at release.

## Add an entry

Create `changelog.d/<short-name>.<type>.md`. Pick any short name that is not taken, such as the issue number or a few words about the change.

For example, `changelog.d/fix-lease-renewal.fixed.md`:

```markdown
Lease renewal no longer fails when the worker clock is behind. (#123) (@your-username)
```

- Write one entry per file, for people who use or run the project. End it with the GitHub username of the pull request author.
- If your pull request needs more than one entry, add more files.
- Use full `https://` links, because the text moves to another folder at release.
- Keep credentials, private evidence and incident details out.

CI fails a pull request that adds no entry naming its author. Pull requests from bots and from `release/` branches in this repository are exempt.

## Types

| Type | Use it for |
| --- | --- |
| `breaking` | Changes that need users to update their code, settings or databases |
| `added` | New features |
| `changed` | Changes to existing behavior |
| `deprecated` | Features that will be removed |
| `removed` | Features that were removed |
| `fixed` | Bug fixes |
| `security` | Security fixes. Follow [private disclosure](../SECURITY.md) first |

## Preview

```bash
make changelog
```
