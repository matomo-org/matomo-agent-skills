---
name: matomo-develop
description: Local development cycle for Matomo core and plugins — scope the task to the smallest change that works, implement it idiomatically and securely against the matching Matomo rules and the owning plugin's profile (PHP/Matomo version envelope, Vue style variant, exclusions), plan it against an enumeration of the callers, states and readers it affects, have it reviewed independently and substantial fixes re-checked, then run the relevant PHPCS/PHPStan checks, Vue builds and tests via ddev. Use this skill whenever writing, fixing, or changing code in a Matomo checkout or a Matomo plugin repository, including bug fixes, features, refactors the user asked for, migrations, translations, Vue/Twig/CSS changes, and tests, and whenever fixing the findings of a review, PR review comments or a failing check on such a change.
---

# Matomo Develop

The local development cycle. Goal: **the least change that makes the thing work**, shipped at
Matomo's quality bar, with the checks and tests that prove it.

Rules live in the sibling `matomo-rules` skill (`<this-skill-dir>/../matomo-rules/`). Apply tiers
`release`, `quality` and `process`. Commands are in `matomo-rules/references/tooling.md`.

Sections 1–6 are the cycle for a new task. When the task is a set of findings on a change that
exists — a review report, PR review comments, a failing check — start at section 7.

## 1. Understand and scope

1. State the requirement as something observable: what is true after the change that is not now.
   For a bug, reproduce it or find the code path that produces it before editing.
2. Resolve ambiguity by kind (`DEV-04`):
   - User-visible behaviour, public API/event/config contracts, stored data, permissions → ask the
     user before writing code.
   - Internal choices → decide from the nearest precedent: the same file, then the same plugin,
     then core. The nearest one wins even where a farther one is newer or tidier; a file is not
     moved to another idiom by a change that does not need it (`DEV-02`, `DEV-03`).
3. Go through the scope questions. Each one the change touches and the requirement does not
   answer is an ambiguity of the first kind: ask it, all of them in one batch, before planning.
   One that does not apply is skipped without mention.
   - **Boundary:** what belongs to this change, and what is a follow-up — above all for the
     neighbouring defects and the callers the change will meet (section 2)?
   - **Existing data:** what happens to rows, options, sessions and client-side state written
     before the change — migrated, still read as they are, or left behind?
   - **Failure:** when the operation is interrupted or fails (reload, navigation, timeout, a second
     request, a killed process), what does the user see, and what may be lost?
   - **Exposure:** who must not see or do this — another user of the same browser, a user with
     less access, another site — and is anything left behind after logout?
   - **Compatibility:** which older callers must keep working: plugins, API clients, stored URLs,
     the previous version of the code after a rollback?
4. Find the owning component(s) and their profile:
   `python3 <this-skill-dir>/../matomo-rules/scripts/resolve_profile.py --root <root> <paths you expect to touch>`
   Note `php_min`, `matomo_min`, variants and disabled rules. A plugin in its own repository is
   resolved from its own root. Exit `3` means the skills do not apply to the repository: stop
   (`matomo-rules/references/profiles.md`).
5. Read the rule files the resolver lists, plus content-signal sets (`matomo-rules/SKILL.md`).
   Read the code around the change and one or two neighbours that already do something similar.

## 2. Plan the minimal change

Write a short plan before the first edit: files to touch and why, per file. Check it against:

- `DEV-01` — every file and hunk serves the requirement. Drop anything "while we're here".
- `DEV-02` — no refactors, renames or reformatting the task does not need; note them instead.
- The non-negotiables that are expensive to retrofit: access checks and CSRF (`SEC-01..03`),
  bounded input (`SEC-10`), privacy coverage for new stored data (`SEC-11`), update file + version
  marker + install schema parity (`MIG-01`, `MIG-02`), destructive schema changes staged so both
  deploy orders work (`MIG-10`), compatibility of public surface (`DEP-*`),
  PHP and core API availability for the component (`PHP-01`, `PHP-02`).

How much the plan carries depends on the change:

| Change | Plan |
| --- | --- |
| **Trivial** — touches only comments or docblocks, or applies a review comment as worded, and changes no behaviour, signature or stored data | one line |
| **Standard** — changes what an existing function, template, component or stored value does | files, the enumeration below, decisions |
| **Surface** — also adds public surface, inputs, sinks, stored state, or a feature with a lifecycle | the same, plus the inventories |

