#!/usr/bin/env bash
# Regenerates .github/workflows/actions.lock with GitHub's gh-actions-lock
# extension, keeping the workflows' full-SHA refs, then verifies it.
# Installs the checksum-verified extension binary when missing.
# Pass --verify to check the lockfile online without regenerating it (needs a
# GitHub login), or --verify-local for the offline check that every action ref
# has a lockfile entry (needs no token, so the prek hook can run it in CI).
set -euo pipefail
cd "$(dirname "$0")/.."

expected_version=v0.5.1

install_extension() {
  local platform sha install_dir
  platform="$(uname -s | tr '[:upper:]' '[:lower:]')-$(uname -m | sed -e 's/x86_64/amd64/' -e 's/aarch64/arm64/')"
  case "$platform" in
    linux-amd64)
      sha=94009f287cfcc046ff371824824c203a8a44c981ca2dac344052744897c29c3a
      ;;
    linux-arm64)
      sha=b51f0ba96784950bf945272c7e0d3f9fb4c53d378b37070f8eb6cdbe71b190a8
      ;;
    darwin-amd64)
      sha=daed4b624525ca04e088e1310dd80e06a410116ece41554b9f1d582b93a2c909
      ;;
    darwin-arm64)
      sha=223fa3e843a560a23964a5d0e037f500ad42b4e0c57b995f1ec99766355ae11e
      ;;
    *)
      echo "No pinned checksum for $platform; refusing to install an unverified binary." >&2
      exit 1
      ;;
  esac

  install_dir="${XDG_CACHE_HOME:-$HOME/.cache}/gh-actions-lock-${expected_version}/gh-actions-lock"
  mkdir -p "$install_dir"
  gh release download "$expected_version" --repo github/gh-actions-lock \
    --pattern "$platform" --output "$install_dir/gh-actions-lock" --clobber
  echo "${sha}  ${install_dir}/gh-actions-lock" | shasum -a 256 --check --quiet
  chmod +x "$install_dir/gh-actions-lock"
  gh extension remove actions-lock >/dev/null 2>&1 || true
  (cd "$install_dir" && gh extension install .)
}

version=$(gh actions-lock --version 2>/dev/null || true)
if [[ $version != "actions-lock version $expected_version" ]]; then
  install_extension
fi

case ${1-} in
  --verify-local)
    gh actions-lock --verify-local
    ;;
  --verify)
    gh actions-lock --verify
    ;;
  *)
    gh actions-lock --no-interactive --no-narrow
    gh actions-lock --verify
    ;;
esac
