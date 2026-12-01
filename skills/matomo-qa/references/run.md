# QA run

Executes the checks of `plan.md` against the checkout's DDEV instance and writes `run<n>.md`. Every
API method and command below is as Matomo core defines it, except the `visitorgenerator:*`
commands, which come from the VisitorGenerator plugin (a submodule of core). Use nothing else to
create records.

`<n>` is the run number the caller names, else one above the highest `run<k>.md` in the output
directory. A number is never used twice: when `run<n>.md` exists, the run does not start. The run
starts when it writes `run<n>.md`, which claims `<n>`, with the heading
`## Matomo QA run <n>: Stopped: did not finish` and an empty "Created in the instance" section:
after the reading checks of § 1, just before "Reach the instance", the first step that may create
a record. A run that stops before has created nothing and writes no report; it tells its caller
why. Every record the run makes — site, user, token, also a token Matomo's own commands add, a
changed setting — is appended there when it is made, with its id, or for a token its description
and account, so the list survives a run that stops midway. A run that stops after it started sets
the heading to `Stopped: <reason>` and keeps the checks that ended before the stop; one that
finishes replaces it with its verdict (§ 5). Records are named with `<n>` and `<slug>`: the target
with every character other than letters, digits, `.`, `_` and `-` replaced by `-`, shortened so
that a login stays within 100 characters (`Piwik::checkValidLoginString`).

## 1. Before the setup

- **Instance.** The DDEV project of the Matomo checkout `<checkout>`: `<root>`, or, for a plugin
  repository, the checkout that holds it as `plugins/<Plugin>`, else the one the user or caller
  names (`<Plugin>` the `name` of its `plugin.json`). `ddev describe -j`, run in that checkout,
  reads the project without changing it: `raw.approot` is the checkout, `raw.status` is `running`,
  and `raw.primary_url` is the URL; a URL the user names must be that one. Otherwise stop and say
  so. Starting DDEV is the user's.
- **Inputs.** A superuser account of that instance with its token, its password, or both, and the
  user's grant for this run to create records in it. API requests need a token, a temporary
  superuser needs the password (section 3). Missing either: stop, say which, and hand back
  `plan.md` as the manual test plan.
- **Code under test.** The instance runs the working tree of `<root>`. Each plugin the change
  touches is activated (`plugin:list --filter-plugin=<Plugin> --json`) and loaded from `<root>`'s
  copy (`<root>` itself for a plugin repository, else `<root>/plugins/<Plugin>`): the line of the
  checkout's `.ddev/docker-compose.local-plugins.yaml` (written by
  `ddev matomo:plugins:mount`) that mounts `/var/www/html/plugins/<Plugin>` has that copy as its
  source, or, without such a line, that copy is `<checkout>/plugins/<Plugin>`. When the plan has
  a range, its head is `git -C <root> rev-parse HEAD` or an ancestor of it
  (`git -C <root> merge-base --is-ancestor <plan-head> HEAD`), so a re-run after a fix runs on the
  fixed code; the report's target ends at that HEAD, and its plan line names the plan's head.
  Otherwise the instance runs other code than the plan describes: stop and say what differs.
  Tracked changes (`git -C <root> status --porcelain --untracked-files=no`) are named in the
  report.
- **Console.** From the Matomo checkout root, one command at a time:
  `ddev matomo:console <command>` (`matomo-rules/references/tooling.md`). It runs as superuser
  without a login.
- **Tools present.** `plugin:list --filter-plugin=VisitorGenerator --json` shows whether
  `VisitorGenerator` is activated. It is never activated by the run.
- **Reach the instance**, last: with a password alone it creates the first record (section 2).
  An API request as the superuser to `UsersManager.hasSuperUserAccess` returns `true`. Anything
  else — no response, an error, `false`, a login that needs a second factor — stops the run with
  the reason. The answer "Database Upgrade Required" means an update is pending; running it is
  not QA's. `API.getMatomoVersion` gives the version for the report.

## 2. Requests and secrets

API requests are `POST <url>/index.php` with `module=API`, `method=<Module.method>`,
`format=json` and the method's parameters in the body. The authentication goes in the body as
`token_auth`, or in an `Authorization: Bearer` header: never in the URL, where it reaches server
logs, the report and screenshots.

