#!/usr/bin/env bash
# Put nvm's default Node on PATH when it is not already there, then return.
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
# It is a no-op when npm already resolves, so an interactive run keeps whichever version the
# developer selected. Nothing is installed or downloaded.

if ! command -v npm >/dev/null 2>&1; then
  __vd_nvm_dir="${NVM_DIR:-${HOME}/.nvm}"
  __vd_bin=""

  # `default` may name an exact version ("v22.23.4"), a major line ("22"), or another alias.
  # Match it as a prefix and take the highest version that actually ships npm.
  if [ -r "${__vd_nvm_dir}/alias/default" ]; then
    __vd_want="$(cat "${__vd_nvm_dir}/alias/default" 2>/dev/null)"
    if [ -n "${__vd_want}" ]; then
      __vd_bin="$(
        ls -d "${__vd_nvm_dir}/versions/node/v${__vd_want#v}"*/bin 2>/dev/null |
          sort -V |
          while IFS= read -r __vd_candidate; do
            [ -x "${__vd_candidate}/npm" ] && printf '%s\n' "${__vd_candidate}"
          done |
          tail -1
      )"
    fi
  fi

  # No usable default: fall back to the highest installed version that ships npm.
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

  unset __vd_nvm_dir __vd_want __vd_bin __vd_candidate
fi
