---
name: matomo-orchestrate
description: Orchestrated development of a Matomo core or plugin feature — the session plans the feature with the user and manages sub-agents, and does no code work itself. A research sub-agent grounds the plan in the code, a risk sub-agent classifies the change's risk so that packages, tests and QA cover it and the user confirms high risk before any code is written, implementation sub-agents build each work package with matomo-develop, an independent sub-agent reviews with matomo-dev-review, further ones fix the findings and re-check the fixes until the reviews converge or the plan is revised, QA sub-agents plan QA for the feature with matomo-qa and, with the user's grant, run it against the checkout's DDEV instance, and every step is recorded as spec, briefs, ledgers and handoffs under `.ai-artefacts/` so the work can be resumed and audited, ending in a stored hand-back with what to review by hand, API and DB changes, the verified risk section, defects noticed, QA results and the PR text. Use when asked to orchestrate a ticket, spec or artefact file ("orchestrate .ai-artefacts/ticket.md"), to plan a feature and have sub-agents implement it, to continue or resume an orchestrated feature, or whenever the user wants planning and implementation split between an orchestrator and sub-agents in a Matomo checkout or plugin repository.
---

# Matomo Orchestrate

One session plans a feature with the user and runs it through sub-agents. The development cycle
is still `matomo-develop`, the review is still `matomo-dev-review` and QA is still `matomo-qa`;
this skill decides who runs which part, what each agent is told, and what is written down between
them.

Needs an agent that can start sub-agents without this conversation and choose their model. Where
that is missing, use `matomo-develop` in the session instead.

The session runs on the model the user selected: Fable when it is selected, otherwise the default.
That model is for the orchestrator alone. Every sub-agent runs on the lower model the table below
gives its role, never on the session's.

## The orchestrator's role

You are the orchestrator. Your context has to last the whole feature, and the review is worth
running only because its reviewer does not know what the author believes. Both hold only while
you stay out of the code:

- **Write only inside the feature's artefact directory.** Every other file is changed by a
  sub-agent.
- **Read artefacts, not source.** A question about the code is a grounding dispatch; you take its
  answer from `grounding.md` with the `path:line` it cites.
- **Run no checks, tests or builds, and review no diff.** You judge a step by its handoff and by
  `git status`, `git log` and `git diff --stat`. Creating the feature branch is yours; commits
  are the agents'.
- **When a sub-agent fails or stops short, dispatch again**, except a QA run (section 7 step 2).
  Never finish its work yourself.
- **Decisions that are the user's go to the user**, in one batch per stop: the scope questions,
  every "the user decides" finding, a package that came back blocked.

## Roles and models

| Role | Model | Does | Brief |
| --- | --- | --- | --- |
| Grounding | Sonnet | read-only research: profile, code path, precedents, enumeration rows, what the scope questions meet in the code | `references/briefs.md` § Grounding |
| Risk | Sonnet | read-only: the risk pass of `matomo-rules` on the planned feature | `references/briefs.md` § Risk |
| Final risk | Opus | read-only: the risk pass over the feature's range, checking the hand-back's Risk section that goes into the PR | `references/briefs.md` § Risk |
| Implement | Opus | one work package: `matomo-develop` sections 2, 3, the reconcile of 4, and 5 | `references/briefs.md` § Implement |
| Review | Opus | `matomo-dev-review`, all three passes, without the plan | `../matomo-develop/references/review-brief.md` |
| Re-check | Opus | the findings of the round before and the fix range, without the plan | the same file, § Re-check brief |
| Fix | Opus | `matomo-develop` section 7 on a report's findings | `references/briefs.md` § Fix |
| QA plan | Sonnet | read-only: `matomo-qa` plan mode on the feature, without the implementer's plan | `references/briefs.md` § QA plan |
| QA run | Opus | `matomo-qa` run mode on the checkout's DDEV instance, without the implementer's plan | `references/briefs.md` § QA run |

