# mutex-ai GitHub Pages Design

- **Repository:** `himanshu231204/mutex-ai` (Apache-2.0)
- **Brand identity:** Segmented crimson shield (`#DC2626` / `#EF4444`) framing a geometric white `M` and overlapping 3-node triangle graph, paired with the `mutex-ai` wordmark.
- **Theme:** Dark mode default (`#0B0D12` obsidian canvas, `#12151E` cards, `#232836` borders, `#F4F5F7` ink) with a crisp light mode toggle (`#F7F8FA` canvas, `#FFFFFF` cards, `#11141B` ink). No purple accents, no neon glow, no fabricated metrics or dates.

## Intent & Goals

Give the open-source `mutex-ai` project a fast, maintainable GitHub Pages site that:

1. Presents the project honestly (Phase 0 and Phase 0.5 complete; production readiness decision remains blocked across open release gates G1–G7).
2. Makes the 17-agent fleet across the two isolated PostgreSQL zones (**Operations** vs. **Lab**) easy to explore directly from `docs/agent-registry.json`.
3. Indexes the engineering handbook (`docs/README.md`), milestone roadmap (`M01–M10`), verification commands, and contributor entry points without adding a Node.js build chain.

## Non-Goals

- Replacing `mutex_ai/`, SQL migrations, contracts, or existing Markdown documentation.
- Claiming live production readiness or publishing fabricated star counts, version numbers, or milestone target dates.
- Adding a JavaScript bundler or third-party CDN runtime dependency.

## Approaches Considered

1. **Zero-dependency static `site/` (selected):** Plain HTML, CSS, and vanilla JS consuming `docs/agent-registry.json` (synced on deploy in `.github/workflows/pages.yml`), deployed via GitHub Pages. Keeps the Python/uv repository clean while matching the bespoke 3-page layout.
2. **MkDocs / VitePress docs site:** Generates 45+ static doc pages with built-in search, but adds tooling overhead and requires heavier theming to support the interactive zone explorer and bespoke landing page.
3. **Artifact-only prototype:** Fast preview, but not deployable from the repository.

## Structure

- `site/assets/mutex-ai-logo.svg` — Segmented red shield emblem (`M` + 3-node graph) for navbar & favicon.
- `site/assets/mutex-ai-wordmark.svg` — Full horizontal wordmark lockup (`mutex-ai` + tagline).
- `site/index.html`, `site/styles.css`, `site/app.js` — Responsive 3-view site:
  - **Overview:** Split hero, copyable `make setup` quickstart, Operations vs. Lab architecture diagram, 4-column capability strip, engineering stack, and honest status banner.
  - **Agent Fleet:** Side-by-side Operations Zone (13 roles: `C0`, `B0–B5`, `P0–P5`) and isolated Lab Zone (4 roles: `R0–R3`) with clickable role inspector (tools, session keys, skill version, data flow, delegates, and 6 mandatory runtime guards).
  - **Handbook & Roadmap:** Filterable handbook index linking to `docs/*.md` on GitHub, Phase 0 / 0.5 & M01–M10 milestone table, G1–G7 release gates summary, verification commands, and `good first issue` link.
- `site/data/agent-registry.json` — Copied from `docs/agent-registry.json` by `make site` and the deploy workflow. It is not committed, so it cannot go stale.
- `.github/workflows/pages.yml` — Deploys `site/` to GitHub Pages on pushes to `main` touching `site/**` or `docs/agent-registry.json`, or manual dispatch.
- `tests/test_site.py` — Keeps the handbook list and guard names in step with `docs/README.md` and `mutex_ai/safety.py`.

## Publishing

Before the first deploy, a repository administrator sets **Settings → Pages → Source** to **GitHub Actions**. Preview locally with `make site`.
