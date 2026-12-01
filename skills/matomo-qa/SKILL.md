---
name: matomo-qa
description: QA of a Matomo core or plugin change from the outside — plan mode derives a QA document from the change (behaviour per feature with evidence, a permission matrix per added or changed surface, the setup the checks need, and executable checks with stable ids, role, steps and expected result, plus known defects, deferred work, out of scope and open questions); run mode executes that document against the checkout's DDEV instance, with test users per role, test data and screenshots of the region under test, and reports pass, fail or could not run per check, with failures as findings by the shared severity rules. Neither a code review nor a fixer — it never edits code, never judges implementation quality and never changes the Matomo environment. Use when asked to QA a branch, PR or range, to write a QA or manual test plan for a Matomo change, to test a change's permissions, or to run a QA plan against a local instance.
---

# Matomo QA

QA documents what a change does and tests it from outside, as a user, API client or operator
meets it. It never edits code, never reviews implementation quality and never fixes: a failed
check is reported, and fixing it is `matomo-develop`'s. For a code review use `matomo-dev-review`.

Rules and procedures live in `<this-skill-dir>/../matomo-rules/`.

## Target

Per `matomo-rules/references/review-target.md`: explicit range or PR first, else the current branch
against its resolved dev branch. Plan mode may also work from the user's pasted notes without a
range; then it invents no base and says so under "Scope and sources".

## Inputs

- The diff and the repository at head, the requirement, and, when given, the user's decisions
  and the out-of-scope list.
- Not an implementer's plan, notes or hand-back. The QA document is derived from the code and
  the requirement independently, as a review is; what the author believes is not evidence.

## Output directory

The caller names it. Default: `<root>/.ai-artefacts/qa/<target>/`, where `<root>` is the Matomo
checkout or plugin repository of the change and `<target>` is the branch name or the PR number. It
holds `plan.md`, one `run<n>.md` per run, and `screenshots/`. Before the first write, make sure git
ignores it: `git -C <root> check-ignore -q <output-dir>/x`. If it does not, add `.ai-artefacts/` to
`$(git -C <root> rev-parse --path-format=absolute --git-common-dir)/info/exclude` when the directory
is under it, and otherwise ask the caller for an ignored one.

## Modes

The caller names the mode. Without one, plan mode runs, then run mode when its inputs are given.
Run mode without a `plan.md` writes it in plan mode first.

## Plan mode

Read-only: it writes the QA document and nothing else, and runs no tests, builds or requests.
Follow `references/qa-document.md` and write `plan.md`. Every check gets an id (`Q1`, `Q2`, …)
that stays fixed for later runs, a kind, the role it runs as, its setup, steps and expected
result, so that an agent with only the document, the instance and a login can execute it. An
existing `plan.md` is updated in place, by the id rules of `references/qa-document.md`.

## Run mode

Runs only against the checkout's DDEV instance, the one that runs the code of `<root>`
(`references/run.md` § 1). There the console and the URL reach the same database, and tokens and
temporary users may be created. Asked to run against another instance, it does not start: it says
that run mode needs the checkout's DDEV instance, and `plan.md` stands as the manual test plan.

Needs, from the user for this run: a superuser account of that instance with its token, its
password or both, and the grant to create records in it; for a plugin repository outside a
Matomo checkout, also which checkout's instance loads it. Without these it does not start: it says
which is missing, and `plan.md` stands as the manual test plan. The caller may name a subset of
check ids (a re-run after a fix); otherwise every check runs.

Follow `references/run.md` and write `run<n>.md`, numbered and claimed as it says: a number is
never used twice, and a run that stops keeps its report with `Stopped: <reason>`. Limits:

- **Secrets stay in the conversation.** A password, token or session value the user gives or the
  run creates is never written to a file, a report, a commit or a screenshot, and never sent in
  a URL.
- **The environment is not QA's to change.** No edit of `config/config.ini.php`, no DDEV change,
  no `development:enable` or `development:disable`, no plugin activation or deactivation, no core
  or plugin update. A check that needs one is `could not run` with the reason.
- **What it may write in the instance:** one site of its own; temporary test users of its own
  with the prefix `qa<n>_` (`<n>` the run number), a superuser among them when a `ui` check runs
  as that role; tokens for those users and for the account the user gave; the temporary tokens
  Matomo's own commands add to a superuser's account; and visits and feature data in its own site.
  Beyond those tokens, it never changes or deletes existing sites, users or their data, and
  deletes nothing it did not create; the one exception is archiving, which turns re-archiving
  queued for other sites into invalidations (`references/run.md` § 3). A system-wide setting is
  changed only when a check is about that setting, is restored after it, and is listed.
  Everything created is listed under "Created in the instance" for the user to remove; nothing
  is cleaned up silently.
- **No browser tool, no `ui` checks.** `api`, `cli` and `data` checks still run; each `ui` check is
  `could not run: no browser tool`. No sub-agents are needed.
