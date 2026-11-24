---
name: matomo-orchestrate
description: Orchestrated development of a Matomo core or plugin feature — the session plans the feature with the user and manages sub-agents, and does no code work itself. A research sub-agent grounds the plan in the code, implementation sub-agents build each work package with matomo-develop, an independent sub-agent reviews with matomo-dev-review, a further one fixes the findings, and every step is recorded as spec, briefs, ledgers and handoffs under `.ai-artefacts/` so the work can be resumed and audited. Use when asked to orchestrate a ticket, spec or artefact file ("orchestrate .ai-artefacts/ticket.md"), to plan a feature and have sub-agents implement it, to continue or resume an orchestrated feature, or whenever the user wants planning and implementation split between an orchestrator and sub-agents in a Matomo checkout or plugin repository.
---

# Matomo Orchestrate

One session plans a feature with the user and runs it through sub-agents. The development cycle
is still `matomo-develop` and the review is still `matomo-dev-review`; this skill decides who runs
which part, what each agent is told, and what is written down between them.

Needs an agent that can start sub-agents without this conversation and choose their model. Where
that is missing, use `matomo-develop` in the session instead.

## The orchestrator's role

You are the orchestrator. Your context has to last the whole feature, and the review is worth
running only because its reviewer does not know what the author believes. Both hold only while
you stay out of the code:

- **Write only inside the feature's artefact directory.** Every other file is changed by a
  sub-agent.
- **Read artefacts, not source.** A question about the code is a grounding dispatch; you take its
  answer from `grounding.md` with the `path:line` it cites.
- **Run no checks, tests or builds, and review no diff.** You judge a step by its handoff and by
  `git status`, `git log` and `git diff --stat`.
- **When a sub-agent fails or stops short, dispatch again.** Never finish its work yourself.
- **Decisions that are the user's go to the user**, in one batch per stop: the scope questions,
  every "the user decides" finding, a package that came back blocked.

## Roles and models

| Role | Model | Does | Brief |
| --- | --- | --- | --- |
| Grounding | Sonnet | read-only research: profile, code path, precedents, enumeration rows, what the scope questions meet in the code | `references/briefs.md` § Grounding |
| Implement | Opus | one work package: `matomo-develop` sections 2, 3, the reconcile of 4, and 5 | `references/briefs.md` § Implement |
| Review | Opus | `matomo-dev-review`, all three passes, without the plan | `../matomo-develop/references/review-brief.md` |
| Fix | Opus | `matomo-develop` section 7 on the review's findings | `references/briefs.md` § Fix |

Every sub-agent starts fresh, never as a fork of this conversation, with the model of the table.
Change a model here, not per dispatch.

## Artefacts

Layout and formats are in `references/artefacts.md`. The feature directory is
`<root>/.ai-artefacts/<feature>/`, where `<root>` is the Matomo checkout or plugin repository the
session started in, and it is addressed by absolute path in every brief: `.ai-artefacts/` is not
shared between worktrees.

Before the first write, make sure git ignores it: `git -C <root> check-ignore -q .ai-artefacts/x`.
If it does not, add `.ai-artefacts/` to `$(git -C <root> rev-parse --git-common-dir)/info/exclude`.
Artefacts that git sees would appear in the review's diff and be held by the plan gate.

After every dispatch, every result and every answer of the user, append an entry to the
orchestrator ledger with the real clock (`date '+%F %T'`) and update its status table. The ledger
is what a later session resumes from; what is only in this conversation is lost.

## 1. Enter

- **A file was named** ("orchestrate `<path>`"): it is the requirement. `<feature>` is the file
  name without extension; the file stays where it is and `spec.md` links it.
- **A feature is to be planned**: take the requirement from the conversation; `<feature>` is a
  short slug of it.
- **`<feature>/ledger.md` exists**: resume. Read `spec.md` and the ledger, run `git status` and
  `git log --oneline -10`, and continue from the last entry's `Next`. A dispatch the ledger shows
  as started without a result is started again with the same brief: the agent's own ledger
  carries it on.

State the requirement as something observable (`matomo-develop` section 1 step 1). When it cannot
be stated yet, ask the user what is missing before grounding.

## 2. Ground

