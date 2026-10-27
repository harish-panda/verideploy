#!/usr/bin/env bash
# Put the Node version this project pins on PATH when it is not already there, then return.
#
# nvm activates Node from an interactive shell startup file (`nvm use default` in ~/.zshrc),
# so a script started non-interactively -- by an editor task, a git hook, cron, CI acting as
# a plain shell, or another script -- begins without `node` or `npm` even though the machine
# has both. Scripts that need npm source this file first so those runs work without anyone
# editing a shell startup file.
#
# Source it; do not execute it:
#     . "$(dirname "$0")/lib/node-env.sh"
#
# The version comes from apps/portal/.nvmrc, which is also what CI installs, so a local run
# and a CI run use the same Node. nvm's `default` alias is the fallback when .nvmrc is absent
# or that version is not installed. It is a no-op when npm already resolves, so an
# interactive run keeps whichever version the developer selected. Nothing is downloaded.

if ! command -v npm >/dev/null 2>&1; then
  __vd_nvm_dir="${NVM_DIR:-${HOME}/.nvm}"
  __vd_lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
  __vd_bin=""

  # Highest installed version whose directory name starts with $1 and that ships npm.
  __vd_resolve() {
    [ -n "${1:-}" ] || return 0
    ls -d "${__vd_nvm_dir}/versions/node/v${1#v}"*/bin 2>/dev/null |
      sort -V |
      while IFS= read -r __vd_candidate; do
        [ -x "${__vd_candidate}/npm" ] && printf '%s\n' "${__vd_candidate}"
      done |
      tail -1
  }

  # 1. The version the project pins, so scripts match CI exactly.
  if [ -r "${__vd_lib_dir}/../../../apps/portal/.nvmrc" ]; then
    __vd_bin="$(__vd_resolve "$(tr -d ' \t\r\n' < "${__vd_lib_dir}/../../../apps/portal/.nvmrc")")"
  fi

  # 2. nvm's default alias: an exact version, a major line, or another alias.
  if [ -z "${__vd_bin}" ] && [ -r "${__vd_nvm_dir}/alias/default" ]; then
    __vd_bin="$(__vd_resolve "$(cat "${__vd_nvm_dir}/alias/default" 2>/dev/null)")"
  fi

  # 3. Anything installed that ships npm.
  if [ -z "${__vd_bin}" ]; then
    __vd_bin="$(
      ls -d "${__vd_nvm_dir}"/versions/node/*/bin 2>/dev/null |
        sort -V |
        while IFS= read -r __vd_candidate; do
          [ -x "${__vd_candidate}/npm" ] && printf '%s\n' "${__vd_candidate}"
        done |
        tail -1
    )"
  fi

  if [ -n "${__vd_bin}" ]; then
    PATH="${__vd_bin}:${PATH}"
    export PATH
  fi

  unset -f __vd_resolve 2>/dev/null || true
  unset __vd_nvm_dir __vd_lib_dir __vd_bin __vd_candidate
fi
