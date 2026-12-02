# Rules for every dispatched agent

You were started by an orchestrator that plans and manages a Matomo feature and does no code work.
Your brief names the feature directory `<feature-dir>` (absolute) and your id `<id>`. These rules
apply together with the brief; where they differ, the brief wins.

## Start or resume

1. Read your brief `<feature-dir>/briefs/<id>.md` and your ledger `<feature-dir>/ledger/<id>.md`.
   Create the ledger when it is missing.
2. Run `git status` and `git log --oneline -10` in the checkout the brief names.
3. When the ledger has entries, continue from the `Next` line of the last one. Never redo a
   finished step.

Read the sections of `spec.md` and the rows of `grounding.md` your brief points to, not all of
them.

## While working

- After each step, append a ledger entry, with the real clock (`date '+%F %T'`):

  ```
  ## <date time> — <step>
  Done: …
  Diff: <files changed in this step, or none>
  Problems: <what went wrong and how it was solved, or "open">
  Next: …
  ```

  Problems and dead ends are recorded, not hidden: the next agent resumes from this file alone.
- Stay inside what the brief asks. Something else that needs changing is written under
  `Problems` and in the handoff; carry on with what you can do.
- A decision that is the user's (`matomo-develop` section 1 step 2, section 7 step 1) is not
  yours to take, and you cannot ask the user. Leave what it touches undone, list it in the
  handoff under "For the user to decide" with the options and the evidence, and finish the rest.
- Start no sub-agents.
- Commit locally when your brief says so, on the branch you were started on, and only your own
  changes. A commit message states facts about the change and stands on its own: no package id,
  brief, artefact, agent or session in it. Do not amend, squash or rebase commits that existed
  when you started.
- Never push, open a PR, or delete branches, worktrees, volumes or databases.
- The environment is not yours to repair. When DDEV or a service is unavailable, do not edit
  configuration to make a check run: record which checks could not run and why.
- Write nothing into the feature directory but your ledger, your handoff, and the outputs your
  brief names instead of one (`risk/R<n>.md`, `qa/plan.md`, `qa/run<n>.md`,
  `qa/screenshots/run<n>/`).
- A password, token or session value in your dispatch prompt, or one you create, is never
  written: not in your ledger, the handoff, a report, a screenshot or a commit. An account name is
  not one of them.

## Handoff and final report

Write `<feature-dir>/handoff/<id>.md` in the form your brief names
(`matomo-orchestrate/references/artefacts.md`). Every statement in it must be true of the state
you hand back: the orchestrator accepts the work from this file without reading the code, and the
review derives the same facts independently.

Your final message to the orchestrator is at most 15 lines: status (`done`, `needs decision` or
`blocked`), the acceptance checks with pass or fail, open problems, and the path of the handoff.
No code and no long explanation.