- **Test users.** Each gets a token from `UsersManager.createAppSpecificTokenAuth`, sent without
  `token_auth` (the method then authenticates by the password), with the user's own `userLogin`
  as `userLogin` and its password as `passwordConfirmation`, `description` = `qa<n>_<slug>` and
  `expireHours` = `24`. A request that fails on two-factor authentication has stored the token
  before failing, unseen by the run: it is listed all the same. When two-factor authentication is
  enforced for all users, the request answers "You must set up two-factor authentication": checks
  as that user are `could not run: two-factor authentication enforced`, and the token goes when
  the listed user is removed.
- **Superuser.** Use the token the user gave; with a password alone, create a token for that
  account the same way. `api` checks as `superuser` use that token. `ui` checks as
  `superuser` log in as the temporary superuser of section 3, never as the user's account; with a
  token alone there is none, and they are `could not run: no password to confirm a temporary
  superuser`.
- **Generated passwords** for test users, and every token, live only in this conversation: not in
  `run<n>.md`, a screenshot name or content, a commit or any other file. Evidence quotes a
  request with the secret replaced by `<token>`.

## 3. Setup

Create what the `Setup` section of `plan.md` asks for, and nothing more. Each run creates its own
site and users, named with its run number `<n>` and `<slug>`. The passwords of an earlier run's
users went with that run's conversation, and its site carries what its checks changed. A name that
exists already (`UsersManager.userExists`) stops the run: an existing record is never reused or
changed.

Every row below writes to the instance except `anonymous`, as do the token requests of section 2
and a check whose steps change state: all of them run only under the user's grant.

| Need | How | Access |
| --- | --- | --- |
| The QA site | `SitesManager.addSite` with `siteName` = `qa<n>_<slug>`, `urls` = a placeholder domain, and the settings the setup names (`ecommerce`, `timezone`, `currency`, …) | superuser |
| A user per role | `UsersManager.addUser` with `userLogin` = `qa<n>_<slug>_<role>` (`view`, `write`, `admin`; a number appended for a second one), a generated password, an `@example.com` address and `initialIdSite` = the QA site, which grants `view`; for `write` and `admin`, then `UsersManager.setUserAccess` with `access` = the role and `idSites` = the QA site | superuser |
| A capability | after the role, `UsersManager.addCapabilities` with `userLogin`, `capabilities` = the capability the check names and `idSites` = the QA site | superuser |
| `no access` | `UsersManager.addUser` with `userLogin` = `qa<n>_<slug>_noaccess`, without `initialIdSite`, and no `setUserAccess` | superuser |
| `superuser` (`ui` checks) | `UsersManager.addUser` with `userLogin` = `qa<n>_<slug>_superuser`, without `initialIdSite`, then `UsersManager.setSuperUserAccess` with `hasSuperUserAccess` = `1` and `passwordConfirmation` = the given account's password | superuser |
| `anonymous` | no token and no session; on the QA site it has no access | — |
| Visits | tracking requests to `<url>/matomo.php` with `idsite` = the QA site, `rec` = `1`, `url` and `action_name`; for a past date also `cdt` (a Unix timestamp) and the superuser token as `token_auth` in the body, which core requires for a `cdt` older than a day by default. Or, with `VisitorGenerator` activated, `visitorgenerator:generate-visits --idsite=<qa-site> --no-logs --limit-fake-visits=<count> --days=<days>`, which adds a 24-hour token "System generated VistorGenerator" to the account of the earliest-registered superuser, not necessarily the given one (`Piwik::requestTemporarySystemAuthToken`) | none; superuser for `cdt` / console |
| Goals | `visitorgenerator:generate-goals --idsite=<qa-site>` (creates a few predefined goals) | console |
| Reports | a report read through the API archives the QA site on request when browser-triggered archiving is on: "Archive reports when viewed from the browser" under Administration › System › General settings, which, once saved, overrides `enable_browser_archiving_triggering`. Otherwise `core:archive --force-idsites=<qa-site> --disable-scheduled-tasks`, which archives only the QA site but, like every archiving run, first turns re-archiving queued for other sites into invalidations; where it cannot start processes it sends HTTP requests instead and adds a 36-hour token "System generated CliMultiNonAsyncArchive" to the same account as the Visits row | none / console |
| Feature data | the API methods of the change itself, as the role the setup names | per method |

- Each `addUser` sends a "user created" email to the account the request runs as; say so under
  "Created in the instance".
- Always pass the QA site's id. Never pass another site, `all`, or no site to a command that would
  then ask or default.
- `visitorgenerator:generate-websites` and `visitorgenerator:generate-users` are not used: they
  create records with generated names and no prefix. `visitorgenerator:generate-visits-db` is not
  used: it writes into the database directly instead of through the tracker.
