# Change Risk

How risky a change is to ship, independent of whether it has defects. A change with no findings can
still carry high risk; this rubric says which extra tests and evidence that risk calls for. It is
informal: it never changes a finding's severity and never gates a release. The `RISK-*` rules
(`rules/risk.md`) say when it is applied and recorded.

Only areas where the release rules cannot settle the risk from the code are listed. UI and UX
regressions and documentation stay with their rules.

## Classifying

Every area whose signal fires (Signals, below) is addressed: listed with every trigger it meets, at
the highest level among them, or dismissed as `not listed: <reason>` when no trigger is met. An area
whose signal does not fire is listed only when the change meets one of its triggers anyway. Each
listed area is one line `<area>: <level> — <trigger> (<path:line>); <trigger> (<path:line>)`, each
dismissed one `<area>: not listed: <reason>`; when no signal fires and no trigger is met, the
section holds only `Overall: none listed`. An area defines only the levels shown; an area without
`low` lists nothing below `medium`. The overall risk is the highest level of any listed area.

Each trigger expects the tests and evidence of its row, whatever the area's level. Dependency
updates, whose levels come from its group table, expects the row of its evidence table for its level.

A change a rule forbids is a finding to fix, not a risk to classify: a `DEP-*` rule outside a major
release (`rules/deprecation.md`), a `PERF-*` rule (a query per item in a loop, a query or remote call
per tracking request), `MIG-10` (a column dropped, renamed or retyped outside a major release).
Triggers that describe such changes apply where the rules allow them: in a major
release, on the deprecation path `DEP-01` allows, or for the part a rule leaves open.

A change to comments, docblocks, log messages or tests only is not listed in any area, unless it
adds or removes a docblock tag that code or the plugin contract reads (the `tags` signals).

Classify against what installations on the newest release run (the release tag
`rules/deprecation.md` selects). Work that tag does not contain is unreleased: a follow-up to it or a revert of it is
classified by its net effect against the latest release. A submodule pointer change is not listed
itself; the plugin change it pulls in is classified in the plugin's own repository.

A trigger is judged on input that completed at that release. When a change differs from it only for
input that ended the request or command in an uncaught error there (the throwing line at
`git show <base>:<path>`, no catch on its path), and head rejects or skips that input before writing
or sending anything for it, the trigger is listed one level lower where the area defines one, marked
`failed at base (<base path:line of the throw>; skipped at <head path:line>, before <head path:line of the first write>)`;
without all three lines it is listed as written. Instead of its row it expects a test with the
failing input and a test that input which completed at base runs unchanged through the changed path.
A trigger about error handling itself (catching errors or exceptions, retrying failed work, status
codes or responses) is listed as written.

## Signals

Signals are defined in `RISK_SIGNALS` in `scripts/inventory.py` and computed by it: the output's
`risk_signals` gives each area's `fires` value and the hits (file:line, or inventory row) that fired
it. Only changed code lines and changed docblock tags count; other comments, blank lines, tests,
built files, submodule pointers and files that are not code fire nothing, so the same range always
fires the same areas.