Every sub-agent starts fresh, never as a fork of this conversation, with the model of the table,
set explicitly on every dispatch (the `model` of the agent call, `sonnet` or `opus`). An agent
started without one takes a configured default or the session's model, and the ledger would
record a model it did not run on. Change a model here, not per dispatch.

The sub-agents a step starts itself — a review's or re-check's security, stored-state, behaviour,
slice, risk, high-risk and verification passes — run on that step's model, Opus: its brief tells
it to pass its own model on to each of them.

## Artefacts

Layout and formats are in `references/artefacts.md`. The feature directory is
`<root>/.ai-artefacts/<feature>/`, where `<root>` is the Matomo checkout or plugin repository the
session started in, and it is addressed by absolute path in every brief: `.ai-artefacts/` is not
shared between worktrees.

Before the first write, make sure git ignores it: `git -C <root> check-ignore -q .ai-artefacts/x`.
If it does not, add `.ai-artefacts/` to
`$(git -C <root> rev-parse --path-format=absolute --git-common-dir)/info/exclude`. Artefacts that
git sees would appear in the review's diff and be held by the plan gate.

After every dispatch, every result and every answer of the user, append an entry to the
orchestrator ledger with the real clock (`date '+%F %T'`) and update its status table. The ledger
is what a later session resumes from; what is only in this conversation is lost. A password, token
or session value the user gives is the exception: no artefact holds it, and the entry says only
that one was given.

## 1. Enter

- **A file was named** ("orchestrate `<path>`"): it is the requirement. `<feature>` is the file
  name without extension; the file stays where it is and `spec.md` links it.
- **A feature is to be planned**: take the requirement from the conversation; `<feature>` is a
  short slug of it.
- **`<feature>/ledger.md` exists**: resume. Read `spec.md` and the ledger, run `git status` and
  `git log --oneline -10`, and continue from the last entry's `Next`. A dispatch the ledger shows
  as started without a result is started again with the same brief: the agent's own ledger
  carries it on. A QA run is the exception (section 7 step 2).

State the requirement as something observable (`matomo-develop` section 1 step 1). When it cannot
be stated yet, ask the user what is missing before grounding.

## 2. Ground

Dispatch one grounding agent with the requirement. It writes `grounding.md`. For a requirement
that spans unrelated areas, dispatch one per area in parallel, each with its own output file.

Skip grounding only for a change that is trivial on its face (a string, a comment, a test). A
change that adds or removes a docblock tag that code or the plugin contract reads (`@api`,
`@internal`, `@ignore`, `@hideExceptForSuperUser`, `@unsanitized`) is not: it changes behaviour,
and is grounded. After the skip, classify the risk as section 3 step 1 says, with the paths the
requirement names as the planned paths and the requirement as the plan; a `high` area goes to the
user as section 3 step 2 describes before any code is written. Then one implement package
follows: its brief keeps the template's risk lines, with the areas in `## Risk` of `spec.md`, and
its agent reviews inline as `matomo-develop` section 4 allows; the brief says so in place of the
template's line on section 4.

## 3. Spec

1. **Classify the risk**, unless the change touches only comments, docblocks, log messages or
   tests and adds or removes no docblock tag that code or the plugin contract reads. Write `briefs/R<n>.md` from the risk template and dispatch; the agent writes
   `risk/R<n>.md`, the area lines of `matomo-rules/references/risk-pass.md` "Output". A trigger
   that cites code the grounding has no row for (an archiving or tracking path, a consumer, a
   stored value) is a gap in the grounding: dispatch a follow-up grounding on it before the
   questions, so that they can cite what it finds.