Adding or removing a docblock tag that code or the plugin contract reads (`@api`, `@internal`,
`@ignore`, `@hideExceptForSuperUser`, `@unsanitized`) changes behaviour and is never trivial; moving
one within its docblock changes nothing. A trivial change's plan names the
change and its source (`Apply review comment <link>: fix @return of Foo::bar`), plus the risk lines
below, and step 1 reduces to reading the rule set for the lines touched (`docs.md` for a docblock).

### Enumerate before the first edit

Search, do not recall. Each table is filled from `git grep` over the whole checkout, submodule
plugins included, and every row gets a disposition: **changed here** (and how), **unaffected**
(and the line that shows it), or **follow-up** (only where the user agreed to the boundary). A row
without a disposition is an open question or missing work, and the plan is not complete.

- **Consumers** — for every function, method, template, component, event or value whose behaviour
  changes: every caller and reader, traced to where the value is used and not only to the call
  (the UI path that reaches it, exports, scheduled reports, cron and CLI, other plugins). When the
  change fixes a pattern ("the period is built without the site's timezone"), search for the
  pattern itself too: the sibling places that carry the same defect are rows.
- **States** — for a feature with a lifecycle (a request in flight, a job or turn with a status, UI
  state that outlives a component): one row per state, one column per event that can happen in it —
  success, failure, timeout or abort, reload, navigation, a second tab or concurrent request,
  logout or session end. Each cell says what happens and which side knows it: when the client
  cannot tell a state apart from another (still running or lost?), the server has to report it,
  and that is decided here, not in a fix.
- **Readers** — for every value the change stores or sends to another system (a table, an option,
  the session, browser storage, a tool result or prompt a model reads): each writer, each reader,
  what a reader does when the value is missing or was written before the change, and what removes
  it.