- `fires: true` — the area is addressed: listed or dismissed.
- `fires: "check"` (user-provided data, row hits only) — addressed when one of its rows carries a
  free-form value (the area's definition below); otherwise nothing is written.
- `fires: false` — nothing is written unless the change meets one of the area's triggers.

While planning, before a diff exists, run `inventory.py --root <root> --planned <paths>`: only path
signals are evaluated; the review of the change re-runs the script on the diff. Without Python, apply
`RISK_SIGNALS` to the diff by hand and say so.

## Evidence

Evidence states the dataset (size, sites, period) and the environment it was measured in. A
measurement not taken is stated as such, with the reason, never left out. "Realistic data volume" means
a volume where the changed query or loop behaves as on a large installation; test fixtures do not reach it.

Each expected item belongs to one of three groups:

- **Local** (unmarked): done during development.
- **CI** (marked `CI:`): tests that need an environment the component's CI provides and the
  development session does not. The repository's CI configuration (`.github/workflows/`) decides
  which environments that is. Postponed during development with "runs on CI"; with a PR, its CI run
  is the evidence.
- **Release QA** (marked `QA:`): checks that neither the development session nor the component's CI
  produces. Noted in the Risk section, not required by `RISK-03`.

A marker applies to the item it starts, up to the next `;`. An item without a marker that the
development session cannot produce is classified by the same test: CI when the CI configuration
covers it, otherwise release QA.

## Areas

A component's profile may add areas (`risk_areas` in `references/profiles.md`). They are classified
like the areas below and recorded the same way. They add to these areas and never change, lower or
replace one. An added area's signal is the `Signals:` line under its heading, a list of path globs;
`risk_signals` lists it marked `added`. Areas a plugin adds apply to changes in that plugin; areas
the repository root's profile adds apply to every change.

### Tracking path

Code on the tracking request path: tracker, dimension hooks (`onNewVisit`, `onNewAction`, ...),
tracker event handlers, and code that runs on customers' websites: `piwik.js`/`matomo.js`, plugins'
`tracker.js` (merged into it), Tag Manager templates and runtime (active containers are regenerated
regularly, so a change reaches already published containers), and `optOut.js`. It also
runs inside QueuedTracking, which replays only the request parameters, `$_SERVER`, `$_COOKIE`, the
token and the queue time (`core/Tracker/RequestSet.php`) in batch transactions. Not listed when
per-request work, what is recorded and how requests are processed are unchanged (messages, renames,
refactors doing the same work).

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Adds fixed in-memory work per hit (conditions, a lookup in data already loaded: tracker cache, request); work that grows with the request content (parsing or normalising its values), which `SEC-10` bounds | State it |
| medium | Changes the implementation or library a per-hit step relies on (location lookup, device detection, parsing); I/O, other than a query or remote call, that only requests carrying the feature's own parameters pay; reads request state other than parameters, `$_SERVER` and cookies (body, current time read directly, session); a new exception that can escape request processing; a change to code generated for websites (templates, a plugin's tracker code) or to the opt-out code | Reasoning about the per-hit cost; tracker tests including a bulk request; for a changed implementation or library, a before/after measurement per hit; for request state and exceptions, whether QueuedTracking replays it the same way (citing `RequestSet`) or a QueuedTracking processor test; for generated and opt-out code, their JS tests and what changes in already published containers after regeneration |
| high | Changes a query, write or lock that runs for every request: its condition (time or site bound), ordering, or the code path that issues it; I/O other than a query or remote call that every request pays (a feature a site or global setting enables counts as every request); triggers archive invalidation or clears caches from the tracking path (Archiving too); clears the tracker cache; adds or changes a `log_*` column; locking reads, or reading and then updating across hits of one visit; catching DB errors; changed transactions or retries; changes which requests are recorded, visit recognition, or the values written to `log_*` (which requests are rejected and what clients receive belong to Client contracts); changes the behaviour of core's tracker (`js/piwik.js`, built into `matomo.js`), the hooks and tracker methods it exposes to plugins, or the runtime of containers generated for websites | Before/after measurement (time per bulk request of N hits) and a tracker test covering bulk requests; for invalidation or cache clearing, the Archiving invalidation evidence for a realistic day of traffic; for writes, locks, transactions and caught errors, a concurrent test (same and neighbouring visits); CI: for the same changes, that test on the other database engines; QA: for the same changes, a QueuedTracking run with an injected deadlock, stating what the queue does; for what is recorded, tracker tests with bulk and edge-case requests asserting what is stored; for `matomo.js`, the minified size difference and `tests/javascript` coverage; for plugin hooks, `tests/javascript` coverage of the hook API and the tracker tests of plugins bundled with core; for the container runtime, a container published before the change, regenerated and checked |

### Archiving

Archiving has two parts with different reach:

- **Engine**: core code that decides which archives are built, how, when and from what (the engine
  paths of `RISK_SIGNALS`). Its behaviour affects every report of every plugin.
