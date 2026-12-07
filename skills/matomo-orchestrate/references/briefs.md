# Brief templates

The orchestrator fills a template, writes it to `<feature-dir>/briefs/<id>.md` and dispatches an
agent with the path. All paths in a brief are absolute. A brief points to the spec and the
grounding by section and row; it does not copy them. The QA briefs are the exception: they carry
the parts of the spec they need as text and point to nothing else but the QA outputs, since
a QA agent, like a reviewer, works without the spec, the grounding, a plan or a handoff. `<skills>`
is the directory that holds the `matomo-*` skill directories (the parent of this skill's directory).

The review and the re-check have no template here: both briefs are in
`<skills>/matomo-develop/references/review-brief.md`.

## Grounding

```markdown
# <id> — grounding for <feature>

Feature directory: `<feature-dir>` · Checkout: `<root>` (branch `<branch>`)
Rules: `<skills>/matomo-orchestrate/references/agent-rules.md`
Output: `<feature-dir>/<grounding.md | grounding-<area>.md>`, in the form of "grounding.md" in
`<skills>/matomo-orchestrate/references/artefacts.md`. It replaces the handoff.

## Requirement
<the requirement as the user gave it, and the observable statement>

## What to establish
Read-only: edit nothing in the checkout, run no tests or builds.

1. The owning components and their profile:
   `python3 <skills>/matomo-rules/scripts/resolve_profile.py --root <root> <paths>`.
2. The code path the requirement lands on; for a bug, the path that produces it.
3. One or two places in the same file, plugin or core that already do something similar.
4. The rows of `<skills>/matomo-develop/SKILL.md` section 2, "Enumerate before the first edit":
   consumers, states, readers. Search with `git grep` over the whole checkout, submodule plugins
   included, and record every command. Trace a caller to where the value is used. Search for the
   pattern too, where the requirement is about one.
5. For each scope question of section 1 step 3 of that file: what the code shows, and what it
   leaves open.
6. Which public surface, inputs, sinks or stored state the requirement would add or change.

<for a follow-up: what the user's answers added to search for, and which sections to extend>

Facts with `path:line` only. No design, no recommendation, no dispositions: those are the
implementer's. What you did not find or did not search is said under "Not found / not searched".
```

## Risk

```markdown
# <id> — risk pass for <feature>

Feature directory: `<feature-dir>` · Checkout: `<root>` (branch `<branch>`)
Rules: `<skills>/matomo-orchestrate/references/agent-rules.md`
Output: `<feature-dir>/risk/<id>.md`, exactly the lines of the "Output" section of
`<skills>/matomo-rules/references/risk-pass.md`. It replaces the handoff.

## Change
Intent: <the observable statement of the requirement, one line>
<while planning:>
Planned paths: <the paths the grounding's Code path and Surface name, and those the spec adds>
<when the change adds or removes a docblock tag that code or the plugin contract reads:>
Tag changes: <tag, added or removed, declaration with `path:line`> — `inventory.py --planned`
does not evaluate tag signals; classify these from this line
Plan: `<feature-dir>/grounding.md` — Code path, Surface, Consumers, States, Readers<, and
`<feature-dir>/spec.md` — Decided by the user, Packages, once written>
Record: none
<at hand-back:>
Range: `<base>..<head>`
Record: `<feature-dir>/handback.md`

## How
Read `<skills>/matomo-rules/references/risk-pass.md` and do what it asks of the risk sub-agent,
with the input above. Gather the rest yourself: the components and target branch with
`resolve_profile.py`, the JSON of `inventory.py` (`--planned <paths>` while planning, `--base
<base> --head <head>` for a range), and the inventory rows — while planning, from the grounding's
tables; for a range, from the inventories of `release-review.md` step 6. Classify before you open
the record. Read-only: edit nothing in the checkout, run no tests or builds.
```

## Implement

```markdown
# <id> — <what the package delivers>

Feature directory: `<feature-dir>` · Checkout: `<root>` (branch `<branch>`)
Rules: `<skills>/matomo-orchestrate/references/agent-rules.md`
Spec: `<feature-dir>/spec.md` — Requirement, Decided by the user, Out of scope, package <id>
Grounding: `<feature-dir>/grounding.md` — <sections and row numbers that concern this package>
Earlier packages: <handoff paths, or none>
Output: `<feature-dir>/handoff/<id>.md`

## Task
<what is true when the package is done, in two or three sentences>

## Known from earlier packages
<decisions taken and finding classes met so far that this package can repeat, each with
`path:line`; omitted for the first package>

## Acceptance
- <check> — <command or named test>

## How
Read `<skills>/matomo-develop/SKILL.md` and follow it with these differences:

- **Section 1** is done: requirement, scope answers and profile are in the spec and the
  grounding. Read the rule files the profile lists and the code around the change.
- **Section 2**: take the enumeration rows from the grounding instead of searching again. You own
  the dispositions: read the cited line of every row you change or mark `unaffected`. Search
  yourself only for what your design adds — a symbol, a value or a pattern the grounding could
  not know — and mark those rows as new. A question that is the user's goes into the handoff,
  not to a guess. Write the plan record as that section says.
- **Risk**: do not run the risk pass. The risk lines of your plan are the areas of `## Risk` in
  the spec that concern your files, and the items marked `now: <id>` are yours to write and run
  (sections 3 and 5). The orchestrator compares the review's risk with the spec.
- **Section 3** as written.
- **Section 4**: do "Reconcile with the plan". Do not run the review or the risk pass, and start
  no sub-agent: the orchestrator dispatches the independent review after your handoff.
- **Section 5** as written. When it has passed, commit the package: one commit, or a few that
  each stand on their own. A check that ran before the last edit is run again first.
- **Section 6**: the handoff file takes its place. Fill its "Unsure about or risky" and "Noticed,
  not fixed" with what you met, and its "API and DB changes" from your diff: they go to the user
  as what to review by hand, as defect reports and as the change's surface.

Boundary: <what this package must not touch, and what later packages do>
```

## Fix

```markdown
# <id> — fix the findings of <report id> on <pkg>

Feature directory: `<feature-dir>` · Checkout: `<root>` (branch `<branch>`)
Rules: `<skills>/matomo-orchestrate/references/agent-rules.md`
Report: `<feature-dir>/<handoff/<pkg>-review.md | handoff/<pkg>-recheck<n>.md | qa/run<n>.md>`
Earlier rounds: <report and fix handoff paths of this package, or none>
Spec: `<feature-dir>/spec.md` — Requirement, Decided by the user, Out of scope
Implementation: `<feature-dir>/handoff/<pkg>.md` (plan decisions and enumeration; for QA findings,
every package's handoff)
Grounding: `<feature-dir>/grounding.md`
Output: `<feature-dir>/handoff/<id>.md`

## How
Read `<skills>/matomo-develop/SKILL.md` and follow section 7 on every finding of the report:

- Triage all findings before the first edit and write the triage to your ledger.
- Fix the findings whose outcome is `fix`. Leave those the user decides untouched and list them
  under "For the user to decide"; the orchestrator sends you the answers.
- Plan, implement, test and review each fix as steps 2 to 4 say, and write the fix plan to the
  plan record. Start no re-check: the orchestrator decides on one after your handoff.
- A finding that an earlier round already raised, or that asks to undo an earlier fix, is not
  fixed a second time at the same line: find why the earlier fix did not hold, and when that
  needs another design, list it under "For the user to decide" with what you found.
- Run section 5 on the whole branch state, then commit each fix: a fixup of the commit that
  introduced the fixed lines, or a new commit when the fix adds behaviour or carries a decision
  that belongs in a message (section 7, last paragraph). Do not autosquash.
- A `RISK-01` finding is a risk area the plan did not have: write and run the expected items the
  brief marks `now` for it (section 5 step 6), and list each in the handoff's "Risk".
- Fill the handoff's "Unsure about or risky", "Noticed, not fixed" and, from your fix range, "API
  and DB changes" as an implement handoff does.

<for a QA run report: "A finding names a check id and surface instead of `path:line`. Trace its
steps and expected result to the code, and pin the defect with a test that fails without the fix;
the instance is not yours to use.">

<for a `RISK-01` finding: its area with the expected items and which are `now`, from `## Risk`>

<when continuing: the user's decisions on the open findings, in the user's words>
```

## QA plan

```markdown
# QA-plan — QA document for <feature>

Feature directory: `<feature-dir>` · Checkout: `<root>` (branch `<branch>`)
Range: `<base>...<head>`
Rules: `<skills>/matomo-orchestrate/references/agent-rules.md`
Output: `<feature-dir>/qa/plan.md`. It replaces the handoff.

## Requirement
<the Requirement section of spec.md, as text>

## Decided by the user
<that section of spec.md, as text, or none>

## Out of scope
<that section of spec.md, as text, or none>

## Also cover
<only when the orchestrator asks for it: each `QA:` risk item missing from `qa/plan.md`, as
"<area>: <item>"; add a check for each, or list it as deferred or out of scope with the reason>

## How
Read `<skills>/matomo-qa/SKILL.md` and follow plan mode on the range, with `<feature-dir>/qa/` as
the output directory. Read-only: edit nothing in the checkout, commit nothing, and read nothing in
the feature directory but this brief and your ledger.
```

## QA run

```markdown
# QA-run<n> — QA run <n> for <feature>

Feature directory: `<feature-dir>` · Checkout: `<root>` (branch `<branch>`)
Range: `<base>...<head>`
Rules: `<skills>/matomo-orchestrate/references/agent-rules.md`
Plan: `<feature-dir>/qa/plan.md` · Checks: <all | the ids>
Instance: the DDEV project of `<root>` | of `<the Matomo checkout that loads the plugin>`
Output: `<feature-dir>/qa/run<n>.md` and `<feature-dir>/qa/screenshots/run<n>/`. They replace the
handoff; a run that does not start writes why to `<feature-dir>/handoff/QA-run<n>.md`.

## Requirement
<the Requirement section of spec.md, as text>

## Decided by the user
<that section of spec.md, as text, or none>

## Out of scope
<that section of spec.md, as text, or none>

## Grant
<the QA section of spec.md, as text>

## How
Read `<skills>/matomo-qa/SKILL.md` and follow run mode, with `<feature-dir>/qa/` as the output
directory, on the checkout's DDEV instance, as run <n>. The superuser account and its token or
password are in your dispatch prompt; a password, token or session value never goes into a file,
your ledger, a report, a screenshot or a commit, while the account names the report lists are
records, not secrets. Edit nothing in the checkout, commit nothing, and read nothing in the
feature directory but this brief, your ledger and the plan.
```