2. From `grounding.md`, go through the scope questions of `matomo-develop` section 1 step 3 and
   the ambiguities of step 2. Ask the user everything the requirement does not answer, in one
   batch, each question with what grounding found (`path:line`). Record each answer in the user's
   words. When the change has behaviour a user, API client or operator can observe, the batch also
   asks whether QA may run against the checkout's DDEV instance and create a site, temporary users,
   tokens and data there, and for which runs: the first only, or the re-runs after fixes too. The
   answer goes to the `## QA` section of `spec.md`; a password or token given with it does not.
   When nothing else is to be asked, this question waits for the QA step.
   The batch also carries the risk. For each `high` area: its triggers with `path:line`, its
   expected tests and evidence, and which of them you propose to postpone and why — CI items run
   on CI, `QA:` items go to the QA step, anything else with its reason. The user's answer is the
   `RISK-02` confirmation for the whole feature; record it in `## Risk` of `spec.md` in the
   user's words. Medium and low areas are listed for information, without a question.
3. When an answer adds something to search for (another entry point, another stored value),
   dispatch a follow-up grounding before writing the packages. When the answers or a follow-up
   grounding change the paths or the surface the feature will touch, classify the risk again
   (step 1); an area newly `high` goes to the user before the packages are cut.
4. Classify the change (trivial, standard, surface) by the table in `matomo-develop` section 2.
5. Cut work packages (below) and write `spec.md`, with every expected risk item assigned in
   `## Risk`. When the feature was planned in this
   conversation, show the user the spec's path with a summary of packages and decisions, and wait
   for the go. When a file was named and no question is open, go on without a stop.

### Cutting packages

A package is a part that leaves the checkout working and can be judged on its own: its tests
pass, its acceptance checks can be shown by a command or a named test without a later package,
and a review of it reads code that something already calls. Packages run one after the other in
the same checkout, each brief building on the handoffs before it.

- **One package** when the change is one mechanism, even a large one. Splitting it gives each
  implementer half of a design and each review code without its caller.
- **Several** when the feature has parts with their own acceptance: a schema and its migration,
  then the API on it, then the UI; or a refactor the feature needs, then the feature.
- **Too small** shows as: an acceptance check that only says "exists" or "compiles", a package
  that only another package's test can prove, a brief that mostly explains what the next one will
  do. Merge it into its neighbour.
- **Too large** shows as: grounding areas that do not touch each other in one package, or a
  package whose acceptance list covers several independent behaviours. Split along those.
- **Risk** shapes the cut too. A `high` area whose code can stand on its own (a `log_*`
  migration, a change to the tracker, a new archiving query) gets a package of its own, so its
  review rounds are not shared with low-risk work. Every risk item marked `now` is in the
  acceptance list of the package that writes the code it covers.

The cut is a plan, not a contract: section 5 revises it after every package.

### Commits

Work is committed locally as it is done, by the agent that did it: commits are the checkpoints
that give every review round its own range and let a later session resume. Never push. On the
repository's dev branch, create a feature branch before the first implement dispatch and name it
in `spec.md`.

- An implementer commits its package when section 5 of `matomo-develop` has passed, as one commit
  or a few that each stand on their own.
- A fix agent commits each fix as a fixup of the commit that introduced the fixed lines, or as a
  new commit when the fix adds behaviour or carries a decision that belongs in a message
  (`matomo-develop` section 7, last paragraph).