- **Plugin record code**: a plugin's `Archiver` and `RecordBuilders`. Its behaviour affects only that
  plugin's reports, but its cost is paid by the whole `core:archive` run.

Archiving that a request triggers (range periods, browser-triggered archiving) counts as archiving.
Not listed when neither part changes.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Plugin record code only, meeting no higher trigger: in-memory processing of rows (filters, sums, sorting, copies) using array, string or arithmetic work only, a refactor, or any other change | State it |
| medium | Changes an aggregation query without touching its joins, subqueries or the columns it filters, groups or sorts on; adds a fixed number of queries per archive; adds archive records with a row limit; adds work that runs once per configured item (a user-defined report, funnel, model or similar entity), multiplying with items × sites × segments × periods; constructs site, period or segment objects or posts an event inside a loop over sites, periods or rows; any engine change that meets no high trigger | EXPLAIN of the changed queries on a realistic data volume, including one segmented variant; system or integration tests across period types (ranges too) and a segment; for per-item work, its cost per item and a measurement or estimate with a realistic number of items (stated), and whether a configured cap (execution time, row limit) bounds it; for work inside loops, time and calls per archive with a realistic number of sites and periods; CI: for engine changes, the core archiving system tests (`tests/PHPUnit/System`) |
| high | Cost, wherever the code lives: a new or changed join or subquery on `log_*`, including correlated subqueries and temporary or derived tables; changed columns a `log_*` query filters, groups or sorts on (they decide index use); a removed date or site condition in a `log_*` query or join; a `log_*` query whose result is not grouped and limited in SQL (no grouping, or grouping by a column other than a fixed-set dimension, such as a URL, an id or a free-form value, without a ranking query or limit); a record added without a row limit, or a row limit removed or raised; work per visit or per row in SQL; in-memory work over rows × rows of the same data-dependent set. Engine behaviour: segment SQL generation; which archives are built, reused, invalidated, purged or retried, including new or broader invalidation triggers; cache clearing or invalidation inside a loop over sites, periods or archives; how periods aggregate from sub-periods; how archives are selected and read; concurrency or locking | Before/after `core:archive` measurement on a realistic data volume (time, peak memory, query count) with EXPLAIN for segmented variants; for row limits and ungrouped results, the record's row count and peak memory at a realistic cardinality; for engine behaviour, tests through each changed path across period types (ranges too), a segment and several sites; for invalidation, retries and cache clearing, how many archives a typical trigger creates, keeps or rebuilds; for concurrency, a parallel-run test or explicit reasoning about the locks; when the changed path posts events that let plugins alter archiving (which sites, periods or archives are built, whether archiving may run, raw data or aggregation, which archiver runs, the order archives are built in), those events (`Piwik::postEvent` along the path), with the change tested under each kind of alteration they allow, through a test listener |

### Live-data reporting

Raw-data queries issued outside archiving: Live and the visitor log, Transitions, the real-time map,
segment value suggestions, Overlay, plugins' raw-data views. Raw-data queries run by archiving,
including archiving a request triggers, belong to Archiving; pre-processed reports read archives and
belong to Report processing. Engine code these queries go through as well (segment SQL generation, the
log query builder, `LogAggregator`) is classified under both areas: here by these triggers, and at
least at the level it gets under Archiving, since a slow query here holds up a user's request. Not
listed when no code that issues or processes these queries changes.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Changes processing of rows already fetched, with the same queries; or any other change to this code that meets no higher trigger | State it |
| medium | Changes a raw-data query without touching its joins, subqueries or the columns it filters, groups or sorts on (selected columns, bound values); changes how many rows are fetched within a cap the server sets, including a count the client picks within it; issues existing queries as several requests per view (for example loaded in parts or in parallel); per fetched visit or action, renders a view or template or constructs site, period or segment objects | EXPLAIN on a realistic data volume, including a segmented variant where segments apply; for split or parallel requests, the total time and number of queries per view before and after; for per-row work, time per view with a realistic number of visits and actions |
| high | A new raw-data query; a new or changed join or subquery, or changed columns a raw-data query filters, groups or sorts on (they decide index use); a segment applied to a raw query for the first time; a server-set cap raised or removed; a raw-data query issued without the configurable execution-time limit the existing raw-data queries apply | Before/after timing on a realistic large site; EXPLAIN; a test with the largest client parameters (high limit, long time window, segment) |

