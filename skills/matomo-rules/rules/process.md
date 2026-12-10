---
set: process
title: Development guardrails
applies: ["**"]
---

# Development guardrails

How a change is made. `matomo-develop` follows these while working; `matomo-dev-review` verifies
that they were followed. `matomo-ci-review` does not apply this set.

### DEV-01 · Smallest change that works
`process` `major`

Implement the least change that meets the requirement. Every changed hunk is traceable to the task,
a fix it requires, or a scope expansion the user approved. No speculative abstraction, options or
configurability nobody asked for. Refactors, renames and reformatting beyond the task are `DEV-02`.
A wrong behaviour change in a hunk traceable to the task is one finding under its correctness rule
(`COR-*`, `PHP-08`, …), not also `DEV-01`.

### DEV-02 · No drive-by refactors
`process` `major`

Do not refactor, rename, reformat or "clean up" code the task does not need. Note such
opportunities instead of doing them. Leave unrelated working-tree changes alone.
When the task is itself a clean-up, its scope is the code its stated purpose names and the methods
its other hunks change for it. A hunk that only renames, refactors or reformats code in a method no
other hunk changes is a drive-by: report each such hunk under this rule with its location.

### DEV-03 · Match the surrounding code
`process` `minor`

New code looks like its neighbours: same patterns, naming, helpers and structure as the file and
plugin it lives in. When the local precedent conflicts with a `quality` or `release` rule, follow the
rule for new code but do not rewrite the old code.

### DEV-04 · The requirement is testable and ambiguity is resolved
`process` `major`

State what is observably true after the change. Ask the user about ambiguities that change
user-visible behaviour, public contracts or stored data; decide internal choices from repository
precedent.

### DEV-05 · Static checks ran on the touched code
`process` `major`

PHPCBF + PHPCS and PHPStan ran on touched PHP; `vue:build` (which lints) ran for touched Vue
plugins; stylelint ran on touched Less/CSS; findings in touched code are fixed, not suppressed.
For a host repository's own code (`host`, `references/profiles.md`), the static checks are those the
host repository documents.

### DEV-06 · Relevant tests ran and pass
`process` `major`

The tests covering the change ran — serially, one suite per command — and pass. Tests that could
not run are named with the reason. Failing tests are not left for CI to find.

### DEV-07 · Gaps are stated, not hidden
`process` `minor`

Missing tests, skipped checks, known limitations and follow-ups are stated in the final summary and
the PR description.

### DEV-08 · Self-review claims are true
`process` `major`

An inventory answer, check result or test result stated in the hand-back or PR description matches
what the review re-derives. A claim of `met` for a question the review finds `unmet`, or a check
reported as run that could not have produced the stated result, is a finding in addition to the
defect itself. Claims in the Risk section are `RISK-04`'s.

### DEV-09 · Matching companion skills were applied
`process` `major`

The companion skills that `references/companion-skills.md`, "Selecting", selects for a component
(required by its profile, or matched by a specific API, hook, file type or subsystem its changed
lines use) were applied to that component as criteria, and the hand-back names them per component
in the companion-skills line, or says that none were installed or none matched. A skill that rule
selects and the line omits is a finding under this rule; a review without the line has no evidence
either way; a defect the skill's guidance describes is reported once, under the Matomo rule or
companion label that covers it, not also here.

### DEV-10 · Required companion skills are installed
`process` `major`

A companion skill a component's profile requires (`companion_skills`, `references/profiles.md`) is
installed where the change is developed or reviewed. When it is not, its criteria were not applied
to the components that require it: the hand-back or review names the skill and those components, and
the work counts as finished only once the skill is installed and applied or the gap is explicitly
accepted. A `companion_skills` entry the resolver rejects counts as such a skill: what it meant to
require was not applied.
