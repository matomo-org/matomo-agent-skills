# Independent review briefs

Two prompts for `matomo-develop` section 4: the full review of a change, and the re-check of the
fixes to its findings. `matomo-orchestrate` dispatches the same two.

## Review brief

Fill the four placeholders and pass the text below the line unchanged, to a sub-agent that starts without this
conversation (not a fork of it). Add nothing: no plan, no enumeration tables, no account of what
was difficult or why the code is the way it is. The pass is worth running because the reviewer
does not know what the author believes.

- `<root>` — the repository root (`matomo_root`).
- `<range>` — `HEAD` for a change that lives in the working tree, or the base commit when the
  change is committed locally or spans commits.
- `<requirement>` — the requirement as the user gave it, and the observable statement from
  section 1 step 1.
- `<decisions>` — the scope questions the user answered and the limitations the user accepted, in
  the user's words, one per line; `none` when there are none. Only what the user said, never a
  choice the author made.

---

Review a Matomo change in a local checkout that has no PR yet. Read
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

Start each sub-agent the review asks for with the model you run on, set explicitly (the `model`
of the agent call), never left to a default.

Read-only: do not edit files, do not run tests or builds. Return the report in the output format
of `matomo-dev-review`, complete and unchanged, and nothing else.

## Re-check brief

For the re-check of fixes. Same rules: a sub-agent without this conversation, the text below the
line unchanged, nothing added.

- `<root>`, `<requirement>`, `<decisions>` — as above; `<decisions>` now includes what the user
  decided about findings.
- `<fix-range>` — the commit before the first fix, or `HEAD` when the fixes are uncommitted and
  the reviewed change is committed. When change and fixes are both uncommitted there is no fix
  range: give the range of the review, and the reviewer takes the fixes from the findings.
- `<report>` — the report being answered, complete and unchanged.
- `<outcomes>` — one line per finding of that report: `#<n> fixed`, `#<n> rejected: <the evidence
  in one sentence, with path:line>`, or `#<n> decided by the user: "<the user's words>"`. Nothing
  about how a fix works.
- `<earlier>` — the findings of the rounds before that report, one line each with rule and
  `path:line`, or `none`.

---

Re-check the fixes to a review of a Matomo change in a local checkout. Read
`<matomo-dev-review skill dir>/SKILL.md`; its rules, severities and output format apply. Work on
the working tree of `<root>`; the fixes are `git diff <fix-range>` plus untracked files.

Requirement of the change:

<requirement>

Decisions the user has taken about this change:

<decisions>

The review being answered:

<report>

What the author says happened to each finding:

<outcomes>

Findings of earlier rounds:

<earlier>

Do three things, and only these:

1. **Each finding of the report.** Decide from the code at head whether it still holds. For one
   said to be fixed, look for the same defect at the sibling places as well as at the cited line.
   For one said to be rejected, check the evidence given; it stays a finding when the evidence
   does not show what it claims. A finding the user decided is annotated, as `matomo-dev-review`
   annotates decision records.
2. **The fix range as a change of its own.** Run all three passes of `matomo-dev-review` on it:
   what the fixes add or alter, and what described the old behaviour and is now wrong. Lines
   outside the fix range are not reviewed again, except where a fix changes what they do.
3. **Relation to earlier findings.** Mark every finding you report as `new`, `recurs: <the
   earlier finding>` when it is the same defect at the same or a sibling place, or `reverses:
   <the earlier finding>` when acting on it would undo what an earlier finding asked for.

Start each sub-agent the review asks for with the model you run on, set explicitly (the `model`
of the agent call), never left to a default.

Read-only: do not edit files, do not run tests or builds. Return a report in the output format of
`matomo-dev-review`, with the verdict line `## Matomo dev review (re-check): <verdict>`, each
finding carrying its relation, and a first section "Answered" that lists every finding of the
report as `resolved`, `still holds` or `accepted`. Nothing else.