- Do not squash or rebase during the run: the recorded ranges would stop meaning anything. At
  hand-back, offer the cleanup (`git rebase --autosquash` over the feature's range).

Record `HEAD` in the ledger before every dispatch that may commit. That commit is the range base
of the review that follows.

## 4. Run a package

1. **Brief.** Write `briefs/<pkg>.md` from the implement template. It names the spec sections,
   the grounding rows and the acceptance checks; it does not repeat them. It carries forward what
   earlier packages taught (section 5).
2. **Implement.** Dispatch. The agent plans against the grounding tables, implements, reconciles,
   verifies, commits, and writes `handoff/<pkg>.md`.
3. **Accept the handoff**, from the handoff alone:
   - status is `done`, and every acceptance check has a command and its result;
   - every section 5 check is listed with its result and the commit it ran on, or as "could not
     run" with the reason;
   - every enumeration row has a disposition, and no `follow-up` goes beyond what the user agreed;
   - every risk item assigned to the package has its test or evidence with the result, or is
     postponed with a reason;
   - `git status --porcelain` is clean, and `git log <base>..HEAD` and `git diff --stat <base>`
     show the commits and files the handoff names.

   Anything missing goes back to the same agent, as a message naming the gap. A status of
   `needs decision` or `blocked` goes to the user with the handoff's own words, then back to the
   agent with the answer.
4. **Review.** Fill the review brief of `matomo-develop/references/review-brief.md` exactly as it
   says: `<requirement>` from the spec, `<decisions>` from "Decided by the user", `<range>` the
   package's base commit. Add nothing from the spec, the grounding or a handoff. Write the
   returned report unchanged to `handoff/<pkg>-review.md` and enter its findings in the ledger's
   findings table. Then compare the report's `Risk` area lines with `## Risk` of `spec.md` (below).
5. **Fix and re-check**, as the next section says, until the package is settled.

### Review rounds

Round 1 is the full review of step 4. What follows depends on what it found; you decide it from
the reports and the fix handoffs, and write the decision and its reason to the ledger.

**Fix.** When a report has findings, write `briefs/<pkg>-fix<n>.md` and dispatch. The agent
triages every finding, fixes and commits what is to be fixed, and returns the rest in its handoff
under "For the user to decide". Put that list to the user, then send the answers to the same
agent. Minor findings alone are fixed without a further round.

**Re-check.** A fresh reviewer with the re-check brief of `review-brief.md`: the fix range, the
previous report, and one outcome line per finding. Run it when any of these holds, otherwise the
package is settled after the fix:

- a blocking or major finding was fixed or rejected;
- a fix added a mechanism (a class, stored state, a request, a lock), changed a signature, or
  touched files the package had not touched;
- the fix range is large beside the package: roughly a third of its lines or more.

Write the report to `handoff/<pkg>-recheck<n>.md` and add its findings to the table, each with
the relation the report gives it: new, recurring, or reversing an earlier fix.

**Risk in a report.** The review and every re-check run the risk pass on what they read, without a
record. An area in a report's `Risk` block that is not in `## Risk` of `spec.md`, or is there at a
lower level, is entered in the findings table as `RISK-01`, with the area as its place, and goes to
the next fix brief with its expected items; add the area to `## Risk` with its items assigned to
that fix. An area newly at `high` goes to the user first (`RISK-02`), and no fix touches it until
the answer is in `## Risk`.

**After a re-check**, read the table across the rounds:

| The rounds show | Then |
| --- | --- |
| nothing blocking or major left | fix the minors, no further round; the package is settled |
| fewer findings, lower severity, none recurring | another fix and re-check |
| a finding recurs: the same rule at the same place, or the same defect at a sibling place | stop fixing; the fix is aimed at the line and not at the cause |
| a finding asks to undo what an earlier round asked for | stop fixing; two requirements conflict, and that is a decision |
| the count or the severity does not fall from one round to the next | stop fixing; the package's design does not carry the requirement |
| a second re-check still has a blocking or major finding | stop fixing, whatever the trend |

To stop fixing is to go back to planning, not to give up: dispatch a follow-up grounding on the
cause when it is unknown, then put to the user what the rounds showed (the findings table of the
package, in short) with the options you see — re-plan the package with a new brief, split it,
change a decision of the spec, or accept the remaining findings as stated. A blocking finding is
never accepted by you, and a security finding is never dropped for its reach or scope.

## 5. Between packages

After a package is settled and before the next brief, read its handoffs and reports for what the
plan did not know:

- **Carry forward.** A finding class that the next package can repeat (a missing access check on
  each new endpoint, a test entered at the wrong level) and every decision taken during the
  package go into the next brief under "Known from earlier packages", as facts with `path:line`.
- **Revise the cut.** Rows marked new in an enumeration, follow-ups, and problems in the agent's
  ledger can move work between the remaining packages, add one, or merge two. Rewrite the
  packages table in `spec.md` and say in the ledger what changed and why. A change to what the
  feature delivers goes to the user first.
- **Watch for drift.** Handoffs sent back repeatedly, a package that changes the files of an
  earlier one beyond its brief, the same finding class in two packages running, or packages that
  each need the next to be shown working mean the cut is wrong. Stop and re-plan the remaining
  packages; dispatch grounding when the reason is in the code.

## 6. Review the feature

A feature of several packages gets one more full review after the last one, over the feature's
base commit: package reviews do not see how the packages work together. It is run and settled
with the same rounds, under the id `F`; its fixes are one fix package. A feature of one package
has had this review already.

## 7. QA

QA tests the settled feature from outside, as `matomo-qa` does it. Run it when the change has
behaviour a user, API client or operator can observe; otherwise skip it and write the reason to
the ledger. Its outputs are in `<feature-dir>/qa/`.

1. **Plan.** Write `briefs/QA-plan.md` and dispatch. The agent writes `qa/plan.md`, the QA
   document with checks `Q1`, `Q2`, …, which is also the manual test plan. Then check that each
   `QA:` item of `## Risk` in `spec.md` is a check of `qa/plan.md`, or is listed there as deferred
   or out of scope with a reason. Send the missing ones to the same agent as a message; when it is
   no longer addressable, dispatch the QA plan again with them under "Also cover". Either way they
   go as text, each as its area and its item, and nothing else from the spec's risk.
2. **Run**, only when the `## QA` section of `spec.md` holds the user's grant for this run; when
   it does not cover this run, ask, and record the answer there. Ask the user for a superuser
   account of the checkout's DDEV instance with its token, its password, or both (`matomo-qa` says
   which checks each allows), also after a resume: no artefact holds them. For a plugin repository
   outside a Matomo checkout, ask also which checkout's instance loads it. Write
   `briefs/QA-run<n>.md`, `<n>` numbered as `references/artefacts.md` "Ids" says, and dispatch
   with the token or password in the prompt ("Dispatching"). The agent writes `qa/run<n>.md` and
   `qa/screenshots/run<n>/`; a run that does not start creates nothing and no `qa/run<n>.md`, and
   writes why to `handoff/QA-run<n>.md`. A QA run is never started again with its brief, whatever
   this skill says elsewhere about dispatching again or resuming: one that stopped or did not
   start stands with what it created and goes to the user with its reason (step 3), and a further
   run follows their answer with its own number and brief. A stopped run's findings are fixed as
   in step 4 first; the further run then covers the checks the stopped run did not reach, plus
   those step 5 names. Without the grant, or when no run started, `qa/plan.md` goes to the
   hand-back as the manual test plan.
   Starting DDEV and anything else in the environment is the user's.
