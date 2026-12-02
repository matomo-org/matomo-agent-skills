# Artefacts

Everything the orchestrator and its agents hand to each other is a file in the feature directory.
Nothing in it is committed; the code is.

```text
<root>/.ai-artefacts/<feature>/
  spec.md                   the agreed requirement, decisions and packages   (orchestrator)
  ledger.md                 status and every dispatch, result and answer     (orchestrator)
  grounding.md              what the code shows, with path:line              (grounding agent)
  risk/R<n>.md              a risk pass's area lines                         (risk agent)
  briefs/<id>.md            one per dispatch                                 (orchestrator)
  ledger/<id>.md            the agent's steps, for resuming                  (agent)
  handoff/<id>.md           the agent's result                               (agent)
  handoff/<pkg>-review.md   the review report, unchanged                     (orchestrator)
  handoff/<pkg>-recheck<n>.md   a re-check report, unchanged                 (orchestrator)
  qa/plan.md                the QA document of `matomo-qa`                   (QA plan agent)
  qa/run<n>.md              a QA run report                                  (QA run agent)
  qa/screenshots/run<n>/    the screenshots of a run                         (QA run agent)
  handback.md               the hand-back to the user                        (orchestrator)
```

Ids: `G1`, `G2` for grounding; `R1`, `R2` for risk passes; `P1`, `P2` for packages; `F` for the review of the whole feature
and its fixes; `P1-fix1`, `P1-fix2` for the fix rounds of a package; `QA-plan` for the QA document,
`QA-run1`, `QA-run2` for the QA runs, `QA-fix1`, `QA-fix2` for the fixes of their findings and of
the re-checks of those fixes, `QA-recheck1` for those re-checks. The number of a new grounding,
risk pass, fix, re-check or QA run is one above the highest of its kind in `briefs/`, or in `handoff/` for a
re-check, never counted from rounds, so no two briefs or reports share a number. A package's
number comes from the packages table of `spec.md`; a re-planned package gets the next one there.
A review or re-check has no brief file and no ledger: its prompt is the filled brief of
`matomo-develop/references/review-brief.md`, and one that fails is run again. A QA agent's output
replaces its handoff, except for a run that did not start, which says why in
`handoff/QA-run<n>.md`.

## spec.md

```markdown
# <feature title>

Source: <path of the ticket or file named by the user | conversation of <date>>
Checkout: `<root>` · branch `<branch>` · base `<sha>`
Class: <trivial | standard | surface>

## Requirement
<as the user gave it; for a named file, a link and the parts that matter>

Observable: <what is true after the change that is not now>

## Decided by the user
- <question> — "<answer in the user's words>" (<date>)

## Out of scope
- <what the change does not do, and whether it is a follow-up>

## QA
- Run against the checkout's DDEV instance — "<the user's grant in their words, and the runs it
  covers>" (<date>) | not granted | not asked: <no observable behaviour> | to ask at the QA step

## Risk
`risk/R<n>.md` · Overall: <high | medium | low | none listed | not classified: comments, docblocks,
log messages or tests only>
- <area>: <level> — <triggers with `path:line`>
  - <item> — <now: <package id> | postpone: runs on CI | postpone: QA step | postpone: <reason>>
  - Confirmed by the user: "<the user's words>" (<date>)        (high areas only)

## Grounding
`grounding.md` · <components with their php/matomo envelope, variants, disabled rules>

## Packages
| ID | Delivers | Builds on | Acceptance |
| --- | --- | --- | --- |
| P1 | <what is true when it is done> | — | <a command or a named test per check> |

## Acceptance of the feature
- <checks over all packages, when there are several>
```

"Decided by the user" holds only what the user said. A choice of the orchestrator or of an agent
is not one; it lives in the agent's plan and in the handoff's "Decisions". The lines here are what
the review receives as `<decisions>`.

