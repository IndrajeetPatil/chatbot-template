---
name: update-deps
description: Update dependencies and ensure the codebase is compatible with the latest versions
---

# Update Dependencies and Refactor Codebase

Run `make update-deps` to refresh backend uv dependencies, frontend pnpm
dependencies (`vp update`), registry package revisions, `make
frontend-toolchain-align`, and frozen `prek` hook revisions. Then fix any
breaking API changes, type errors, lockfile drift, Docker failures, coverage
regressions, or lint failures until all local gates pass:

- `make qa`
- `make hooks`
- `make frontend-build`
- `make e2e-test-docker`
- `make lighthouse`
- `make accessibility-audit`
- `make docker-build`

Check `npm view @lhci/cli version`; if newer, review its changelog and update the
pin in `frontend/vite.config.ts` and `docs/development.md`.

## Agent browser CLI and skill

Keep `agent-browser` and its vendored skill outside project dependencies and
lockfiles:

- Update the CLI via `vp update -g agent-browser` (`vp list -g` shows the
  installed version).

- Run the Skills CLI via `vp dlx skills@1.12.2` (`npx` fails with
  `devEngines`); bump the pin here after reviewing newer releases.

- If `check` finds an upstream update, review local edits and run
  `update agent-browser --project --yes` without editing `skills-lock.json` by
  hand. Keep `SKILL.md` byte-for-byte upstream (exclude it in `.rumdl.toml`
  rather than reformatting).

## Version and toolchain pins

When any runtime or tool version changes, keep all canonical declarations
aligned:

- **Vite+ (`vp`)**: `frontend/pnpm-workspace.yaml` (`vite-plus` catalog entry,
  then run `make frontend-toolchain-align`), `frontend/scripts/install-vp.sh`
  (`VP_VERSION` and checksums from `vp-checksums.txt`), `frontend/Dockerfile`
  (`ghcr.io/voidzero-dev/vite-plus:<version>@sha256:...`), `.github/workflows/`
  (`voidzero-dev/setup-vp` SHA and `# vX.Y.Z`), and `docs/getting-started.md`.

- **pnpm and Node.js**: `frontend/package.json` (`packageManager`) and
  `frontend/.node-version`, plus `docs/getting-started.md`. Never mirror
  either in workflow files or reintroduce `actions/setup-node` or Corepack.

- **Python**: `backend/.python-version`, `backend/pyproject.toml`
  (`requires-python`), `backend/uv.lock`, `backend/Dockerfile`
  (`python:<version>-slim-trixie`), and `docs/getting-started.md`.

- **uv**: `backend/pyproject.toml` (`[tool.uv]` `required-version`),
  `backend/Dockerfile` (`uv` tag and `@sha256:` digest), and
  `docs/getting-started.md` (workflows read it via `astral-sh/setup-uv`
  `working-directory`).

- **Playwright**: match `PLAYWRIGHT_IMAGE` (tag and `@sha256:` digest) in
  `makefiles/frontend.mk` to the locked `@playwright/test` version, regenerate
  baselines with `make e2e-update` if needed, review the PNGs, and re-run
  `make e2e-test-docker`.

- **Oxlint and Oxfmt**: Vite+ upgrades move both; fix new lint findings (or
  disable a rule in `frontend/vite.config.ts` only with a comment explaining why)
  and run `make format`.

## Containers, prek, and GitHub Actions

- **Docker base digests and Trivy**: refresh `@sha256:` digests on every `FROM`
  and `COPY --from` in `backend/Dockerfile` and `frontend/Dockerfile` (keeping
  tags intact) and update checksums for any bumped downloaded tools. Rebuild,
  then run CI's scan (`trivy image --scanners vuln --pkg-types os,library
  --severity CRITICAL --exit-code 1 --ignorefile .trivyignore.yaml` on each
  image from `docker compose config --images`). Drop resolved CVEs from
  `.trivyignore.yaml` and advance `expired_at` for unfixed Debian trixie CVEs.

- **prek hooks**: keep `rev` frozen to commit SHAs with `# frozen: <tag>`
  comments. Note any `ty`/`unref` skew between `backend/uv.lock` and `prek.toml`
  in the PR, and keep `prek-version: latest-known` in CI. zizmor is pinned
  twice: move the zizmor hook `rev` in `prek.toml` and `ZIZMOR_VERSION` and
  `ZIZMOR_SHA256` in `.github/workflows/security.yml` together, since CI's
  online audit must not run through hooks the pull request defines. Likewise,
  move the gh-actions-lock version and linux-amd64 checksum in
  `scripts/actions-lock.sh` and `security.yml` together.

- **GitHub Actions and `actions.lock`**: pin third-party actions to full commit
  SHAs resolved via `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha` with
  `# vX.Y.Z` comments, update `expected_version` in `scripts/actions-lock.sh`
  for newer `github/gh-actions-lock` releases, and run `make actions-lock` /
  `make actions-lock-verify` per `AGENTS.md`.

## Simplification and pull request

After upgrades are green, check changelogs for upgraded packages and CLIs to
simplify compatibility workarounds or update affected agentic artefacts
(`AGENTS.md` and `.agents/skills/`), rerunning affected checks. Open a
ready-for-review PR following `AGENTS.md`, summarizing dependency groups
changed, compatibility fixes, validation commands passed, and any key
refactorings or version skew.
