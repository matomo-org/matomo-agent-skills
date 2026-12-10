---
name: matomo-dev-review
description: Full developer review of a Matomo core or plugin change, including a repository that vendors Matomo core in a subdirectory, such as Matomo for WordPress — everything the CI release review checks (security, privacy, correctness, stability, compatibility, public docs), plus engineering quality (idiomatic code, conventions, structure, test adequacy) and verification that the local development guardrails were applied (minimal change, no drive-by refactors, checks and tests run, gaps stated). Respects the owning plugin's profile (PHP/Matomo envelope, Vue style variant, exclusions) and applies the criteria of the companion skills installed beside it (other domains' skills in the same skill set) that the profile requires or whose description covers the changed code. Use when asked to review a branch, PR, commit range or working tree before pushing or merging, or to review a colleague's or third-party Matomo PR in depth.
---

# Matomo Dev Review

A review a developer reads and acts on. It is the CI review plus two more passes, so anything the CI
review would flag, this flags too — at the same severity, except that a finding resting on an
unconfirmed fact is capped at `major` (see Output). Pass 1 also reports the `major` and
`minor` release findings the CI gate leaves out. After `matomo-develop`, a `major` finding here
means development missed a rule.

Rules and procedures live in `<this-skill-dir>/../matomo-rules/`.

## Target

Per `matomo-rules/references/review-target.md`: explicit range or PR first, else the current branch
against its resolved dev branch. Review the working tree instead only when the user asks for it
(then use `git diff HEAD` plus untracked files, and `resolve_profile.py --worktree`).

If the profile resolver reports `out_of_scope` (exit `3`), the repository is neither Matomo core, a
plugin nor a host repository that vendors Matomo core (`matomo-rules/references/profiles.md`): do
not review it. Write only the heading with `Not applicable` and the Target line with
the resolver's reason.

## Depth by risk

Run the risk pass (`matomo-rules/references/risk-pass.md`) first, once the rows are enumerated
(`release-review.md` step 6), with the PR or hand-back as its record. A changed file is `deep` when
an area listed `high` cites it in a trigger or has it in its `risk_signals` `files`
(`inventory.py`), `standard` when an area listed `medium` does, and `light` otherwise, also under
`Overall: none listed`. A file a `failed at base` trigger cites is at least `standard`. When the
risk pass ran inline, every file is `standard`. Like the risk pass, the high-risk sub-agent never
runs inline for budget, cost or time, even when the review then exceeds its budget.

| Depth | Pass 1 | Pass 2 | Verified (step 8) |
| --- | --- | --- | --- |
| `deep` | after the inventory passes and at every size, the general read (step 7, questions 2–5) of these files runs in one high-risk sub-agent with the slice brief of step 7 (companion briefing included) and the area lines; it also traces, at head and base, the callers and consumers of each `high` trigger that no behaviour row covers, and reports an expected test the diff lacks as `TEST-03` | in full | every candidate |
| `standard` | as `release-review.md` | in full | every candidate |
| `light` | as `release-review.md` | `Check:` hits and `TEST-03` only | every candidate except `quality`-tier ones |

Candidates the high-risk sub-agent raises are always verified. Companion questions are answered in
every file whatever its depth (`matomo-rules/references/companion-skills.md`, "Questions"). The security pass, mechanical checks,
inventories and `locked` rules ignore depth; depth never changes a severity.

## Pass 1 — Release (the CI procedure, all findings)

Run `matomo-rules/references/release-review.md` in full with `release`-tier rules, including its
evidence boundary, size-based dispatch and inventories. Read-only: do not run tests or builds in
this pass. When the user points you to plans or decision records outside the repository, use them
to *annotate* findings ("accepted in <source>"), never to lower or drop them. Steps 8 and 9 run
once, after passes 2 and 3, over the candidates of all three passes.

## Pass 2 — Engineering quality

In `light` files only the `Check:` lines and `TEST-03` apply; the reading below is skipped. Apply
the `quality`-tier rules of the resolved profile to the changed lines, running their `Check:` lines
as `release-review.md` step 5 does, and read the change for:

- **Idiom and precedent** — does it look like the code around it and use the existing helpers,
  components and patterns (`DEV-03`, `ARCH-04`, `VUE-07`)? Name the precedent it should follow.
- **Structure** — responsibilities in the right layer and plugin (`ARCH-*`, `API-05`).
- **Simplicity** — anything more general, configurable or abstract than the requirement needs;
  dead code; duplicated logic.
