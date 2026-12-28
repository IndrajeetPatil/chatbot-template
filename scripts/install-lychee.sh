#!/usr/bin/env bash
set -euo pipefail

# Install the pinned lychee link checker into /usr/local/bin after verifying
# its release checksum. On macOS, `brew install lychee` instead.
LYCHEE_VERSION=0.25.0

case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)
        target=x86_64-unknown-linux-gnu
        sha256=740b9737c542a8fb3f78e1c56542b72963b510c7183c2af15730d6f050d6481f
        ;;
    Linux-aarch64)
        target=aarch64-unknown-linux-gnu
        sha256=1efac07014185d7e4b14e7f06348648694ecad6b52dcd0fe2478201773d70d8b
        ;;
    *)
        echo "No pinned lychee checksum for $(uname -s)-$(uname -m); refusing to install an unverified binary." >&2
        exit 1
        ;;
esac

workdir="$(mktemp -d)"
trap 'rm -rf -- "$workdir"' EXIT

archive="${workdir}/lychee.tar.gz"
curl -fsSL --retry 3 --retry-delay 2 --retry-all-errors -o "$archive" \
    "https://github.com/lycheeverse/lychee/releases/download/lychee-v${LYCHEE_VERSION}/lychee-${target}.tar.gz"
echo "${sha256}  ${archive}" | sha256sum -c
tar -xzf "$archive" -C "$workdir"
sudo install -m 0755 -- "$(find "$workdir" -type f -name lychee | head -n 1)" /usr/local/bin/lychee
