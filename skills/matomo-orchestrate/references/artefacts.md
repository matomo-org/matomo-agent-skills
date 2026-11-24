# Artefacts

Everything the orchestrator and its agents hand to each other is a file in the feature directory.
Nothing in it is committed; the code is.

```text
<root>/.ai-artefacts/<feature>/
  spec.md                   the agreed requirement, decisions and packages   (orchestrator)
  ledger.md                 status and every dispatch, result and answer     (orchestrator)
  grounding.md              what the code shows, with path:line              (grounding agent)
  briefs/<id>.md            one per dispatch                                 (orchestrator)
  ledger/<id>.md            the agent's steps, for resuming                  (agent)
  handoff/<id>.md           the agent's result                               (agent)
  handoff/<pkg>-review.md   the review report, unchanged                     (orchestrator)
  handoff/<pkg>-recheck<n>.md   a re-check report, unchanged                 (orchestrator)
```

Ids: `G1`, `G2` for grounding; `P1`, `P2` for packages; `F` for the review of the whole feature
and its fixes; `P1-fix1`, `P1-fix2` for the fix rounds of a package. A review or re-check has no
brief file and no ledger: its prompt is the filled brief of
`matomo-develop/references/review-brief.md`, and one that fails is run again.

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

## ledger.md

```markdown
# <feature> — orchestrator ledger

| Step | Agent | Status | Artefact |
| --- | --- | --- | --- |
| G1 grounding | sonnet | done | grounding.md |
| P1 implement | opus | done `<base>..<head>` | handoff/P1.md |
| P1 review | opus | Changes required | handoff/P1-review.md |
| P1 fix 1 | opus | running, base `<sha>` | briefs/P1-fix1.md |

## Findings
| # | Package | Round | Severity | Rule | Where | Relation | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | P1 | review | major | `SEC-10` | `plugins/X/API.php:42` | new | fixed in fix 1 |
| 2 | P1 | recheck 1 | major | `SEC-10` | `plugins/X/Controller.php:88` | recurs #1 (sibling) | stopped: re-plan |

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

## Findings                                   (fix handoff only)
- <finding> — <fixed in `<sha>`: how | rejected: evidence | for the user to decide>

## For the user to decide
- <question> — options, evidence, what stays undone until it is answered

## Follow-ups
```

The sections follow `matomo-develop` section 6; a section with nothing to say is omitted, except
Status, Commits, Acceptance, Files and Checks. The orchestrator copies the "Findings" lines of a
fix handoff, shortened to their outcome, into the re-check brief.