"Risk" holds the latest classification, with the areas reviews added (`SKILL.md`, "Review
rounds"), and is where every expected item is assigned. A confirmation is the user's words, like a
line of "Decided by the user", but it is not one: it never reaches a reviewer as a decision.

"QA" records the grant and nothing else: never a password, token or session value, which reach the
QA run agent in its dispatch prompt only.

## ledger.md

```markdown
# <feature> — orchestrator ledger

| Step | Agent | Status | Artefact |
| --- | --- | --- | --- |
| G1 grounding | sonnet | done | grounding.md |
| R1 risk | sonnet | done: medium | risk/R1.md |
| P1 implement | opus | done `<base>..<head>` | handoff/P1.md |
| P1 review | opus | Changes required | handoff/P1-review.md |
| P1 fix 1 | opus | running, base `<sha>` | briefs/P1-fix1.md |
| QA plan | sonnet | done, head `<sha>` | qa/plan.md |
| QA run 1 | opus | Failed | qa/run1.md |
| R2 final risk | opus | done: corrected | risk/R2.md |

## Findings
| # | Package | Round | Severity | Rule | Where | Relation | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | P1 | review | major | `SEC-10` | `plugins/X/API.php:42` | new | fixed in fix 1 |
| 2 | P1 | recheck 1 | major | `SEC-10` | `plugins/X/Controller.php:88` | recurs #1 (sibling) | stopped: re-plan |
| 3 | QA | run 1 | major | `SEC-02` | `Q4` `<surface>` | new | fixed in QA fix 1 |

## <date time> — <event>
Did: <dispatched … | accepted … | sent back … because … | asked the user … | the user answered …>
Result: <what came back, in one or two lines, with the file>
Next: <the next step, or none>
```

The status table is rewritten on every change and the findings table only grows; the entries are
only appended. `Relation` is `new`, `recurs #n` or `reverses #n`, and is what the decision on a
further round is read from (`SKILL.md`, "Review rounds"). Each decision to run, skip or stop a
round is an entry with its reason.

## grounding.md

```markdown
# Grounding — <feature>

## Profile
<resolver output in short: component, php_min, matomo_min, variants, disabled rules, rule files>

## Code path
<where the requirement lands; for a bug, the path that produces it — each step with path:line>

## Precedents
- `<path:line>` — <what it already does the way this change would>

## Consumers
Searched: `<each git grep command>`
| # | Symbol or pattern | Caller or reader `path:line` | Reached by | Uses the behaviour in question |
| --- | --- | --- | --- | --- |

## States
<one row per state, one column per event, as far as the code shows it; "not in the code" otherwise>

## Readers
| # | Value | Writer `path:line` | Reader `path:line` | When missing or old | Removed by |
| --- | --- | --- | --- | --- | --- |

## Scope questions
- Boundary / Existing data / Failure / Exposure / Compatibility: <what the code shows, and what
  it leaves for the user to decide>

## Surface
<public API, events, config, inputs, sinks or stored state the requirement would add or change>

## Not found / not searched
```

Rows carry facts and the line that shows them, no dispositions and no design. An empty table
states the searches that returned nothing.

## handoff/<id>.md — implement and fix

```markdown
# <id> — handoff

Status: <done | needs decision | blocked>
Commits: `<base>..<head>` — <sha subject, one per line; a fixup with the commit it targets>

## Acceptance
- <check from the brief> — `<command>` — <pass | fail: …>

## What changed
<per file group, and why it is the minimal change>

## Files
<every path changed or created, one per line>

## Checks
- `<command>` — <result> — ran on <state> | could not run: <reason>

## Decisions
- <choice> — <precedent `path:line` | pinned by test `<name>` | commit message sentence>

## Enumeration
<consumer, state and reader rows with their disposition, one line per row, by grounding row number;
rows added beyond the grounding marked as new>

## Inventory
<surface changes: each row with its answers and path:line evidence>

## API and DB changes
- <API method, event, config, table or column, from your diff> — <added | changed | removed> —
  `<path:line>` | none

## Risk
- <area>: <item> — <done: result, with dataset and environment for a measurement | postponed:
  reason>

## Findings                                   (fix handoff only)
- <finding> — <fixed in `<sha>`: how | rejected: evidence | for the user to decide>

## Unsure about or risky
- `<path:line>` — <the doubt, or the risk though not in doubt: a `log_*` migration, a permission
  gate, an archiving change> — <what would settle it, or what to look at>

## Noticed, not fixed
- `<path:line>` — <a defect that predates the change: what is wrong, how it shows> — <why the
  package did not need it fixed>

## For the user to decide
- <question> — options, evidence, what stays undone until it is answered

## Follow-ups
```

The sections follow `matomo-develop` section 6, with "API and DB changes" added for the hand-back;
a section with nothing to say is omitted, except Status, Commits, Acceptance, Files, Checks and
API and DB changes. The orchestrator copies the "Findings" lines of a fix handoff, shortened to
their outcome, into the re-check brief.

A QA run that did not start writes `handoff/QA-run<n>.md` as a heading `# QA-run<n> — handoff`,
`Status: did not start` and `Reason: <the stop, as matomo-qa run.md § 1 words it>`.

## handback.md

```markdown
# <feature> — hand-back

Checkout: `<root>` · branch `<branch>` · `<base>..<head>`

## What changed
## Commits
## Checks
## Reviews
## Decisions
## Enumeration and inventory
## Follow-ups

## Review manually
- `<path:line>` | `<check id>` — <what to look at> — <why: unsure or risky (the handoffs'
  "Unsure about or risky") | rejected | accepted by <who> (the ledger's findings table) |
  mechanism added by a fix (the fix handoffs) | could not run (the QA section below)>

## API and DB changes
- <API method, event, config, table or column, from the "API and DB changes" of the implement and
  fix handoffs, merged to the state at head> — <added | changed | removed> — `<path:line>`

## Risk
<the section of `matomo-rules/references/risk-pass.md` "The Risk section", from `## Risk` of
spec.md and the handoffs' "Risk", as verified by the final risk pass `risk/R<n>.md`>

## Noticed, not fixed
- `<path:line>` | `<check id>` — <what is wrong, how it shows> — <why the feature did not need
  it fixed; from each handoff's "Noticed, not fixed", each `known defect` under "Known defects"
  of `qa/plan.md`, and each run finding with an `Unconfirmed:` sentence that was not fixed>

## QA
Verdict: <over each check's latest result: Failed when one is `fail`; else Incomplete when one is
`could not run` marked `could show major` (`matomo-qa` `run.md` § 5), or no run reported it; else
Passed> |
not run: <reason>; `qa/plan.md` is the manual test plan | skipped: <reason>
- Checks: <id — result — `qa/run<n>.md`, from the latest run with a row for it>
- Manual steps: <each failed check from its finding's steps; each could-not-run check from the
  "Manual steps" of that run, or from `qa/plan.md` when no run reported it>
- Created in the instance: <every record of every run, stopped ones included, as the reports
  list them>
- Screenshots: `qa/screenshots/run<n>/`

## PR
Title: <title>
<purpose, behaviour change, changelog and test notes, then "Decisions", "Inventory", "Risk" and
"Checks">
Attach: <screenshot paths>
```

The first sections follow `matomo-develop` section 6 and are summaries of the handoffs, with their
paths. A section with nothing to say says `none`.
