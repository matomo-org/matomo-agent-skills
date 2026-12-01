# QA document

The output of plan mode: what the change does, who may do it, and the checks that show it. A
person uses it as the manual test plan; run mode executes it by check id.

## What goes in

- **Every QA-relevant behaviour in the target**: UI, API, CLI, tracking, reporting, archiving,
  permissions, configuration, migrations, emails, scheduled tasks and plugin interactions, where
  the change has them. A refactor without observable effect is context, not a feature. Include
  behaviour removed or deliberately unchanged when a tester might otherwise expect it.
- **Evidence over speculation.** Sources: the requirement, the user's decisions, issue or PR
  text, screenshots, logs, failing checks or reproduction notes the user supplied, the diff, tests,
  docs, translations, comments, TODOs, skipped tests, and the behaviour of the code at head. Cite
  `path:line`.
- **Ambiguity is kept.** When behaviour cannot be inferred with confidence, say what evidence is
  missing; put the question under "Open QA questions", not a guess into a check.
- **No severities.** The document describes behaviour; it does not judge the code.
- **Separate the reasons something is not tested**: `out of scope` (the user or the requirement
  excluded it), `known defect` (evidence that it is wrong now), `deferred` (left for later on
  purpose), `ignored for now` (accepted as it is). A concern without evidence goes under "Open
  QA questions".

## How to derive it

1. **Scope and sources.** Pin the target; list what was read and what was not.
2. **Features.** Group by behaviour a user, API client or operator can observe. For each: the
   surface, the actor, the prerequisites, the happy path, the expected result, the data or state
   it changes, and the boundaries (empty, first-use, disabled, invalid states that are part of
   the expected behaviour, and browser, environment, scheduler or data-volume assumptions where
   they are explicit).
3. **Permission matrix.** For each surface the change adds or changes — page, controller action,
   API method, console command, widget, report — find the access check in the code and fill one
   row (below).
4. **Setup.** What the checks need, as far as the code shows it: site settings, users per role,
   data, plugin or system settings.
5. **Checks.** A happy-path check per feature; a permission check per matrix cell that differs
   from its neighbour; a boundary check per boundary the behaviour or a user-visible contract
   states; setup, data, integration and regression checks where the behaviour or a user-visible
   contract implies them. Each traceable to a feature note or a matrix cell.
6. **Defects, deferred work, out of scope, open questions, evidence limits.**

Useful commands, with `<base>` and `<head>` pinned by the target:

- `git diff --name-only <base>...<head>`
- `git diff <base>...<head> -- <path>`
- `rg -n 'TODO|FIXME|skipped?|ignored for now|follow[- ]?up|known issue|out of scope|deferred' <path>`
- `rg -n 'checkUserHas|isUserHas|hasUserSuperUserAccess|isUserIsAnonymous|checkUserIsNotAnonymous|checkSitePermission|checkTokenInUrl|Nonce::checkNonce' <path>`
  for the access checks of the matrix.

## Roles

Columns of the matrix and values of a check's `Role`, from least to most access:

| Role | Who |
| --- | --- |
| `anonymous` | no login; the built-in `anonymous` user, which has no access to a new site |
| `no access` | a logged-in user without access to the site |
| `view` | a user with the `view` role on the site |
| `write` | a user with the `write` role on the site |
| `admin` | a user with the `admin` role on the site |
| `superuser` | a user with superuser access |
| `—` | a console command: it runs on the instance host without a login |

A surface gated by a capability rather than a role says so in the row, and the capability
becomes part of the role in its checks (`view + <capability>`).

## Checks

Every check has:

- **Id**: `Q1`, `Q2`, … in document order. An id is never reused or renumbered once a run has
  reported on it; a check dropped later keeps its id with the note `withdrawn: <reason>`.
- **Kind**: `ui` (in a browser), `api` (an HTTP API request), `cli` (a console command), `data`
  (a stored or reported effect — tracked visits, archived reports, an update's result — read back
  through the API).
- **Role**: one of the table above.
- **Covers**: the feature, and one of `happy path`, `permission`, `boundary`, `setup`, `data`,
  `integration` (including asynchronous effects: scheduled tasks, archiving), `regression`.
- **Setup**: the setup ids it needs.
- **Steps**: numbered, concrete: the URL path or menu, the API method and its parameters, the
  console command and its options. A placeholder is named (`<qa-site>`), never a real login,
  password or token.
- **Expected**: the observable result — what is shown, returned, stored or refused, with the
  message where the code gives it.
- **Evidence**: `path:line` the expectation rests on.

## Format

```markdown
# QA document: <target>

## Scope and sources
- Target: `<base-sha7>...<head-sha7>` (<branch or PR>) | pasted notes, no range
- Requirement: <one line, stated or inferred>
- Sources inspected: <list>
- Sources not inspected: <list and why>
- Assumptions: <list>

## Feature and behaviour summary
- <Feature>: <behaviour in a tester's words>

## Feature notes

### <Feature>
- Surface: <page, API method, command, widget>
- Actor: <role>
- Prerequisites: <setup ids>
- Happy path: <actions>
- Expected result: <observable result>
- Data or state changes: <what is stored, archived, sent>
- Boundaries: <empty, first-use, disabled, invalid states that belong to the behaviour; browser,
  environment, scheduler or data-volume assumptions where explicit>
- Evidence: <path:line, ...>

## Permission matrix

| Surface | anonymous | no access | view | write | admin | superuser | Access check |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `<Module.method>` | denied: <message> | denied | allowed | allowed | allowed | allowed | `<path:line>` |

A cell is `allowed`, `denied: <what the user gets>`, or `not determinable from the code`.

## Setup
- S1 · Site: <name pattern, settings the checks need (ecommerce, timezone, currency, ...)>
- S2 · Users: <one per role the checks use>
- S3 · Data: <visits, goals, feature records; how much, over which dates; archived or not>
- S4 · Settings: <plugin or system settings, and their values>

## Checks

### Q1 · <title>
- Kind: <ui | api | cli | data> · Role: <role> · Covers: <feature> · <purpose>
- Setup: <S1, S3>
- Steps:
  1. <step>
- Expected: <observable result>
- Evidence: <path:line>

## Not suggested from current evidence
- <check a tester might expect, and why the evidence does not support it>

## Known defects, deferred work, ignored cases
- <known defect | deferred | ignored for now>: <behaviour or limitation>
  Evidence: <path:line or source>
  QA impact: <what a tester will see>

## Out of scope
- <item and its source>

## Open QA questions
- <question and why it matters>

## Evidence limits
- <what could not be confirmed>
```

When a section has no entries, write `None found in inspected sources.` under it rather than
dropping it.
