#!/usr/bin/env bash
set -euo pipefail

readonly failed='{"event":"dep_scan","status":"failed"}'
readonly passed='{"event":"dep_scan","status":"passed"}'

if [[ $# -gt 0 ]]; then
  if uvx pip-audit -r "$1"; then
    printf '%s\n' "${passed}"
  else
    printf '%s\n' "${failed}" >&2
    exit 1
  fi
else
  if uv export --frozen --all-groups --no-emit-project | uvx pip-audit -r /dev/stdin; then
    printf '%s\n' "${passed}"
  else
    printf '%s\n' "${failed}" >&2
    exit 1
  fi
fi
