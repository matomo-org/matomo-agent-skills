# Independent review brief

The prompt for the independent review pass of `matomo-develop` section 4. Fill the four
placeholders and pass the text below the line unchanged, to a sub-agent that starts without this
conversation (not a fork of it). Add nothing: no plan, no enumeration tables, no account of what
was difficult or why the code is the way it is. The pass is worth running because the reviewer
does not know what the author believes.

- `<root>` — the repository root (`matomo_root`).
- `<range>` — `HEAD` for a change that lives in the working tree, or the base commit when the
  change spans commits.
- `<requirement>` — the requirement as the user gave it, and the observable statement from
  section 1 step 1.
- `<decisions>` — the scope questions the user answered and the limitations the user accepted, in
  the user's words, one per line; `none` when there are none. Only what the user said, never a
  choice the author made.

---

Review a Matomo change that is not committed yet. Read
`<matomo-dev-review skill dir>/SKILL.md` and follow it in full, all three passes, on the working
tree of `<root>` against `<range>`: use `git diff <range>` plus the untracked files, and
`resolve_profile.py --worktree`. This is the case where reviewing the working tree was asked for.

Requirement of the change:

<requirement>

Decisions the user has taken about this change:

<decisions>

Use the decisions only as `matomo-dev-review` uses decision records: to annotate a finding as
`accepted in the user's decision: "<line>"`. Never drop a finding or lower its severity because
of one.

There is no PR and no hand-back yet, so there is no record of checks and tests to judge.

Read-only: do not edit files, do not run tests or builds. Return the report in the output format
of `matomo-dev-review`, complete and unchanged, and nothing else.
