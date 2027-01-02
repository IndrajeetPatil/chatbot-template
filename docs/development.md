# Development and quality assurance

[Documentation](README.md) · [Project overview](../README.md)

## Quality harness

![Local entry points and GitHub Actions feed six groups of code, structure, behavior, browser, security, and convention checks, with coverage floors](images/chatbot-template-quality-harness.webp)

Local targets and hooks run their configured checks; GitHub Actions also runs
browser and visual tests, workflow and secret scans, dependency audits, and
container build checks. Gate violations fail the relevant check, while
annotations, summaries, coverage reports, traces, and visual diffs support review.

The numbered groups and dark text on white preserve meaning independently of
the blue, orange, and purple accents. See [automated checks](#automated-checks),
[Fallow policy](#frontend-code-quality-with-fallow),
[browser tests](#browser-and-visual-tests), and
[security scans](security.md#automated-scans) for the enforced scope and thresholds.

## Command reference

Run commands from the repository root. Start with `make setup` and `make service`;
see [getting started](getting-started.md) for service selection and configuration.

| Command                                          | Purpose                                                                                                       |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- |
| `make help`                                      | Show available targets and their descriptions                                                                 |
| `make qa`                                        | Format, lint, TOML, YAML, spelling, workflows, links, types, dead code, schema, coverage, mutants, and audits |
| `make qa-backend` / `make qa-frontend`           | Checks for one service, including its dependency audit                                                        |
| `make deadcode` / `make backend-deadcode`        | Backend dead-code checks with unref                                                                           |
| `make format` / `make lint`                      | Ruff, Oxfmt, Tombi, rumdl / ls-lint, Ruff, Oxlint, Stylelint (CSS), rumdl, Tombi, ryl, typos, actionlint      |
| `make type-check` / `make type-coverage`         | Static types / 100% type coverage                                                                             |
| `make test`                                      | Backend and frontend unit tests with coverage                                                                 |
| `make backend-snapshot-update`                   | Rewrite backend inline snapshots for review                                                                   |
| `make backend-mutation-test`                     | Backend mutation testing with mutmut; fails on any surviving mutant                                           |
| `make backend-benchmark`                         | Backend CodSpeed benchmarks; correctness only outside CI                                                      |
| `make backend-validate-api-schema`               | Generate and validate OpenAPI without credentials                                                             |
| `make backend-load-test`                         | Start the backend and Locust against it                                                                       |
| `make fallow` / `make frontend-css-lint`         | Frontend codebase analysis / CSS rules and budgets with Stylelint                                             |
| `make accessibility-audit`                       | Build and run the axe-core audit                                                                              |
| `make lighthouse`                                | Build and run Lighthouse CI                                                                                   |
| `make e2e-test` / `make e2e-test-docker`         | Local browser behavior / pinned visual renderer                                                               |
| `make e2e-update`                                | Regenerate visual baselines for review                                                                        |
| `make file-naming` / `make markdown-lint`        | Repository naming / Markdown checks                                                                           |
| `make spell-check` / `make workflow-lint`        | typos (`_typos.toml`) / actionlint with shellcheck                                                            |
| `make workflow-audit`                            | Pedantic zizmor audit of workflows and Dependabot config, online with a GitHub token                          |
| `make actions-lock` / `make actions-lock-verify` | Regenerate and verify GitHub Actions lockfile / verify only                                                   |
| `make link-check`                                | lychee over the repository (`lychee.toml`)                                                                    |
| `make hooks`                                     | All pre-commit hooks across tracked files                                                                     |
| `make update-deps`                               | Refresh dependencies, package revisions, and hook pins                                                        |
| `make frontend-toolchain-align`                  | Align Vite+ aliases and Vitest packages with the local CLI                                                    |
| `make frontend-check CHECK_ARGS=`                | Verify frontend format, lint, and types together                                                              |
| `make security-scan` / `make secret-scan-ci`     | Checkov / full-history Gitleaks with Docker                                                                   |
| `make docker-build`                              | Build both service images                                                                                     |
| `make setup` / `make service`                    | Restore dependencies / run selected development services                                                      |
| `make frontend-preview`                          | Build and preview the frontend                                                                                |
| `make docker-up` / `make docker-down`            | Build/start / stop Compose services                                                                           |
| `make markdown-format`                           | Format Markdown and align tables                                                                              |
| `make clean`                                     | Remove generated output and local / unused shared caches                                                      |

Targets live in [Makefile](../Makefile), [backend.mk](../makefiles/backend.mk), and
[frontend.mk](../makefiles/frontend.mk). Frontend targets run through Vite+ (`vp`).
Frontend QA runs `vp run qa`: one `vp check --fix` replaces separate format,
lint, and type-check passes, and lint warnings fail it like errors. CI uses
`make qa-backend` and `make qa-frontend` to execute the full suites as
aggregate steps. Individual format, lint, and type-check Make targets remain
available for focused work.
`make format` includes Markdown, TOML through Tombi (`make toml-format`), and,
through `make config-format`, root YAML and JSON files formatted by the
frontend's Oxfmt; CI checks the Oxfmt files with `FMT_ARGS=--check`. rumdl
enforces aligned table columns in lint, QA, and hooks.

Lists sit one entry per line. Tombi (`tombi.toml`) formats TOML and keeps an
array expanded when its last item has a trailing comma, and ryl (`.ryl.toml`)
forbids YAML flow sequences and mappings such as `[main]`; `make toml-lint`,
`make yaml-lint`, and the prek hooks enforce both. Ruff keeps a Python
collection expanded when it has a magic trailing comma.

Backend formatting first fixes missing trailing commas with Ruff's
`missing-trailing-comma` (COM812) rule, then runs `ruff format`. This preserves
intentional multiline layouts without a separate comma-formatting dependency.
COM812 also runs in backend lint and the Ruff pre-commit hook. Ruff warns about
combining this rule with its formatter; it is enabled intentionally here to add
commas before formatting can collapse those layouts.

Ruff selects every rule except copyright headers. Docstrings follow the Google
convention; a `Returns` section is optional, and test functions need none. Every
import is a PEP 810 `lazy` import (`require-lazy = "all"`), so modules load on
first use.

## Cleaning and rebuilding

Stop development servers and test runs, then run:

```bash
make clean
make setup
make qa
```

| Removed by `make clean`                                              | Recreated by                                      |
| -------------------------------------------------------------------- | ------------------------------------------------- |
| Backend `.venv`, frontend and root `node_modules`                    | `make setup`                                      |
| Python bytecode, pytest / Hypothesis caches, coverage data and XML   | `make backend-unit-test`                          |
| mutmut's `backend/mutants/` and CodSpeed's `backend/.codspeed/`      | `make backend-mutation-test` / benchmarks         |
| Ruff, rumdl, ryl, Fallow, TypeScript, and local `.cache` directories | `make qa`                                         |
| Frontend build and coverage output                                   | `make frontend-build` / `make frontend-unit-test` |
| Vitest reports in `frontend/.vitest/`                                | Test runs with artifact reporters                 |
| Playwright reports, traces, blob reports, and local cache            | `make e2e-test` / `make e2e-test-docker`          |
| Lighthouse reports                                                   | `make lighthouse`                                 |
| Gitleaks `results.sarif`                                             | `make secret-scan-ci`                             |
| uv download/tool cache; unused pnpm packages, metadata and dlx cache | `make setup` and the relevant tool targets        |
| Local pnpm stores and Docker's `chatbot-pw-*` dependency volumes     | `make setup` / `make e2e-test-docker`             |

- `backend/.env`, source files, lockfiles, and visual baselines are preserved.
- uv and pnpm caches are shared with other projects: their next runs may download
  packages again. pnpm pruning preserves packages still referenced by other
  projects, so it does not guarantee a completely empty shared store.
- Docker cleanup removes only `chatbot-pw-node-modules`, `chatbot-pw-vite-plus`,
  and the legacy `chatbot-pw-pnpm-store` volume. If Docker is unavailable,
  cleanup reports the skip; rerun `make docker-clean` after starting it. In-use
  volumes fail cleanup.
- Installed runtimes (including `~/.vite-plus`), browser binaries, hook
  environments, Docker images, and shared Docker build layers remain.
  `make docker-build` already uses `--no-cache` to rebuild service layers;
  `make e2e-test-docker` repopulates its dependency volumes.
- `make backend-clean` / `make frontend-clean` remove only that service's local
  artifacts. `make cache-clean` separately repeats shared package-cache cleanup.

## Automated checks

| Gate                     | Required threshold / behavior                                                                                                         |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| Backend coverage         | 100% lines and branches                                                                                                               |
| Backend mutation testing | No surviving mutants; see [mutation testing](backend.md#mutation-testing)                                                             |
| Benchmarks               | CodSpeed reports backend CPU regressions against `main`; see [backend](backend.md#benchmarks)                                         |
| Frontend coverage        | ≥90% statements/functions/lines; ≥75% branches                                                                                        |
| Type annotation coverage | 100% on both sides                                                                                                                    |
| Lighthouse               | Five mobile-throttled samples; assert the median                                                                                      |
| Lighthouse failures      | Performance, accessibility, best practices, SEO, agentic browsing, LCP, CLS, TBT; no unresolved `runWarnings` or warn-only assertions |
| Accessibility audit      | No axe-core violations (WCAG 2.0–2.2 A/AA, best practices) per UI state, theme, and layout                                            |
| Manual UI review         | [Vercel Web Interface Guidelines](https://vercel.com/design/guidelines); automated checks do not prove full compliance                |

| Step                     | Frontend                                                 | Backend                 |
| ------------------------ | -------------------------------------------------------- | ----------------------- |
| Toolchain                | Vite+ (Vite, Rolldown, Vitest, Oxlint, Oxfmt)            | uv                      |
| Package manager          | pnpm, provisioned by Vite+                               | uv                      |
| Formatter                | Oxfmt                                                    | Ruff                    |
| Linter                   | Oxlint (type-aware); Stylelint for CSS only              | Ruff                    |
| Import sorter            | Oxfmt                                                    | Ruff                    |
| Type checker             | TypeScript (`vp check`)                                  | ty                      |
| Type annotation coverage | type-coverage                                            | pyrefly                 |
| Security linting         | Oxlint (`react/no-danger`, `id-denylist`, DOM sink bans) | \-                      |
| Codebase analysis        | Fallow                                                   | unref                   |
| CSS code quality         | Stylelint with @projectwallace/stylelint-plugin          | \-                      |
| Accessibility audit      | @axe-core/playwright (WCAG A/AA, best practices)         | \-                      |
| Markdown linting         | rumdl                                                    | rumdl                   |
| TOML formatting, linting | Tombi                                                    | Tombi                   |
| YAML linting             | ryl                                                      | ryl                     |
| File naming              | ls-lint                                                  | ls-lint                 |
| Pre-commit hooks         | prek                                                     | prek                    |
| Commit message linting   | conventional-pre-commit                                  | conventional-pre-commit |
| IaC / workflow scan      | Checkov                                                  | Checkov                 |
| Secret scanning          | Gitleaks                                                 | Gitleaks                |
| GitHub Actions audit     | zizmor (every action pinned to a commit SHA)             | zizmor                  |
| GitHub Actions lint      | actionlint                                               | actionlint              |
| Spell checking           | typos                                                    | typos                   |
| Link checking            | lychee                                                   | lychee                  |
| Container vuln scan      | Trivy                                                    | Trivy                   |
| Unit testing             | Vitest browser mode (Chromium)                           | pytest                  |
| Microbenchmarks          | \-                                                       | pytest-codspeed         |
| Mutation testing         | \-                                                       | mutmut                  |
| Property-based testing   | fast-check                                               | Hypothesis              |
| Snapshot testing         | Playwright visual baselines                              | inline-snapshot         |
| Code coverage            | Vitest                                                   | coverage.py             |
| Coverage floor           | 90% statements/functions/lines; 75% branches             | 100%                    |
| Load testing             | \-                                                       | locust                  |
| End-to-end testing       | Playwright                                               | \-                      |
| Dependency audit         | pnpm audit (`vp pm audit`)                               | `uv audit`, `deptry`    |
| Performance / a11y       | Lighthouse CI, axe-core                                  | \-                      |
| API client               | Vercel AI SDK                                            | openai                  |
| API server               | \-                                                       | FastAPI                 |
| UI toolkit               | Material UI                                              | \-                      |
| Logger                   | \-                                                       | loguru                  |

- [Vite+](https://viteplus.dev) configures linting, formatting, and tests in
  the `lint`, `fmt`, and `test` blocks of
  [vite.config.ts](../frontend/vite.config.ts). Use `vp dev`, `vp build`,
  `vp test`, `vp check`, `vp lint`, and `vp fmt` directly; `vp run <script>`,
  `vp exec <bin>`, and `vp pm <command>` cover the remaining scripts, binaries,
  and pnpm commands.
- Oxlint enables every category as an error, nursery included, plus type-aware
  rules and type checking; Vite+ pins Oxlint, so new rules arrive only with an
  upgrade. Switch a rule off only when it contradicts another rule, is obsolete
  for the stack, or is owned by a stricter tool, and explain why beside it;
  cyclomatic complexity is capped at 5.
- `tsconfig.json` adds the options of Astro's `strictest` preset
  (`noImplicitReturns`, `noUncheckedIndexedAccess`,
  `exactOptionalPropertyTypes`, `verbatimModuleSyntax`) plus
  `noPropertyAccessFromIndexSignature`, `erasableSyntaxOnly` and
  `noUncheckedSideEffectImports`. `skipLibCheck` stays on because the AI SDK,
  MUI and Vitest declarations do not compile under
  `exactOptionalPropertyTypes`.
- `package.json` declares `engines` and `pnpm-workspace.yaml` sets
  `engineStrict`, so installs fail under an older Node.js or pnpm.
- Oxlint runs only its built-in Rust rules; do not add `jsPlugins`. JS plugins
  run in a Node.js runtime beside the linter and pull ESLint into the
  dependency tree. Express project policies through configurable built-ins
  instead: `no-restricted-imports` requires Vite+ imports over `vite` and
  `vitest`, `no-restricted-properties` bans HTML-parsing DOM sinks, and
  `id-denylist` bans `dangerouslySetInnerHTML` keys in forwarded props objects.
- Stylelint remains only because Oxlint cannot lint CSS; Oxfmt formats CSS.
- The React plugin uses `oxc-transform-react` through `react({ compiler: true })`
  for native automatic memoization, without Babel. This compiler is experimental;
  keep production browser and visual tests when changing it. Unit tests disable
  the compiler so coverage measures source rather than generated memo guards.
- Browser compatibility uses Vite's default `build.target`; there is no
  Browserslist configuration or legacy transpiler integration.
- Fallow, type-coverage, Playwright Test, Lighthouse CI, Stylelint, prek,
  ls-lint, rumdl, Tombi, ryl, and conventional-pre-commit run outside Vite+.

### Frontend tasks

The `run.tasks` block in `vite.config.ts` owns QA orchestration and the build
dependencies of `test:e2e`, `accessibility-audit`, and `preview`.
These tasks build production assets before running, including when invoked
directly with `vp run`. Pass Playwright arguments after `vp run test:e2e`.
`lighthouse` builds quietly with `vp build --logLevel warn` before auditing.
Make remains the entry point for backend, frontend, and repository checks.

Only the build task is cached. Vite Task tracks its file inputs and outputs;
`CHAT_API_PROXY_TARGET` is included in its environment fingerprint. Checks,
autofixes, tests, audits, and servers always execute. `vp cache clean` clears
task results; `make frontend-clean` also removes them with `node_modules`.

`make frontend-type-check` runs `vp check --no-fmt --no-lint`, a type check
only; `make frontend-check` and `make frontend-lint` run the lint rules.

## Frontend unit tests

The frontend uses [Vitest 5](https://vitest.dev/blog/vitest-5.html), bundled by
Vite+, with the matching V8 coverage provider. Unit tests run in real Chromium
through Vitest browser mode (`vite-plus/test/browser-playwright`), so layout,
storage, and clipboard behave as they do for users; tests import from
`vite-plus/test`. `@fast-check/vitest` 0.6 retains the property tests. Spies and
global stubs are restored before each test, the coverage thresholds above apply,
and coverage artifacts stay in `frontend/coverage/` for CI uploads.

Files and tests run in random order (`sequence.shuffle`), matching the backend's
`--random-order`, and every run prints its seed. To replay a failure, pass that
seed to the failing file, for example
`cd frontend && vp test client/helpers.test.ts --sequence.seed=1791891680450`.
The seed fixes the order of tests within a file; browser mode does not replay
the order of files.

Vitest 5 clears mock call history before each test by default. Configure hook
return values in `beforeEach`, since clearing calls preserves implementations.
Use `vi.mock(import("..."), { spy: true })` and `vi.mocked()` for module exports
instead of a hoisted factory when only their return values need replacing.
Typed mocks returning `Promise<void>` can use `.mockResolvedValue()` directly.

## Browser and visual tests

| Layer                     | Purpose                                                                             |
| ------------------------- | ----------------------------------------------------------------------------------- |
| Vitest                    | Data contracts, interactions, unit coverage in Chromium                             |
| Playwright                | Real app at desktop/mobile sizes, light/dark themes; API responses mocked           |
| Local browser tests       | `make e2e-test`; visual comparisons skip off Linux                                  |
| Canonical visual renderer | `make e2e-test-docker`; digest-pinned Linux/amd64 image, including on Apple Silicon |
| Baseline updates          | `make e2e-update`; review every changed PNG                                         |

```mermaid
flowchart LR
    Change[Intentional UI change] --> Update[make e2e-update]
    Update --> Review[Inspect changed PNGs]
    Review --> Verify[make e2e-test-docker]
    Verify --> Commit[Commit reviewed baselines]
```

- The container installs Vite+ with `install-vp.sh` into the
  `chatbot-pw-vite-plus` volume, keeps dependencies in `chatbot-pw-node-modules`,
  and restores host UID/GID ownership of generated files, even after failures.
- Production preview requires port 3000 to be free; it never reuses a server.
- Snapshots cover greeting, validation, model/reasoning menus, Markdown replies,
  pending responses, and request failures.
- Assertions wait for bundled fonts and stable rendering with animations disabled.
  Ordinary runs fail on missing baselines and never update them automatically.
- `make qa` / `make qa-frontend` retain unit coverage; the separate browser CI job
  runs `make e2e-test-docker`, including the axe audit, on four workers (one per
  vCPU of GitHub's standard runner).
- When upgrading Playwright, update the image tag and SHA256 digest in
  `makefiles/frontend.mk` together, then regenerate and review baselines.

| Artifact / option        | Location / usage                                                                         |
| ------------------------ | ---------------------------------------------------------------------------------------- |
| Baselines                | `frontend/e2e-tests/__snapshots__/`                                                      |
| Failure diffs and traces | `frontend/test-results/`                                                                 |
| HTML report              | `frontend/playwright-report/`; CI uploads both report directories as `playwright-report` |
| Focus a Docker run       | Append `E2E_ARGS='visual.spec.ts --workers=1'`                                           |

## Frontend code quality with Fallow

[Fallow](https://docs.fallow.tools/) complements Oxlint, TypeScript, and unit
tests. Its [configuration](../frontend/.fallowrc.json) uses the installed
package schema to match the lockfile.

| Analysis                 | Policy                                                                                                                                                                                                                                                                            |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dead code / dependencies | All configured rules are errors, including unresolved imports, unused component props, unused exports/types/packages, and cycles                                                                                                                                                  |
| Duplication              | Exact mode; minimum 50 tokens and 4 lines; 0% threshold; built-in generated exclusions retained; `tests.ignore` disabled with explicit `**/*.test.*` and `**/*.spec.*` ignores                                                                                                    |
| Health and complexity    | Cyclomatic and cognitive complexity each ≤5, CRAP score <15.0, unit size ≤60 lines, file length ≤500 lines, stale threshold overrides fail, inline overrides disabled, and project health score ≥90                                                                               |
| Execution                | `doctor` readiness check, combined analysis with `--fail-on-findings`, `security --fail-on-findings`, and health score gate with `--fail-on-findings --fail-on-stale-threshold-override=stale --min-score 90`; fails on parse errors; standalone `make fallow`, also in QA suites |
| CSS                      | Fallow scans CSS for package references; [CSS budgets](#css-linting-and-budgets-with-stylelint) and accessibility are separate gates                                                                                                                                              |

- Discover the runtime entry (`src/main.tsx`), package scripts, and test/tool
  entry points through built-in plugins. Do not add QA scripts as runtime entries.
- Recheck exceptions after upgrades. Directly imported QA packages, MUI peers,
  and deleted mock paths need no exemptions.
- No blanket test exclusions or disabling unresolved-import checks.

## CSS linting and budgets with Stylelint

`make frontend-css-lint` (part of `make lint` and `make qa`) runs Stylelint
over `frontend/app/**/*.css` with
[`frontend/.stylelintrc.yaml`](../frontend/.stylelintrc.yaml). The config
extends
[`stylelint-config-recommended`](https://github.com/stylelint/stylelint-config-recommended)
for correctness (unknown properties, duplicates, invalid values) and enables
every rule in the
[`@projectwallace/stylelint-plugin`](https://github.com/projectwallace/stylelint-plugin)
`recommended` preset as an error, including Stylelint's own
`max-nesting-depth` and `selector-max-specificity`.

| Aspect       | Policy                                                                                                                                                                        |
| ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Target       | Source files, because `vp run qa` lints before it builds and a bundle would also measure KaTeX and hashed chunk names; each file ships as its own chunk, so each has a budget |
| Budgets      | Every `max-*` and `min-*` rule is set to the value its file measures today, so any growth fails; unlisted files must meet the strictest value each rule accepts               |
| Shorthands   | Single-value shorthands such as `margin: 0` pass; shorthands that set several longhands do not, so write `padding-block` and `padding-inline` instead of `padding: 1 2`       |
| Changing one | Tighten a budget when a change improves its value; never loosen one to get green, and comment the config when a rule cannot hold (as for `!important`)                        |

## Lighthouse audits

`make lighthouse` builds the frontend quietly with `vp build --logLevel warn`
and runs [Lighthouse CI](https://github.com/GoogleChrome/lighthouse-ci)
(`@lhci/cli` 0.18.0) against the app five times with Lighthouse's default
mobile throttling. The self-contained `Lighthouse` workflow runs on every pull
request and manual dispatch, auditing only the main app page. Assertions in
[`frontend/.lighthouserc.json`](../frontend/.lighthouserc.json) apply to each
metric's median, and each one fails the build.

Native assertion logs show actual values, limits, and samples in colour. HTML
and JSON reports are retained as `lighthouse-reports` artifacts for 14 days,
including after failures. Dependencies and the exact Node/Vite+ toolchain are
cached; measurements always run afresh. No status token or public report
storage is needed.

## CI output

Keep every check and threshold intact when changing reporting.

| Report                  | Required behavior                                                                                                                                         |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| QA workflow             | Run `make qa-backend` and `make qa-frontend` as aggregate steps rather than separate per-tool steps                                                       |
| Fallow                  | `doctor`, combined analysis with `--fail-on-findings`, `security --fail-on-findings`, and health score gate (`--min-score 90`); report visible in CI logs |
| Local Fallow            | Full report without quiet suppression; template statistics remain advisory                                                                                |
| CSS quality             | Every Stylelint rule is an error; each failure names its rule, file, and observed value                                                                   |
| Dependency installation | Retain warnings and errors                                                                                                                                |
| Lighthouse              | Self-contained workflow on pull requests and manual dispatch; median assertions across five mobile-throttled runs; retain reports as artifacts            |
| Tests                   | Compact progress plus failure diagnostics, annotations, coverage/HTML artifacts                                                                           |
| Docker                  | Pass color variables explicitly; mirror the repository layout so annotations retain `frontend/` paths                                                     |

Never rely on CI reporter exit codes alone.

| Color control | Setting / flag                  |
| ------------- | ------------------------------- |
| General       | `FORCE_COLOR`, `CLICOLOR_FORCE` |
| uv / prek     | `UV_COLOR`, `PREK_COLOR`        |
| zizmor        | `--color=always`                |
| pytest        | `--color=yes`                   |

## File naming

[ls-lint 2.3.2](https://ls-lint.org/2.3/configuration/the-basics.html) enforces
[.ls-lint.yml](../.ls-lint.yml). Directory overrides replace inherited rules.

| Layer                                                     | Convention                            | Example                                          |
| --------------------------------------------------------- | ------------------------------------- | ------------------------------------------------ |
| Python modules and tests                                  | snake_case; `__init__.py` allowed     | `azure_client.py`, `test_main.py`                |
| Python package directories                                | snake_case                            | `backend/app/`                                   |
| React components and page components                      | PascalCase, including colocated tests | `ChatInput.tsx`, `Page.test.tsx`                 |
| Client modules, hooks, and test helpers                   | camelCase, including test suffixes    | `useChatSetup.ts`, `testUtils.tsx`               |
| Vite entry point                                          | `main.tsx`                            | `frontend/src/main.tsx`                          |
| Frontend directories, CSS, fonts, and images              | kebab-case                            | `e2e-tests/`, `geist-mono-vf.woff`               |
| End-to-end tests and TypeScript utility scripts           | kebab-case                            | `chat-page.spec.ts`, `check-links.ts`            |
| Shell scripts, Make fragments, docs, and config basenames | kebab-case                            | `post-create.sh`, `backend.mk`, `update-deps.md` |

- Preserve standard names: `README.md`, `AGENTS.md`, `CLAUDE.md`, `Dockerfile`,
  tool dotfiles.
- Compound extensions have explicit rules: `.test.tsx`, `.spec.ts`, `.config.ts`,
  `.d.ts`.
- Dependencies, generated reports/snapshots, and vendored agent skills are
  excluded; source assets remain checked.
- Naming runs across the whole repository in `make lint`, all QA suites, and the
  pre-commit hook, including when only naming rules change.

| Hook task            | Command / requirement                                                                                                                                               |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Install hooks        | `prek install`                                                                                                                                                      |
| Naming only          | `make file-naming` or `prek run ls-lint --all-files`                                                                                                                |
| All pre-commit hooks | `make hooks`                                                                                                                                                        |
| PATH                 | Both `make` and `ls-lint` must be available                                                                                                                         |
| Installing ls-lint   | QA/prek CI uses checksum-verified 2.3.2; elsewhere follow the [versioned instructions](https://ls-lint.org/2.3/getting-started/installation.html) and verify SHA256 |
| Commit messages      | Conventional commits; lowercase or uppercase types accepted (`feat`, `FEAT`)                                                                                        |

## Maintenance constraints

- `make update-deps` refreshes dependencies and frozen hook pins;
  it also adopts registry revisions of already locked package versions.
- Keep every coverage and quality threshold intact; do not lower gates to pass.
- Retain the upstream `ty-pre-commit` hook at a full commit SHA.
  If its bundled uv conflicts, downgrade the project uv pin.
  Synchronize Docker, installer checksum, and documentation.
  Do not substitute a local hook.
- prek CI uses cached hook environments and the upstream hook's uv, with no
  separate uv setup. It installs prek-action's `latest-known` version, the
  newest in its SHA256 table; CI runs `pre-commit` in `prek` and `commit-msg`
  plus `manual` attribution checks in `Conventional Commits`, while local
  `pre-push` remains configured.
- Pin and SHA256-verify downloaded tools; see [security](security.md).
- Upgrade Vite+ in one change: the `vite-plus` catalog entry in
  `frontend/pnpm-workspace.yaml`, `VP_VERSION` and checksums in
  `frontend/scripts/install-vp.sh`, the builder image tag and digest in
  `frontend/Dockerfile`, and the `voidzero-dev/setup-vp` action pin.
- After dependency updates, `make frontend-toolchain-align` runs the local
  CLI's `vp migrate` to reconcile the Vite alias, Vitest pin, and browser/coverage
  packages. It preserves existing hook, editor, and agent configuration.
  Installer checksums and image digests still require explicit updates.
- When reporting, distinguish local results from hosted CI checks.
