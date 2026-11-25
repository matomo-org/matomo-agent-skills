---
name: matomo-dev-review
description: Full developer review of a Matomo core or plugin change — everything the CI release review checks (security, privacy, correctness, stability, compatibility, public docs), plus engineering quality (idiomatic code, conventions, structure, test adequacy) and verification that the local development guardrails were applied (minimal change, no drive-by refactors, checks and tests run, gaps stated). Respects the owning plugin's profile (PHP/Matomo envelope, Vue style variant, exclusions). Use when asked to review a branch, PR, commit range or working tree before pushing or merging, or to review a colleague's or third-party Matomo PR in depth.
---

# Matomo Dev Review

A review a developer reads and acts on. It is the CI review plus two more passes, so anything the CI
review would flag, this flags too — at the same severity. Pass 1 also reports the `major` and
`minor` release findings the CI gate leaves out. After `matomo-develop`, a `major` finding here
means development missed a rule.

Rules and procedures live in `<this-skill-dir>/../matomo-rules/`.

## Target

Per `matomo-rules/references/review-target.md`: explicit range or PR first, else the current branch
against its resolved dev branch. Review the working tree instead only when the user asks for it
(then use `git diff HEAD` plus untracked files, and `resolve_profile.py --worktree`).

## Pass 1 — Release (the CI procedure, all findings)

Run `matomo-rules/references/release-review.md` in full with `release`-tier rules, including its
evidence boundary, size-based dispatch and inventories. Read-only: do not run tests or builds in
this pass. When the user points you to plans or decision records outside the repository, use them
to *annotate* findings ("accepted in <source>"), never to lower or drop them.

## Pass 2 — Engineering quality

Apply the `quality`-tier rules of the resolved profile to the changed lines, running their `Check:`
lines as `release-review.md` step 5 does, and read the change for:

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
  reformatting, submodule bumps and stray files are findings; list them so they can be split out.
- `DEV-04` — is the intent stated and testable? Unresolved user-visible ambiguity is a finding; how a
  security fix is described is guidance for writing it (`matomo-develop` step 6), not a finding.
- `DEV-05`/`DEV-06`/`TEST-02` — tests added for a fix or behaviour change; PR/commit notes on what
  was run. If a PR exists, `gh pr checks <n>` shows the CI state; report failing required checks.
  If the user wants direct verification and a DDEV environment is available, offer to run the
  static checks and tests from `references/tooling.md` on the changed paths — ask first.
- `DEV-07` — known gaps and skipped checks stated in the PR description.
- `DEV-05`, `DEV-06` and `DEV-07` judge a record of what was run. Commit messages are not where
  that record lives, so with no PR description and no `matomo-develop` hand-back there is nothing
  to judge: report no finding under these rules, and say once under "Not verified" that no PR or
  hand-back was available. Evidence in the code still counts: a test that cannot pass at head is
  evidence for the defect it exposes, reported once under that defect's rule.
- `DEV-08` — compare the PR's "Inventory" section, if any, with the inventories pass 1 derived.
  Every row it claims `met` that pass 1 found `unmet` is a `DEV-08` finding next to the pass 1
  finding for the defect. Rows pass 1 found that the section omits are listed in the same finding.
- `RISK-*` — classify the change's risk yourself with `matomo-rules/references/risk.md`, from the
  diff, the pass 1 inventories and their `risk_signals`; it fills the `Risk` block of the output
  whether or not the PR has a Risk section. With a PR description or hand-back, compare its Risk section with the signals and
  your classification:
  - an area whose signal fires and that is neither listed nor dismissed, a test reported as done that
    the diff does not contain, or a measurement that could not have produced the stated result is
    `RISK-04`; a measurement you cannot check either way goes under "Not verified";
  - a different level or a dismissal you would not make goes into the Risk block as
    `differs: <area> <theirs> → <yours>: <reason>`, not into a finding;
  - no Risk section although a signal fires is `RISK-01`;
  - an expected local or CI item, for the level the section states, that is neither done nor
    postponed is `RISK-03` (release QA items are not required); with a PR, a CI item counts as
    covered once its CI jobs pass (`gh pr checks`).

  Without either record, report no `RISK-*` finding, like `DEV-05`..`DEV-07`. Claims and gaps in the
  Risk section are reported only under `RISK-*`, never again under `DEV-07` or `DEV-08`. A postponed
  item is not an acceptance: it never annotates or lowers a finding. Risk never changes a pass 1
  severity.

## Output

```markdown
## Matomo dev review: <Ready | Ready after minor fixes | Changes required>

**Target:** `<base-sha7>...<head-sha7>` (<n> commits) · <components with php/matomo envelope and variants>
**Intent:** <one line, and whether it was stated or inferred>

### Release
1. **blocking** `<path>:<line>` — `<RULE-ID>` [<rows>] — <defect, consequence, fix>

### Quality
2. **major** `<path>:<line>` — `<RULE-ID or "idiom">` — <issue, precedent to follow, fix>

### Guardrails
3. **major** — `DEV-02` — <hunks that do not belong, or missing evidence>
4. **major** — `RISK-04` — <signal area neither listed nor dismissed, or a claim the diff contradicts>

### Risk
Overall: <high | medium | low | none listed> · PR Risk section: <matches | see findings | absent | no PR or hand-back>
- <area>: <level> — <trigger, `path:line`> — expects: <item> (<done | postponed | missing>), ...
- <area>: not listed: <reason> (`path:line` of the signal)
- differs: <area> <theirs> → <yours>: <reason>

### Checked
- Rule sets: <list> · disabled by profile: <IDs with reason, or none>
- Inventories: <n> inputs (<m> unmet) · <n> sinks (<m> unmet) · <n> stored-state rows (<m> unmet) · <n> behaviour rows (<m> unmet) · <reviewable size> lines
- Passes: security <sub-agent | inline: reason> · stored-state <sub-agent | inline: reason | no rows> · behaviour <sub-agent | inline: reason | no rows>
- Verification: <n> gating candidates, <k> dropped[: `<RULE-ID>` `<path>:<line>` — dropped by `<path>:<line>`; ...]
- Rows: <n> unmet answers, all in findings above[, dropped: <row IDs>]
- Open: <every `open` answer line to a floor-carrying question, or none>
- Not verified: <what could not be assessed and why, or none>
```

- Verdict: `Changes required` if any blocking finding, or any major finding in any section that
  is not annotated as accepted (`accepted in <source>`); `Ready after minor fixes` if only minors
  and accepted majors remain, or when there is any `Open` answer; `Ready` otherwise. An acceptance never changes a finding's severity
  and never applies to a blocking one: it stays listed so the person merging decides knowingly.
- Copy the template's headings and line labels literally (`- Passes:`, not `- **Passes:**`).
- Omit empty sections, except `Risk`, which is always present (`Overall: none listed` when your
  classification lists no area); say `No findings.` under Release when it is empty. `RISK-*`
  findings go under Guardrails.
- Findings are specific: file and line (every `path:line`, also inside the text, is the full
  repository-relative path and a line of the file at head), the rule, the concrete consequence, the smallest fix. Group repeated instances of one issue into one finding listing the locations: the same rule and
  the same kind of problem is one issue, whether it occurs in one file or several.
- Do not fix code during the review unless the user asks; then switch to `matomo-develop`.
