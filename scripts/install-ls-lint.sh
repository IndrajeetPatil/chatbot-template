#!/usr/bin/env bash
set -euo pipefail

# Install the pinned ls-lint binary into /usr/local/bin after verifying its
# release checksum. Shared by the devcontainer and the QA and prek workflows.
LS_LINT_VERSION=2.3.2

case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)
        target=linux-amd64
        sha256=571e382a0908fd22393869fd0dff575e6f17a6130211930fc43b37a1e0630068
        ;;
    Linux-aarch64)
        target=linux-arm64
        sha256=b8466eb60200b3bc4d92a3f0710c9adcdc8b9fff5941347b6a2f4ae837ca2015
        ;;
    *)
        echo "No pinned ls-lint checksum for $(uname -s)-$(uname -m); refusing to install an unverified binary." >&2
        exit 1
        ;;
esac

binary="$(mktemp)"
trap 'rm -f -- "$binary"' EXIT

curl -fsSL --retry 3 --retry-delay 2 --retry-all-errors -o "$binary" \
    "https://github.com/loeffel-io/ls-lint/releases/download/v${LS_LINT_VERSION}/ls-lint-${target}"
echo "${sha256}  ${binary}" | sha256sum -c
sudo install -m 0755 -- "$binary" /usr/local/bin/ls-lint