3. **Accept the run** from `qa/run<n>.md`: a verdict (`Passed`, `Failed` or `Incomplete`) and
   every check with `pass`, `fail`, or `could not run` with its mark (`matomo-qa` `run.md` § 5),
   and its reason, or `Stopped: <reason>` and the checks that ended before the stop; and "Created
   in the instance". A gap goes back to the same agent while it is addressable, never to a new
   one: a report its agent left behind, also one still headed `Stopped: did not finish`, is the
   run's result as it stands. With neither `qa/run<n>.md` nor `handoff/QA-run<n>.md`, the run did
   not start and created nothing; its reason is "interrupted before it started". Enter each
   finding in the findings table under package `QA`, round `run <n>`, with the check id and
   surface as its place.
4. **Fix.** When the run has findings, write `briefs/QA-fix<k>.md` from the fix template with
   `qa/run<n>.md` as its report, and dispatch. From there the review rounds of section 4 apply:
   what the fix agent returns for the user to decide goes to the user, a re-check of the fix range
   (`handoff/QA-recheck<j>.md`, with the report the fix answered as its `<report>`) runs when one
   of their re-check conditions holds, and its findings get a fix of their own, with that re-check
   as its report, until the fix is settled. Each fix answers one report; `<k>` and `<j>` are
   numbered as `references/artefacts.md` "Ids" says.