Dispatch one grounding agent with the requirement. It writes `grounding.md`. For a requirement
that spans unrelated areas, dispatch one per area in parallel, each with its own output file.

Skip grounding only for a change that is trivial on its face (a string, a comment, a test): then
one implement package follows, with the review inline as `matomo-develop` section 4 allows.

## 3. Spec

1. From `grounding.md`, go through the scope questions of `matomo-develop` section 1 step 3 and
   the ambiguities of step 2. Ask the user everything the requirement does not answer, in one
   batch, each question with what grounding found (`path:line`). Record each answer in the user's
   words.
2. When an answer adds something to search for (another entry point, another stored value),
   dispatch a follow-up grounding before writing the packages.
3. Classify the change (trivial, standard, surface) by the table in `matomo-develop` section 2.
4. Cut work packages. One package is the default. Split only where a part can be built, checked
   and reviewed on its own and a later part builds on it; packages run one after the other in the
   same checkout. Each package gets acceptance checks that a command or a named test can show.
5. Write `spec.md`. When the feature was planned in this conversation, show the user the spec's
   path with a summary of packages and decisions, and wait for the go. When a file was named and
   no question is open, go on without a stop.

Commits: accepted packages are committed locally only when the user asked for it; `spec.md`
records which. Without commits, a feature of several packages is reviewed once, after the last
package, over the whole working tree. With commits, each package is reviewed before it is
committed. Never push.

## 4. Run the packages

For each package, in order:

1. **Brief.** Write `briefs/<pkg>.md` from the implement template. It names the spec sections,
   the grounding rows and the acceptance checks; it does not repeat them.
2. **Implement.** Dispatch. The agent plans against the grounding tables, implements, reconciles,
   verifies, and writes `handoff/<pkg>.md`.
3. **Accept the handoff**, from the handoff alone:
   - status is `done`, and every acceptance check has a command and its result;
   - every section 5 check is listed with its result and the state it ran on, or as "could not
     run" with the reason;
   - every enumeration row has a disposition, and no `follow-up` goes beyond what the user agreed;
   - the files in `git status --porcelain` are the files the handoff names.

   Anything missing goes back to the same agent, as a message naming the gap. A status of
   `needs decision` or `blocked` goes to the user with the handoff's own words, then back to the
   agent with the answer.
4. **Review**, where the commit rule above places it. Fill
   `matomo-develop/references/review-brief.md` exactly as it says: `<requirement>` from the spec,
   `<decisions>` from "Decided by the user", `<range>` `HEAD`. Add nothing from the spec, the
   grounding or a handoff. Write the returned report unchanged to `handoff/<pkg>-review.md`.
5. **Fix.** When the report has findings, write `briefs/<pkg>-fix.md` and dispatch. The agent
   triages every finding, fixes what is to be fixed, and returns the rest in
   `handoff/<pkg>-fix.md` under "For the user to decide". Put that list to the user, then send the
   answers to the same agent. The independent review runs once: a fix is reviewed by the fix agent
   as section 7 step 4 says, not by a second pass.
6. **Commit**, only when the spec says so: `git add` the files the last handoff names and commit
   with its "Commit message", which is written as facts about the change and names no package,
   artefact or agent.

## 5. Hand back

When the last package is accepted and its findings are settled, report to the user from the
handoffs, in the form of `matomo-develop` section 6: what changed and why it is minimal, checks
with results and the state they ran on, the review's verdict and each finding with its outcome,
decisions with where each is recorded, enumeration and inventory rows, follow-ups. Name what could
not run. Offer the PR description from it. Close the ledger with an entry whose `Next` is `none`.

## Dispatching

- The prompt of a dispatch is three lines: the role, the absolute path of the brief, and "read
  `<this-skill-dir>/references/agent-rules.md` first". The review is the exception: its prompt is
  the filled review brief and nothing else.
- Wait for a dispatched agent. Do not start the next step on a guess of its result, and do not
  read the code meanwhile.
- An agent's final report is a pointer. Read the handoff file it names; accept nothing the file
  does not carry.
- Continue an agent that is still addressable with a message; otherwise start a new one with the
  same brief, and it resumes from its ledger.
- An agent that reports an edit denied by the plan gate has not written its plan record where the
  hook looks: the deny message names the path. That is the agent's to solve, not a reason to
  switch the gate off.
