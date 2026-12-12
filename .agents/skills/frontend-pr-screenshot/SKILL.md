---
name: frontend-pr-screenshot
description: >
  Capture a screenshot of the frontend app and post it to the current
  GitHub pull request. Required when opening or updating a PR with frontend
  source changes, even without a visible change; excludes developer tooling
  alone. Also use when the user explicitly requests PR screenshot evidence.
---

# frontend-pr-screenshot

Posts live screenshots of the frontend chat app to the active GitHub PR.

Invoke this skill for every frontend source change, including components,
styles, client behavior, and frontend assets, even for behavior-preserving
refactors. Developer-tooling-only changes do not require screenshots. Use
synthetic conversations and mock data only; never upload credentials, personal
conversations, or other sensitive content.

## Requirements

- Verify an open PR exists (`gh pr view --json number -q '.number'`).

- Ensure the frontend dev server is reachable on `http://localhost:3000`
  (`cd frontend && vp dev`), and stop any server you started after capturing.

- Capture `/chat` across every affected state (theme via `--color-scheme`,
  viewport via `--viewport-size`, menus, and replies) with Playwright, keeping
  screenshots out of the repository (e.g., under `/tmp`):

  ```bash
  cd frontend && vp exec playwright screenshot \
    "http://localhost:3000/chat" \
    /tmp/frontend-screenshot.png \
    --wait-for-selector "#message-input" \
    --color-scheme dark \
    --timeout 15000
  ```

  Install Chromium first if missing:
  `vp exec playwright install --with-deps chromium`.

- Attach and post via `gh pr comment "$PR_NUMBER" --attach '<path>#<alt>'
  --body ...` (`gh >= 2.99.0` uploads the file and rewrites the matching
  Markdown image reference in place).

- Read back the posted comment and verify the Markdown references an uploaded
  GitHub asset URL rather than a local file path.