For a surface change the plan also carries the inventories of
`matomo-rules/references/release-review.md` step 6: list each row the change will create or touch —
the consumer rows above are its behaviour rows, answered as behaviour question 2 asks — and
answer every question for it with the mechanism
you will use ("`Piwik::checkUserHasWriteAccess($idSite)`", "rejected with an exception naming the
parameter", "reached by `PrivacyManager.deleteDataSubjects`"). A question you cannot answer from
precedent is an ambiguity under `DEV-04`: settle it before the first edit.

### Decisions

List every choice the plan makes that a reviewer could make differently, one line each:

- An **internal choice** names its precedent: `path:line` of the nearest code that already does it
  this way (section 1). Without a precedent anywhere, say so; it is then a choice to keep small.
- A **decision the user made** (a scope question, a disposition of `follow-up`, an accepted
  limitation) names where it will be written down so that a later review finds it without this
  session:
  - behaviour that is intended → a **test that pins it**, or a one-line comment at the site where
    a test is impractical;
  - what the change deliberately does not do, or leaves behind → a sentence in the **commit
    message body**, written as a fact about the change ("Conversations stored before this change
    keep no date marker."), never about how it was decided.

  A decision with no such place is not finished.

### Risk

Every plan also classifies the change's risk (`RISK-01`), a trivial one too unless it touches only
comments, docblocks, log messages or tests (and adds or removes no tag that code or the plugin
contract reads): run the risk pass
(`matomo-rules/references/risk-pass.md`) with the planned paths, the plan and `record: none`, and take
its area lines into the plan, each expected item marked "now" or "postpone: <reason>". When any area
is `high`, show the user the areas, the planned tests and evidence, and what you propose to postpone,
and wait for confirmation (`RISK-02`): that is an open question, so the plan record waits for it too.

### Plan record

When the plan is complete and no user question is open, end it with the line
`<!-- matomo-develop: planned -->` and write it to the plan record, overwriting any earlier one:

```sh
. <this-skill-dir>/hooks/lib.sh; rec="$(plan_record "$(matomo_root "$PWD")" "${CLAUDE_CODE_SESSION_ID:-}")"; mkdir -p "$(dirname "$rec")"; echo "$rec"
```

Write nothing while a question is open, and delete a stale record when re-planning raises one. A new
task on the same branch gets a new plan and record. In Claude Code the plugin's hooks enforce this:
edits to files the repository would commit are denied until the record exists, and a plan without
the marker cannot be presented (`hooks/README.md`). The record is per session where the agent
exposes one (`CLAUDE_CODE_SESSION_ID`), so parallel sessions on one branch keep separate plans. It
lives outside the checkout, so it never reaches a diff. When an edit is denied although the record
is written, the hook saw another session id than the shell, as it can in a sub-agent: the deny
message names the path it looks at, and the record goes there.

In plan mode, the plan you present with `ExitPlanMode` is the `RISK-02` question: put the high-risk
areas, the planned tests and evidence and what you propose to postpone at its top, and end it with the
marker — approving the plan answers the question. Write the record only after the approval.

## 3. Implement

- Match the surrounding code (`DEV-03`); use the plugin's variant where the profile selects one.
- Reuse existing helpers and components (`ARCH-04`, `VUE-07`) before writing new ones.
- Add or update the tests that prove the change (`TEST-02`, `TEST-03`), taken from the plan's
  tables rather than from the code just written:
  - Enter where the user or caller enters. A consumer row reached through a report, a controller
    action or a component is tested through that, not by calling the changed function directly;
    the lightest level that still goes through the real path.
  - Cover the inputs that differ, not one example: each side of every boundary the change is
    about (both sides of UTC, single and multiple sites, each period type, empty and present).
    For a states table, each cell that is not "nothing happens".
  - Work out the expected value from the requirement, never from what the code returns. A new
    test must fail without the change; check that it does.
  - Each decision that names a pinning test gets that test, named for the behaviour it pins.
- Write the extra tests the plan's risk lines marked "now" (`RISK-03`).
- Add public-facing docs the change requires (`DOC-01..05`, `DOC-11`): developer changelog,
  API/event docblocks, plugin changelog/version, user docs, What's new entry.
- Do not touch unrelated working-tree changes. Do not commit or push unless asked.

## 4. Review the change

The bar is the review that follows: `matomo-dev-review` on this change should find nothing, and
`matomo-ci-review` nothing to fail on. So the change gets that review here, not a lighter one.

### Reconcile with the plan

1. `git status --porcelain` and `git diff HEAD` — read your own hunks, not just file names.
   Include untracked files you created.
2. Re-run the resolver with `--worktree` so newly touched files pick up their rule sets.
3. Enumerate what the change actually touches:
   `python3 <this-skill-dir>/../matomo-rules/scripts/inventory.py --root <root> --base <range-base>`
   (no `--head`: it reads the working tree; `git add -N` new files first so the diff shows them).
   `<range>` is `HEAD` (working tree against the last commit) or `<base>` when the change spans
   commits.
4. Every hunk maps to a line of the plan, and every row the script lists is in the plan's tables.
   A hunk beyond the plan is removed. A row the plan did not list is enumerated now, with its
   consumers and a disposition, as section 2 asks; it is never carried forward as it is.

### Review

- **Standard and surface changes, where the agent can delegate:** one independent pass. Start one
  sub-agent with the brief in `references/review-brief.md`, filled in and otherwise unchanged. It
  runs `matomo-dev-review` on the working tree without the plan or anything else from this
  session, and returns its report. Wait for it; do not review the same diff inline meanwhile.
- **Trivial changes, or no delegation:** inline. Run `matomo-rules/references/release-review.md`
  steps 4–9 on the working tree, with all tiers: the mechanical checks, the inventories with every
  question answered per row from the code (not from the plan), the five questions, verification
  and scoring; section 0 does not exclude the untracked files the change itself adds. An answer
  that differs from the plan is a finding. Then the `matomo-dev-review` pass 2 (engineering
  quality) and pass 3 (guardrails) questions on the same diff, except the rules that judge the
  record of what was done (`DEV-05`..`DEV-08`, `RISK-03`, `RISK-04`); section 6 checks those. When
  these otherwise find nothing, run the risk pass on the diff with the step 3 inventory and
  `record: none`. Repeat until a full pass finds nothing.

### Risk after the review

The independent review runs the risk pass itself and reports its area lines in its `Risk` block;
inline, the risk pass above gives them. An area that is new or higher than in the plan is a finding:
its expected tests and evidence are added, and its "now" tests written and reviewed as section 7
reviews a fix. An area newly at `high` goes back to the user (`RISK-02`): delete the plan record,
ask, and write it again once they confirm. When fixes later change files other than tests, run the
risk pass once more on the whole diff before handing back and treat its lines the same way.

### Act on the findings

Every finding, from either kind of review, goes through section 7: triage, then a fix that is
enumerated and reviewed as its own change. Ask the user before a fix that is risky, broad, outside
the task, or conflicts with what they asked for.

The full independent pass runs once per task. A second full pass over the fixed change would
find a different set, not a smaller one; what keeps the fixes sound is the review each one gets
in section 7.

Substantial fixes get a **re-check** on top of that: a fresh sub-agent with the re-check brief of
`references/review-brief.md`, which reads only the fix range and the findings it answers. Run one
when a blocking or major finding was fixed or rejected, when a fix added a mechanism, changed a
signature or reached files the change had not touched, or when the fixes are large beside the
change. Small fixes to minor findings need none.

A re-check's findings go through section 7 like any others, and may be re-checked in turn while
the rounds converge: fewer findings, lower severity, none of them seen before. Stop fixing and go
to the user when a finding recurs, when one asks to undo an earlier fix, when count or severity
does not fall, or when a second re-check still has a blocking or major finding. Each of these
says the design does not carry the requirement, and another fix at the cited line will not change
that: lay out what the rounds showed and offer a re-plan, a smaller scope, or accepting the
finding.

What is not fixed is stated in the hand-back (`DEV-07`) with the reason, never left for the next
review to find.

## 5. Verify

Run from the Matomo checkout root, one command at a time (`matomo-rules/references/tooling.md`). The
change is done when all of these have run on the state being handed back; a check that ran before a
later edit or a rebase ran on something else and is run again.

1. PHP touched → `phpcbf`, `phpcs`, PHPStan, using the plugin's `phpcs.xml` / `phpstan.neon` when
   present. Run them on every PHP file the branch changes (`git diff --name-only <base>`), tests
   included, not only on the files of this step. A warning on a line the branch added is a finding
   like an error: "already there" is true only when the base has the line. Fix findings in touched
   code; no new baseline entries (`PHP-04`).
2. Vue touched → `vue:build <Plugin>` for each touched plugin (lints too); keep the rebuilt dist
   with the source change (`VUE-02`). Polyfills touched → `vue:build-polyfill`.
3. Less/CSS touched → stylelint on the touched files.
4. Tests, as separate commands run serially (PHP suites, UI and Vue specs):
   - the new and changed tests;
   - the existing tests of every class, template or component the change touched — find them by
     name (`git grep -l '<ClassName>' -- '*tests*' '*.spec.ts'`), since a changed signature or
     default breaks suites the change never opened;
   - the narrowest suite that covers the changed behaviour;
   - after a rebase, or when the base moved since the last run, the unit and integration suites of
     each touched plugin, before anything else is concluded about the branch.
5. Update files → `core:update` preview on the dev instance when practical.
6. Texts that describe the change agree with the code as it now is: developer and plugin
   changelog, docblocks, comments at the changed sites, translation keys registered for
   client-side use (`I18N-02`).
7. Risk → the local tests and evidence the plan marked "now" (`RISK-03`): the extra tests run like any
   other; EXPLAIN output and measurements are recorded with dataset and environment.
   CI items are postponed with "runs on CI", release QA items are noted. Something that turns out
   impractical is postponed with its reason, not dropped.

If the environment is unavailable (no DDEV, services down), say which checks could not run and why;
do not claim they passed.

## 6. Hand back

Before handing back, check `DEV-05`..`DEV-08` against what you are about to report, the way
`matomo-dev-review` pass 3 would without a PR (the evidence is your step 5 runs, never CI status),
and `RISK-03` and `RISK-04` against the last risk pass's lines, without a further risk pass: fix the
gap, or state it.

Report briefly:

- What changed, per file group, and why it is the minimal change.
- Checks: each command of section 5 with its result, and the commit or working-tree state it ran
  on; anything skipped and why (`DEV-07`).
- Review: how it ran (`independent` or `inline: <reason>`), its verdict, each re-check with its
  verdict or why none was needed, and each finding with its outcome — fixed, rejected with the
  evidence, decided by the user, or open with the reason.
- Decisions: each one from the plan and from triage, with where it is recorded — the precedent it
  follows, the test that pins it, or the commit message sentence. Give the sentences ready to
  use: this skill does not commit unless asked, so they have to reach the commit from here.
- Enumeration: the consumer, state and reader rows with their dispositions, one line per row;
  follow-ups listed as such.
- Inventory: each row with its answers and file:line evidence, one line per row, e.g.
  `I01 idSite (plugins/Foo/API.php:42) — authority met plugins/Foo/API.php:45 · out-of-set met core/Site.php:120 · bound n/a (int) · sinks: S02`.
  Every answer in it must be true (`DEV-08`): reviews re-derive it.
- Risk: the "Risk" section for the PR description in the form of
  `matomo-rules/references/risk-pass.md`, always, with `Overall: none listed` when no area is listed:
  the last risk pass's area lines, with each item done (with its result) or postponed (with its
  reason). It must be true (`RISK-04`). Gather evidence with the "Risk evidence" commands in
  `matomo-rules/references/tooling.md`.
- Profile specifics that shaped the change (e.g. "plugin supports PHP 7.2.5, so no enums";
  disabled rules that would otherwise have applied).
- Unsure about or risky: each place (`path:line`) you are not sure of, the doubt, and what would
  settle it; and each place that is risky though not in doubt (a `log_*` migration, a permission
  gate, an archiving change), and why.
- Noticed, not fixed: each defect you met that predates the change — the place, what is wrong, how
  it shows, and why the change did not need it fixed.
- Follow-ups you noticed but deliberately did not do.

Offer the PR description from this: purpose, behaviour change, changelog and test notes, then
"Decisions", "Inventory", "Risk" and "Checks" as sections. A review of the PR reads them there;
without them it has nothing to judge the decisions, the risk and the checks by. A security fix or
hardening is named as such, by the kind of weakness it closes; nothing in the change, commit message
or description carries a report's payload, its identifiers or a description of the attack (`SEC-12`).
With a report in the session, compare them with it before handing back.

For a review of the result before pushing, use `matomo-dev-review`.

## 7. Fixing review findings

Applies to the findings of section 4, and whenever the task is itself a set of findings: a
`matomo-dev-review` or `matomo-ci-review` report, PR review comments, a failing check. A fix is a
change of its own. It adds lines no review has read, and a fix written to answer the cited line
alone is where the next review's findings come from.

1. **Triage every finding before the first edit**, from the code, one line each:
   - **Does it hold?** Trace or reproduce what the finding claims at head. Then read the same code
     at the base (`git show <base>:<path>`): a failure the base has too is not caused by this
     change.
   - **Who reaches it?** Name the user action or caller that gets there in a supported
     configuration, or show that none does.
   - **Whose is it?** Caused by this change or by an earlier fix to it, or already there in code
     the change does not touch.
   - **Was it decided?** A sentence in a commit body of the branch (`git log <base>..HEAD`), a
     pinning test, or a decision in the plan may already cover it.

   The outcome is one of: **fix**; **reject**, because it does not hold, with the evidence; or
   **the user decides** — it predates the change, was decided before, changes user-visible
   behaviour, or two findings ask for opposite things. Reach and scope never reject a security
   finding; only evidence that it does not hold does. Put everything the user has to decide in one
   list and wait for the answer before fixing anything it touches. When the user handed over the
   findings with instructions ("#1 fix, #2 ignore"), those are the outcome; still check that a
   finding holds before fixing it, and say so when it does not.
2. **Plan each fix as section 2 plans a change.** The smallest fix, and the enumeration for what
   the *fix* alters: the consumers of every function whose behaviour or signature it changes, new
   states, new readers. The finding names one line; the sibling places with the same defect belong
   to the same fix. For code that runs per request, per site or in cron, say what the fix costs
   there. Where a fix conflicts with the nearest precedent, the precedent wins (section 1); say so.
   Stop and ask when a fix needs a new mechanism — a class, stored state, a request, a lock, a
   heuristic — or undoes an earlier decision: offer the smaller fix, a follow-up, or accepting the
   finding. Write the fix plan to the plan record.
3. **Implement and test as section 3**, with a test that fails without the fix.
4. **Review the fix's own diff**, inline: reconcile it as section 4 does, answer the inventory
   questions for the rows it adds or alters, and read what else described the old behaviour and is
   now wrong — changelog, docblocks, comments, test names. Run the existing suites of every class
   the fix touched (section 5).
5. **Record the outcome.** Rejected, accepted and deferred findings go under "Decisions" in the
   hand-back with their reason. A decision the user made gets its place as section 2 says.

When asked to commit a fix as a fixup, target the commit that introduced the fixed lines
(`git commit --fixup=<sha>`). When the fix comes with a decision that belongs in that commit's
message, use an amend fixup, which carries a new message through `git rebase --autosquash`. It
takes no `-m`, so append the sentence through the editor hook, from a file outside the checkout:

```sh
printf '\n%s\n' '<sentence>' > "$msg"
GIT_EDITOR='sh -c '\''cat "$0" >> "$1"'\'' '"$msg" git commit --fixup=amend:<sha>
```