- **Test adequacy** — is the changed behaviour covered at the right level (`TEST-03`), are the
  tests deterministic and meaningful (`TEST-04`, `TEST-05`)? A missing test for a behaviour change
  is a finding here, not in pass 1.
  Before reporting a missing or wrong test, search the existing tests for the case (by the method,
  endpoint or behaviour) and confirm the real types of the values involved; a gap a test already
  covers is not a finding.
- **Code docs** — docblock form and types, internal docblocks and comments (`DOC-06`..`DOC-09`).

Quality findings are `major` or `minor` unless they meet a severity floor, in which case they belong
in pass 1.

## Pass 3 — Development guardrails

Verify the `process` rules from the evidence available — diff, commits, PR description, CI status:

- `DEV-01`/`DEV-02` — map each hunk to the stated purpose. Unrelated hunks, refactors, renames,
  reformatting and stray files are findings; list them so they can be split out. Submodule bumps
  are `REPO-04`'s.
- `DEV-04` — is the intent stated and testable? Unresolved user-visible ambiguity is a finding; how a
  security fix is described is guidance for writing it (`matomo-develop` step 6), not a finding,
  except what `SEC-12` forbids.
- `TEST-02` — a bug fix adds its regression test, or the PR says why it can't (behaviour changes
  are `TEST-03`'s, pass 2).
- `DEV-05`/`DEV-06` — with a PR (`gh pr view [<n>] --json number,headRefOid,mergeable`) whose
  `headRefOid` is the reviewed head and that does not conflict, its required checks are the evidence
  (`gh pr checks <n> --required`): a failing check that runs tests is a `DEV-06` finding, one that
  runs PHPCS, PHPStan or a Vue build or lint a `DEV-05` finding, any other failing check none. All
  passed satisfies both. Otherwise (pending, none reported, a conflict, a differing head) report no
  finding and name the reason, and any pending checks, under "Not verified". Without a PR, or when
  the checks decide nothing, the `matomo-develop` hand-back's list of what ran is the evidence. If the user wants direct
  verification and a DDEV environment is available, offer to run the static checks and tests from
  `matomo-rules/references/tooling.md` on the changed paths — ask first.
- `DEV-07` — gaps and skipped checks are stated in the PR description or hand-back. Commit messages
  are not that record: with no PR and no hand-back, report no finding under `DEV-05`..`DEV-07` and
  say once under "Not verified" that neither was available. Evidence in the code still counts: a
  test that cannot pass at head is evidence for the defect it exposes, reported once under that
  defect's rule.
- `DEV-08` — compare the PR's "Inventory" section, if any, with the inventories pass 1 derived.
  Every row it claims `met` that pass 1 found `unmet` is a `DEV-08` finding next to the pass 1
  finding for the defect. Rows pass 1 found that the section omits are listed in the same finding.
- `DEV-09` — compare the companion-skills line and the companion questions of the `matomo-develop`
  hand-back or the PR description with the selection and questions of pass 1 (`release-review.md`
  step 2): a finding only in the cases `DEV-09` names, and "Not verified" where it says so.
- `DEV-10` — each skill the resolver reports as `missing`, and each `invalid` entry, for a reviewed
  component is a `DEV-10` finding naming it and the components it applies to; the review ran without
  its criteria there (`matomo-rules/references/companion-skills.md`, "Gaps").
- `RISK-*` — from the risk pass run for the depth. Copy its `Overall`, area and `differs` lines into
  the `Risk` block unchanged and its `unverified` lines into "Not verified"; report its candidates
  under Guardrails at their rule's severity. Claims and gaps in the Risk section are reported only
  under `RISK-*`, never again under `DEV-07` or `DEV-08`. A postponed item is not an acceptance: it
  never annotates or lowers a finding. Risk never changes a pass 1 severity.

## Output