### Report processing

Code that turns archived reports into responses at request time: DataTable filters and manipulators,
processed metrics, row evolution, flattening and comparison, renderers and exports, visualizations
and the report tables in the browser. Archiving and raw-data queries are their own areas; a query or
API call per row is a `PERF-04` finding. Not listed when none of this code changes.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Filters, processed metrics, sorting, relabelling or copying of report rows using array, string or arithmetic work only; any other change that meets no higher trigger | State it |
| medium | Per row or per metric: posts an event, constructs site, period, segment or view objects, or writes logs or notifications; one request or widget per configured entity; in the browser, a lookup over the whole table inside a per-row or per-cell loop | Time and calls per request on a report with a realistic number of rows (stated); for browser code, render time on a large table |
| high | Loads subtables, or expanded or flattened data, per row or per period, or changes how they are loaded; changes which periods a request fetches (sub-period granularity for ranges, comparisons, evolution graphs); output that expands rows into a dense rows × columns matrix | Peak memory and time for a large report over a long range (rows, periods and depth stated); for period changes, the number of archive reads per request before and after |

### Authentication and sessions

Login, logout, sessions, passwords, 2FA, tokens, step-up checks, the `Auth` and `Access` objects,
and the entry points a request can authenticate through. A new API method or action with ordinary
view or write access is not listed: `SEC-01` and `SEC-02` cover it.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Touches authentication code without changing any decision — who is let in, as whom, with which access, and which credentials or sessions are created, kept or ended (logging, messages, login page layout keeping its form and nonce) | State it |
| medium | Changes access checks or capabilities; a new entry point with unusual access (anonymous allowed, several sites, acting on other users' data); changes to token management screens and listings that do not issue, validate or revoke tokens | Integration tests for every role (anonymous, view, write, admin, super user, user of another site), asserting both allowed and denied |
| high | Changes authentication itself (login, logout, sessions, issuing, validating or revoking passwords, 2FA or tokens, step-up checks); adds or changes a `doAsSuperUser` call; changes to what the `Auth` or `Access` classes decide, or to auth state across bulk sub-requests; a new way for a request to authenticate (token in a URL, embedding, forced API session); brute-force detection; login event contracts | The role tests, plus negative tests for the flow: wrong, expired or other user's token; missing 2FA; a replayed one-time token; the session after logout or password change; a failed authentication leaving no state behind; mixed bulk sub-requests where relevant. Whether every new or changed authentication path goes through the classes plugins and integrations can replace or decorate through DI (`Auth`, `SessionAuth`, `PasswordVerifier`, `Access`), so their checks still run |

### User-provided data

Free-form values only: text, names, labels, URLs, patterns, expressions, arriving in requests,
tracking data, uploaded or imported files, or third-party responses; values an administrator sets in
config files are `PHP-08`'s and not listed here. A value is not listed when it is strictly validated
on every path that writes it, values stored before the validation existed included: rejected unless
it is an integer, boolean, date, site id, member of an enum or allow-list, or matches a strict
pattern; filtering counts when its result can only contain safe characters. HTML-encoding on input
(`Common::sanitizeInputValue`, `autoSanitizeInputParams`) is not validation: it is wrong for JS,
CSV, XML attribute and tooltip contexts. A change to the sanitising layer itself is `high` whatever
the input.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Free-form input from authenticated users about their own data, reaching only bound SQL and the default escaping (Twig autoescape, Vue mustache) | State it |
| medium | Free-form input stored and later shown to other users; reaching formats with their own encoding (exports, email reports, XML or JSON renderers, tooltips, graphs); regex, pattern, segment or filter expressions | Tests that send a hostile value (markup, script, formula prefix, quotes, multibyte, very long) through to each output it reaches, asserting it is encoded or rejected |
| high | Free-form input from anonymous or tracking requests reaching UI, exports or admin views; changes to raw-HTML sinks or the sanitising layer (`vueSanitize`, escaping helpers, renderers, `@unsanitized`, an API class's `autoSanitizeInputParams`); parsers for uploaded or imported files; free-form input reaching a server-side fetch, file path, shell command or `unserialize` | The same tests end to end, from the lowest-privilege origin to every view (a UI test asserting through the DOM that the payload is inert, each export or email renderer); size and complexity limits tested for parsers and regexes; state which outputs were covered |

A fix for a private report writes its own hostile values (`SEC-12`).

### Privacy controls

Consent, opt-out and Do Not Track (server side and in the JS tracker), compliance policies, visitor
identification (`config_id`, visitor id, user-id hashing, cookies, cookieless tracking),
anonymisation, GDPR erasure and export, retention deletion, and data sent from an installation to
any host other than itself. Whether new personal data is covered at all is `SEC-11`'s; the tests
that prove it are this area's. Not listed when no personal data is added, no consent,
identification, anonymisation, erasure, export or retention behaviour changes, no cookie is added,
renamed or changed in lifetime, domain or path, and what is sent to third parties is unchanged or
reduced.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | A new field, report or export holding personal data; a new code path that applies an existing control without changing what it decides; a new outgoing request to a third party, or new data in an existing one, that carries no visitor or user data (site URLs, versions, counts); adding or renaming a cookie that does not identify visitors or carry a session, or changing its lifetime, domain or path | Tests with the relevant setting on and off (anonymisation, DNT, opt-out), asserting what is stored, and that erasure and export reach it; for outgoing requests, the destination and the complete payload stated, the setting that disables the request and its default, and a test that nothing is sent when it is disabled; for cookies, the cookie list (name, lifetime, scope) before and after |
| high | Changes to what consent, opt-out or DNT decide; to visitor identification; to anonymisation; to GDPR erasure or export; to retention deletion or when it runs; to compliance policies; sending new visitor or user data, or data that identifies an installation's users, to a third party | Tests across the combinations of relevant settings (consent required yes/no × given, not given or withdrawn; opt-out; DNT; anonymisation level; compliance policy) asserting what is stored; for deletion and erasure, only the targeted subject's data is gone and others' is intact; JS tracker changes tested in `tests/javascript`; for data sent to a third party, the medium items and the consent or setting that permits it, with a test that it is not sent without it |

### Data deletion

Code that deletes stored rows or tables, or overwrites rows in bulk: what deleting a site, user,
goal, segment, report or similar entity also removes; console commands, scheduled tasks and updates
that delete or rewrite rows; plugin uninstall. A statement is bulk when it is not bound to one
entity the caller names. Retention deletion and GDPR erasure are Privacy controls'; archive purging
is Archiving's; the runtime of a delete or rewrite in an update is Upgrade cost's, what it removes
is classified here. Deleting more than the operation was asked to is also a `COR-02` finding. Not
listed when which rows are deleted is unchanged, or only rows the same operation created are deleted
(temporary tables, its own cache entries, the rollback of its own insert).

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | Changes what deleting one configuration entity removes; a new delete, or a changed condition of one, bound to one entity, on tables that scale with configuration (sites, users, goals, segments, options) | A test that deletes one entity and asserts its dependent data is gone and the same data of another entity, site and user is intact |
| high | Deletes or bulk-overwrites rows in `log_*`, archive or other tables that grow with traffic, outside the paths Privacy controls and Archiving cover; a bulk delete or overwrite on configuration tables; dropping or truncating a table | The test above at the scale of the operation, with neighbouring sites, periods and users asserted intact; for console commands, whether the command confirms or offers a dry run, and its test; the rows a typical run removes, counted on a realistic dataset; QA: how the data is recovered from a backup |

### Upgrade cost

Update files, and a log dimension's `$columnType`, which core's updater applies with `ALTER TABLE`
and no update file (`core/Columns/Updater.php`): a new dimension adds its column, a changed type
modifies it. The updater joins all of a release's changes to one table into one statement.
Invalidation an update schedules is classified here, not under Archiving. Not listed when there is
neither, or when every step only touches tables that scale with configuration (sites, users,
goals, segments, options) or config files.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| low | Creates a table, with the keys and indexes the same update adds to it | State it, with the statement |
| low | Adds columns at the end of an existing `log_*` table and changes nothing else in it (no `AFTER`, no index): MySQL 8.0 and MariaDB 10.6 add them instantly, without copying the table | State it, with the statement |
| medium | `ALTER` or rewrite of archive tables or of other core or plugin tables that grow with traffic | Runtime estimated from realistic table sizes (row count × measured rate); whether the web updater could time out; if it could, the update is marked with `isMajorUpdate()` |
| medium | Invalidation limited to the current month | The Archiving invalidation evidence for the update |
| high | Changes an existing `log_*` column (type, length, charset, collation or nullability; `MIG-06`); drops a `log_*` column; adds an index to an existing `log_*` table; adds a `log_*` column at another position than the end; rewrites `log_*` rows | QA: runtime measured on a large dataset; locking behaviour (online or blocking DDL) |
| high | Invalidation reaching beyond the current month, for any number of plugins or sites, that the `MIG-05` pre-check confirms is needed | The Archiving invalidation evidence for the update |

### Extension surface

What plugins may extend, call, replace or hook into (the plugin-facing part of `deprecation.md`'s public surface, plus other DI services plugins can replace, Twig blocks and variables, and core's test framework): `@api` classes,
methods and interfaces, services plugins can replace through DI, events including the generic
`API.<Plugin>.<method>(.end)` ones, Twig blocks and variables, CoreHome exports, and core's test framework that plugin tests use. Untagged code is
internal (`ARCH-11`). Not listed when none of it changes, or only its internals change while its
behaviour stays the same. A change whose stated intent is a bug fix is not listed for the corrected
result itself, when a regression test covers it (`TEST-02`); other behaviour it changes on the same
surface is classified as usual. A change to the
response the generic `API.*` events carry is classified under Client contracts only.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | Behaviour plugins observe changes while signatures stay compatible: other return values or payload contents within the documented type, a hook fired in additional situations, a new public method on an `@api` class plugins extend (name clash), a changed value or meaning of an existing template variable or CoreHome export | Why existing callers, subclasses and listeners keep working under the documented contract |
| high | Anything that can break plugin code when it loads or is called: removed, renamed or `final` members, including surface removed by a tag (`@api` removed; `@internal` or `@ignore` added); changed signatures or types, including new parameters or native types on `@api` methods plugins may override; methods added to `@api` interfaces plugins may implement; a hook no longer fired where it was, or fired at a different point or in a different order (archiving order, multi-site archives, archive-blocking hooks); a contract change in a service plugins replace through DI | What plugins must change; CI: the suites of the plugins the CI checks out; tests through the path the change opens (for example a hook altering the site set) |

### Client contracts

What callers of the HTTP API and the tracker send and get back: the mobile SDKs and app, Matomo for
WordPress, the log importer, the PHP and JS trackers, tracker-proxy, QueuedTracking, Looker Studio,
and plugins. HTTP callers go through the API proxy, which converts parameters to the declared types;
direct PHP calls (`API::getInstance()`, how plugins use another plugin's API, `ARCH-05`) get no proxy
conversion. Direct callers in the repository are checked by path; for those in other plugins, the
documented contract decides. A form *worked* when the documented contract (docblock, API reference) accepts it or the proxy
converts it to an accepted value. A response that was malformed and becomes valid is not a contract change. Rejecting a value outside the documented set, which used to be
silently defaulted or failed further on, is hardening (`API-02`, `SEC-06`), not a risk. Not listed
when no response shape, status code or authentication source changes, every input form that worked
over HTTP is still accepted (proxy conversion counts; cite it), and no direct PHP caller outside tests
passes a value that is now rejected.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | Over HTTP, a method or parameter rejects a form that worked before (numeric strings, lists, `all`, legacy aliases); an HTTP API method no longer callable for some or all users (`@ignore`, `@hideExceptForSuperUser`); a direct PHP caller of an API class in the repository, outside tests, passes a value now rejected; HTTP API (`module=API`) errors change status code (for example 200 with an error body becomes 4xx; controller and widget pages are not listed); additive changes to shared output (keys or columns every report or every method returns); the format or unit of an existing value changes (dates, numbers, rounding), unless a stated bug fix with a regression test corrects it | The forms that worked before, citing how the proxy handles them; tests that the forms meant to keep working still do; each affected direct caller (path:line) with its fix (`Request::processRequest()` or a corrected argument); for status codes, which known clients judge by status; for new columns, consumers reading CSV by position (scheduled reports); for a changed format or unit, which known clients parse the value |
| high | Tracker status codes or responses; authentication sources (`token_auth` via GET or POST, session, `force_api_session`); trusted host or proxy handling; rejecting a previously working form across all methods or all tracking requests; removing, renaming or re-typing keys in an existing response format | QA: for tracker responses, what the log importer, the PHP and JS trackers' retries and tracker-proxy now do with each status, and what clients receive when QueuedTracking answers before processing; system tests across output formats and a bulk request; for host or proxy handling, an upgrade note and a test of the config that could lock admins out |

### Direct core dependency use

Code in a plugin not shipped with core (`ARCH-11`) using a library from core's `vendor/` that Matomo
does not wrap (where a wrapper exists, `ARCH-10` applies instead). A plugin that supports several Matomo versions sees each version's
library release. Not listed when the plugin uses only Matomo classes and wrappers.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | The change adds or changes direct use of an unwrapped core library | Which library and classes; why no Matomo class fits; that the use works with every library version core ships across the plugin's supported Matomo versions |

### Dependency updates

Library updates in core. "Major release" is defined in `rules/deprecation.md`. What counts as shipped is decided by the output, not by the manifest section:
devDependencies bundled into `plugins/CoreVue/polyfills/dist`
ship. Not listed when no lock file, committed `node_modules/`, `libs/` or polyfill `dist` changes, or when every changed library's group and step below says not listed.

| Group | Libraries | Patch | Minor | Major in a major release | Major otherwise |
| --- | --- | --- | --- | --- | --- |
| Shipped JS | committed `node_modules/`, JS under `libs/` and the polyfill bundle | low | medium | medium | high |
| JS test and build tooling | build, lint, type-check and test packages, the UI test harness | not listed | not listed | not listed | not listed |
| … when plugin source, plugin tests or the test harness plugins use must change to build, lint or pass | same as above | high | high | medium | high |
| PHP runtime | `require` packages of `composer.json` and PHP under `libs/` | not listed | low | medium | high |
| PHP dev | `require-dev` packages | not listed | not listed | not listed | not listed |
| … when plugin tests or the test framework plugins use must change | same as above | high | high | medium | high |
| Matomo data packages | detection and list data shipped as packages | not listed for expected data changes (added or corrected entries); medium when entries or codes are removed or renamed | as patch | as PHP runtime | as PHP runtime |

| Level | Expected tests and evidence |
| --- | --- |
| low | Shipped JS: the library's changelog checked for behaviour changes. PHP: the dependency behaviour rows (`release-review.md` step 6) |
| medium | The above; the UI and Vue tests that exercise the library; for JS, the bundle size difference; for the sanitiser library, the sanitiser tests; for data packages, the changed entries or codes and their effect on stored values and reports; for majors in a major release, the plugin changes needed |
| high | The above; CI: the suites of the plugins the CI checks out; why it cannot wait for the next major release |

## The Risk section

Its form is in `references/risk-pass.md`.