- Not possible without changing something that is not the run's: `anonymous` with `view` (it
  changes the built-in user's access and notifies the superusers), a check that needs development
  mode (the UI demo, `vue:build`), another plugin activated, or a setting in
  `config/config.ini.php`. Those checks are `could not run` with the reason.
- A system-wide setting changes only for a check about that setting: note its value before, set
  it, run the check, set the old value back, and list both.

## 4. Running a check

Run the checks in id order, or the ids the caller named. Each runs as its role.

- **`ui`**: with the browser tool the agent has; none is prescribed. Prefer a browser profile of
  its own: logging in to the user's profile replaces the user's session there. Log in through the
  login form (`index.php?module=Login`) as the role's test user, and log out before the next role;
  `anonymous` stays logged out. Follow the steps and compare with `Expected`. Without a browser
  tool: `could not run: no browser tool`.
- **`api`**: the request of the steps with the role's token, as section 2 says.
- **`cli`**: the command of the steps through the console of section 1.
- **`data`**: the action of the steps, then the read-back through the API; for reports, archived
  as the "Reports" row of section 3 says.

**Screenshots** — for `ui` checks, and for a fail wherever the browser shows it:

- Of the region under test (the element), not the page; shared navigation, header and footer are
  not part of it.
- Before capturing, make sure no password, token, session value or real personal data is visible:
  the QA site holds only generated data, and a field that shows a secret stays out of the region.
- Stored in `screenshots/run<n>/` of the output directory as `<id>.png`, or `<id>-<k>.png` for
  several.

## 5. Results

Each check ends as one of:

- `pass` — with the evidence: what was shown or returned, the screenshot, the response excerpt.
- `fail` — a finding, below.
- `could not run` — with the reason, the mark `could show major` or `minor at most`, and the
  check restated as manual steps a person can follow. The mark says whether the check could have
  shown a `blocking` or `major` defect: judge it by `severity.md`, as if the check had failed. A
  permission check, or a check on a path users or API clients reach in normal use, usually could.
  Every such row carries it, whatever the verdict, also in a run that stopped.

Evidence quotes only records the run created. Anything else a response shows, such as other
users' logins and emails or other sites' names and URLs, is replaced by `<redacted>`.

A **finding** is written as `matomo-rules/references/severity.md` § Writing a finding says, with
the check id and surface as its place instead of `path:line`, and states:

- the severity by `severity.md`: start from the rule's default, apply the floors. A role reaching
  what it must not is the security floor (`SEC-01`, `SEC-02`); an error page, a broken control
  or wrong data on a path users reach is the floor of directly broken UI or API (`COR-01`,
  `COR-03`, `COR-04`); data dropped or overwritten is the data-loss floor (`COR-02`);
- the rule id when a rule covers it;
- what was observed against what `Expected` says, the steps to reproduce, and the evidence;
- an `Unconfirmed:` sentence when the defect may predate the change (the surface existed at
  `<base>` and the change did not touch the failing path).

**Verdict**:

- `Failed` — any check failed.
- `Incomplete` — none failed, and a check that could not run is marked `could show major`.
- `Passed` — otherwise.

## 6. Report

`run<n>.md` in the output directory:

```markdown
## Matomo QA run <n>: <Passed | Failed | Incomplete | Stopped: <reason>>

**Target:** `<base-sha7>...<head-sha7>` · **Checks:** <all | ids>
**Plan:** `<path of plan.md>` at `<plan-head-sha7>`
**Instance:** <url> · Matomo <version> · tracked changes <none | paths> · browser <tool | none>

### Findings
1. **<severity>** `Q4` <surface> — `<RULE-ID>` — <observed against expected, consequence>
   Steps: <numbered or one line> · Evidence: <screenshot path, response excerpt>

### Checks
| Id | Kind | Role | Result | Evidence |
| --- | --- | --- | --- | --- |
| Q1 | ui | view | pass | `screenshots/run<n>/Q1.png` |
| Q2 | api | no access | fail (finding 1) | <response excerpt> |
| Q3 | ui | admin | could not run (could show major): no browser tool | — |

### Created in the instance
- <kind> `<name>` (id <id>) — <created for which checks>
- Token `<description>` on `<login>` — <created for which checks or by which command>
- Setting `<name>`: <old> → <value> → restored to <old>

### Manual steps
#### Q3 · <title>
<why it could not run>; <the steps and the expected result, for a person>
```

Omit an empty section, except "Checks" and "Created in the instance" (`none`). Say `No findings.`
under Findings when it is empty.