```markdown
## Matomo dev review: <Ready | Ready after minor fixes | Changes required | Not applicable>

**Target:** `<base-sha7>...<head-sha7>` (<n> commits) · <components with php/matomo envelope and variants>
**Intent:** <one line, and whether it was stated or inferred>

### Release
1. **blocking** `<path>:<line>` — `<RULE-ID>` [<rows>] — <defect, consequence, fix>

### Quality
2. **major** `<path>:<line>` — `<RULE-ID, companion label or "no-rule">` — <issue, precedent to follow, fix>

### Guardrails
3. **major** — `DEV-02` — <hunks that do not belong, or missing evidence>
4. **major** — `RISK-04` — <signal area neither listed nor dismissed, or a claim the diff contradicts>

### Risk
Overall: <high | medium | low | none listed> · PR Risk section: <matches | see findings | absent | no PR or hand-back>
- <area>: <level> — <trigger> (`path:line`); <trigger> (`path:line`) — expects: <[CI: | QA: ]item> (<status>); ...
- <area>: not listed: <reason> (`path:line` of the signal)
- differs: <area> <theirs | absent> → <yours>: <reason>
- differs: <area>: <trigger> not named: <reason>

### Checked
- Rule sets: <list> · disabled by profile: <IDs with reason, or none>
- Companion skills: <the report line of `matomo-rules/references/companion-skills.md`>
- Not asked: <none, or one sub-bullet per `not asked:` line of `companion-skills.md`, "Questions", its source as `<skill>/<path inside the skill directory>`>
  - <`not asked:` line>
- Inventories: <n> inputs (<m> unmet) · <n> sinks (<m> unmet) · <n> stored-state rows (<m> unmet) · <n> behaviour rows (<m> unmet) · <reviewable size> lines
- Passes: security <sub-agent | inline: reason> · stored-state <sub-agent | inline: reason | no rows> · behaviour <sub-agent | inline: reason | no rows> · risk <sub-agent | inline: reason> · high-risk <sub-agent | none>
- Depth: deep <paths, or none> · standard <n> files · light <n> files
- Verification: <n> candidates, <k> dropped, <u> unverified (light), <q> not verified (no companion quote)[: `<RULE-ID or companion label>` `<path>:<line>` — dropped by `<path>:<line>`; ...][ · inline: reason]
- Rows: <n> unmet answers, all in findings above[, dropped: <row IDs>]
- Open: <every `open` answer line to a floor-carrying question (for a companion question, its `open` merged answer), and the `Unconfirmed:` fact of each finding capped at major, or none>
- Not verified: <what could not be assessed and why, or none>
```

- Verdict: `Not applicable` if the resolver reported `out_of_scope` (see Target); otherwise
  `Changes required` if any blocking finding, or any major finding in any section that
  is not annotated as accepted (`accepted in <source>`); `Ready after minor fixes` if only minors
  and accepted majors remain, or when there is any `Open` answer; `Ready` otherwise. An acceptance never changes a finding's severity
  and never applies to a blocking one: it stays listed so the person merging decides knowingly.
- A finding whose `Unconfirmed:` fact or "if" condition is the defect itself (the defect exists
  only if that fact holds) is capped at `major`, and its fact goes on the `Open` line. The cap is
  this skill's only: `matomo-ci-review` keeps such a finding `blocking`, so a capped finding is
  never annotated as accepted.
- Copy the template's headings and line labels literally (`- Passes:`, not `- **Passes:**`).
- The Companion skills line is the report line defined in
  `matomo-rules/references/companion-skills.md`, "Report line", without `below the gate`.
- Omit empty sections, except `Risk`, which is always present unless the verdict is
  `Not applicable` (`Overall: none listed` when your classification lists no area); say `No findings.` under Release when it is empty. `RISK-*`
  findings go under Guardrails.
- Findings are specific: file and line (every `path:line`, also inside the text, is the full
  repository-relative path and a line of the file at head), the rule, the concrete consequence, the
  smallest fix. Group repeated instances of one issue — the same rule and the same kind of problem, in
  one file or several — into one finding listing the locations (`release-review.md` step 9). A
  defect that several rules cover is one finding, under the most specific rule; the other rules are
  named in it, not reported again.
- Every finding cites a rule ID, a companion label (`matomo-rules/references/companion-skills.md`,
  "Findings": only where no Matomo rule covers the mechanism, under Release or Quality by its tier)
  or `no-rule`. General behaviour defects cite `COR-*` under Release; a
  departure from the surrounding code that no more specific rule covers cites `DEV-03` (`minor`)
  under Quality, never `no-rule`, and names the precedent. `no-rule` is only for a Quality
  finding no rule covers, at `major` or `minor` by impact. Before using it, check the rules of
  the finding's topic (a test finding against `tests.md`, a performance one against
  `performance.md`) and cite one that fits, then the companion questions' labels; if none does, file
  `no-rule`.
- Do not fix code during the review unless the user asks; then switch to `matomo-develop`.
