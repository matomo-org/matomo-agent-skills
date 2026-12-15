# Shared by the matomo-develop hooks. Sourced, not executed.
#
# matomo_root <dir>: prints the Matomo checkout, standalone plugin repository or host repository that
# contains <dir>, or nothing. A Matomo checkout has core/Version.php and plugins/; a standalone plugin
# repository has plugin.json at its root; a host repository has neither and tracks exactly one
# vendored core, `<d>/core/Version.php` in one immediate subdirectory (as the profile resolver detects
# it). Inside a submodule plugin of a checkout, the checkout wins.
matomo_root() {
  local probe="$1" root cores
  while [ ! -d "$probe" ] && [ "$probe" != "/" ] && [ "$probe" != "." ]; do
    probe="$(dirname "$probe")"
  done
  root="$(git -C "$probe" rev-parse --show-superproject-working-tree 2>/dev/null || true)"
  if [ -n "$root" ] && [ -f "$root/core/Version.php" ] && [ -d "$root/plugins" ]; then
    printf '%s\n' "$root"; return
  fi
  root="$(git -C "$probe" rev-parse --show-toplevel 2>/dev/null || true)"
  if [ -n "$root" ] && { { [ -f "$root/core/Version.php" ] && [ -d "$root/plugins" ]; } || [ -f "$root/plugin.json" ]; }; then
    printf '%s\n' "$root"; return
  fi
  if [ -n "$root" ] && [ ! -f "$root/core/Version.php" ] && [ ! -f "$root/plugin.json" ]; then
    cores="$(git -C "$root" ls-files -- '*/core/Version.php' 2>/dev/null | awk -F/ 'NF == 3 { print $1 }')"
    if [ -n "$cores" ] && [ "$(printf '%s\n' "$cores" | wc -l)" -eq 1 ] && [ -f "$root/$cores/core/Version.php" ]; then
      printf '%s\n' "$root"
    fi
  fi
}

# plan_record <root> [session]: prints the plan record path for <root>, its current branch and the
# agent session. Two sessions on one checkout and branch (core and a submodule plugin, say) would
# otherwise overwrite each other's record and edit on each other's plan. Without a session id
# (Codex) the record is per branch. The skill resolves the path through this function too ("Plan
# record" in SKILL.md), so there is one copy.
plan_record() {
  local root="$1" session="${2:-}" branch suffix=""
  branch="$(git -C "$root" rev-parse --abbrev-ref HEAD 2>/dev/null || echo HEAD)"
  [ -n "$session" ] && suffix="-$(printf %s "$session" | tr -c 'A-Za-z0-9' _)"
  printf '%s/%s-%s%s.md\n' "${TMPDIR:-/tmp}/matomo-develop" \
    "$(printf %s "$root" | tr -c 'A-Za-z0-9' _)" "$(printf %s "$branch" | tr -c 'A-Za-z0-9' _)" "$suffix"
}

# The skill name the deny message tells the agent to run: namespaced when loaded as a plugin.
skill_ref() {
  if [ -n "${CLAUDE_PLUGIN_ROOT:-}" ]; then echo "matomo:matomo-develop"; else echo "matomo-develop"; fi
}