5. **Run again** once the fix is settled, never on code a re-check is still to change, with the
   same `qa/plan.md` (a run accepts a head that descends from the plan's): a new QA run on the
   checks that failed, on those that could not run for a reason that no longer holds (a password
   now given), and on those whose `Evidence` cites a file in the "Files" of a fix handoff since
   the last run. A check that fails again is entered as `recurs #<n>` of its earlier finding. The
   "After a re-check" table decides whether to fix again, counting the re-checks within one fix's
   loop and comparing a re-run with the run before it over the checks both ran; a second re-run
   that still fails a blocking or major check stops fixing and goes to the user, as stopping does
   there.

## 8. Hand back

When the feature is settled, write the hand-back to `<feature-dir>/handback.md` from the handoffs
and reports, in the form of `matomo-develop` section 6: what changed and why it is minimal, checks
with results and the commit they ran on, each review round with its verdict and every finding with
its outcome, decisions with where each is recorded, enumeration and inventory rows, follow-ups.
Name what could not run, and every finding that was accepted and by whom. It also has these parts,
each read from the artefacts its rows in `references/artefacts.md` name:

- **Risk**: the section in the form of `matomo-rules/references/risk-pass.md` "The Risk section",
  from `## Risk` of `spec.md` with each item's outcome from the handoffs and QA: done with its
  result, or postponed with its reason. Then verify it: dispatch a final risk pass `R<n>` (role Final risk) over the
  feature's range with `handback.md` as its record. Correct the section to the pass's area lines
  and its `differs` and `RISK-04` lines; an area at `high` that the user has not confirmed goes to
  the user. A `RISK-03` candidate that a local test or measurement can still cover goes to a fix
  package (`F`, or a new one after a one-package feature) and the pass runs again after it; one
  that cannot stays postponed with its reason. Skipped, with `Overall: none listed`, when the
  feature changed only comments, docblocks, log messages or tests.

- **Review manually**: each place a handoff names as unsure or risky, each rejected or
  user-accepted finding, each mechanism a fix added, each QA check that could not run — with
  `path:line` or the check id, and one line why.
- **API and DB changes** the feature adds, changes or removes.
- **Noticed, not fixed**: each defect that predates the change, as a short report.
- **QA**: each check's result from its latest run and the verdict over those results, the failed
  and could-not-run checks as manual steps, what every run created in the instance, and the
  screenshot paths; or `qa/plan.md` as the manual test plan, or why QA was skipped.
- **PR**: a title, the description in the form `matomo-develop` section 6 offers, with the
  verified Risk section, and which screenshots to attach.

Give the user a short summary with the path of `handback.md`. List the commits, and offer the
autosquash cleanup when there are fixups. Close the ledger with an entry whose `Next` is `none`.

## Dispatching

- The prompt of a dispatch is three lines: the role, the absolute path of the brief, and "read
  `<this-skill-dir>/references/agent-rules.md` first". A review or re-check is the exception: its
  prompt is the filled brief and nothing else. A QA run is the other: a fourth line carries the
  superuser account with the token or password the user gave. The prompt is the only place a
  token or password goes.
- Wait for a dispatched agent. Do not start the next step on a guess of its result, and do not
  read the code meanwhile.
- An agent's final report is a pointer. Read the handoff file it names; accept nothing the file
  does not carry.
- A risk agent receives the grounding and the spec while planning, and only the range and the
  hand-back as its record at the end: it classifies before it reads the record.
- A reviewer never receives the spec, the grounding, a plan or a handoff, in any round. What a
  re-check learns about the fixes is the outcome line per finding and nothing more.
- Nor does a QA agent: its brief carries the requirement, "Decided by the user", "Out of scope"
  and the range as text, and a run's brief also the path of `qa/plan.md`, the output directory
  and the grant.
- Continue an agent that is still addressable with a message; otherwise start a new one with the
  same brief, and it resumes from its ledger. A QA run is the exception (section 7 step 2).
- An agent that reports an edit denied by the plan gate has not written its plan record where the
  hook looks: the deny message names the path. That is the agent's to solve, not a reason to
  switch the gate off.
