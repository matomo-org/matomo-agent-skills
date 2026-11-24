#!/usr/bin/env bash
#
# matomo-develop: PreToolUse hook for the file-editing tools (Claude Code only).
#
# Denies an edit to a file a Matomo checkout or plugin repository would commit until the
# matomo-develop plan record for that repository and branch exists. It does not plan; it only
# enforces that planning ran. Takes no decision outside Matomo repositories, for paths git ignores,
# or when MATOMO_DEVELOP_GATE=off (set by the CI review workflow).
set -euo pipefail
[ "${MATOMO_DEVELOP_GATE:-on}" = "off" ] && exit 0
. "$(dirname "$0")/lib.sh"

input="$(cat)"
printf '%s' "$input" | grep -Eq '"(Edit|Write|MultiEdit|NotebookEdit)"' || exit 0

# The edited path decides, not the cwd.
target="$(printf '%s' "$input" \
  | grep -oE '"(file_path|notebook_path)"[[:space:]]*:[[:space:]]*"([^"\\]|\\.)*"' \
  | head -1 | sed -E 's/^[^:]*:[[:space:]]*"//; s/"$//; s/\\"/"/g; s/\\\\/\\/g' || true)"
case "$target" in
  "") abs="$PWD" ;;
  /*) abs="$target" ;;
  *)  abs="$PWD/$target" ;;
esac

root="$(matomo_root "$abs")"
[ -n "$root" ] || exit 0

# Ignored by git: no commit can carry it. Ask the innermost repository, since check-ignore at a
# superproject refuses paths inside a submodule.
if [ -n "$target" ]; then
  probe="$abs"
  while [ ! -d "$probe" ] && [ "$probe" != "/" ]; do probe="$(dirname "$probe")"; done
  inner="$(git -C "$probe" rev-parse --show-toplevel 2>/dev/null || true)"
  if [ -n "$inner" ] && git -C "$inner" check-ignore -q -- "$abs" 2>/dev/null; then
    exit 0
  fi
fi

# Same session id the skill reads from CLAUDE_CODE_SESSION_ID.
session="$(printf '%s' "$input" \
  | grep -oE '"session_id"[[:space:]]*:[[:space:]]*"[^"]*"' \
  | head -1 | sed -E 's/^[^:]*:[[:space:]]*"//; s/"$//' || true)"

record="$(plan_record "$root" "$session")"
[ -f "$record" ] && exit 0
# The path goes into JSON: escape what a TMPDIR could carry.
record_json="$(printf '%s' "$record" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"

cat <<JSON
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "No matomo-develop plan for this change. For a trivial change as the $(skill_ref) skill's step 2 defines it (comments or docblocks only, or a review comment applied as worded, with no behaviour change), classify its risk unless it is comments or docblocks only, and write a one-line plan (plus its risk lines) ending with the line '<!-- matomo-develop: planned -->' to ${record_json} and retry the edit. Otherwise run the skill's steps 1 and 2 first: scope the change, resolve the profile, write the plan with its inventories, ask every user-visible ambiguity, then write the plan to that path and retry the edit. That is the path the skill's 'Plan record' section resolves, except in a sub-agent whose shell has another session id than its tool calls: write it to the path named here."
  }
}
JSON
