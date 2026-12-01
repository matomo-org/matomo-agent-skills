---
set: migrations
title: Updates and schema migrations
applies: ["Updates/**", "core/Updates/**", "plugin.json", "core/Version.php", "core/Db/Schema/**", "**/Dao/**", "**/Model.php", "**/Tracker/LogTable/**", "**/Columns/**"]
---

# Updates and schema migrations

Core updates live in `core/Updates/<version>.php`, plugin updates in
`plugins/<Plugin>/Updates/<version>.php`. The version marker is `core/Version.php` for components
with resolver `versioning: core` (`references/profiles.md`), and `plugin.json` `version`
(legacy: the plugin class `getInformation()['version']`) for separately versioned plugins
(`versioning: own`). Commands are in `references/tooling.md`.

### MIG-01 · A new update file ships with its version marker
`release` `blocking`

Adding an update file bumps the matching marker to at least that version in the same change,
otherwise the updater silently skips it. Update file version and marker agree.

Check: `git diff --name-only <range> | grep -E '(Updates/.*\.php|plugin\.json|core/Version\.php)$'`

### MIG-02 · Existing installations get the schema
`release` `blocking`

A table or column that existing installations need is created by an update, not only by
`install()` / plugin activation. Fresh install and upgrade converge on the same schema: a core table
change also updates `core/Db/Schema/Mysql.php` (`getTablesCreateSql()`), a plugin table change also
updates its install code.

### MIG-03 · Shipped update files are immutable
`release` `blocking`

An update file that exists on the target dev branch is not changed semantically (operations, SQL,
data written, preconditions, order). Fix behaviour with a new update file. Non-semantic edits
(style, comments, equivalent refactors) are fine; a file added on the current branch only is still
editable. The only other exception is an explicit maintainer request, noted in the PR.

Check: `git show <base>:<path-to-update-file>`

### MIG-04 · Updates are idempotent and previewable
`release` `major`

Steps are declared in `getMigrations()` and executed via
`$updater->executeMigrations(__FILE__, $this->getMigrations($updater))`. Prefer the migration factory (`Piwik\Updater\Migration\Factory`, usually imported as `MigrationFactory`)
operations (`db`, `plugin`, `config`) and `boundSql()` over raw SQL; ignore only narrowly scoped,
known-benign DB error codes. Re-running an update is harmless.

### MIG-05 · High-impact steps are conditional and chunked
`release` `major`

Archive invalidation, large data rewrites and expensive resets are only added when a pre-check shows
they are needed; `getMigrations()` returns `[]` when there is nothing to do. Large rewrites are
chunked. Data is preconditioned before a restrictive schema change (e.g. `NOT NULL`, unique key).

### MIG-06 · `log_*` schema changes are major updates
`release` `major`

Adding, changing or dropping columns, indexes, column types, charset or collation on `log_*` tables
overrides `static isMajorUpdate()` to return `true` and states the expected impact. Prefer designs
that avoid `log_*` schema changes altogether.

### MIG-07 · Admin-facing migration steps are executable
`release` `minor`

`Piwik\Updater\Migration\Custom::__toString()` and migration hints are copy-pasteable CLI commands (full
`./console ...` form, one per affected site where relevant), never prose. Callback behaviour and the
command stay equivalent. Use an existing console command where one covers the step; otherwise add a
dedicated command.

### MIG-08 · Updates live with the owner of the schema
`quality` `major`

Core schema → `core/Updates`; plugin schema → that plugin's `Updates`. For plugins developed in
their own repository (see `.gitmodules` and `corePluginsThatAreIndependent` in
`tests/PHPUnit/Integration/ReleaseCheckListTest.php`) the update belongs to the plugin.

### MIG-09 · No stray version bumps in core
`release` `major`

`core/Version.php` changes only when a core update file needs it or the change is a release: a bare
bump sends every installation through the updater with nothing to run. Separately versioned plugins
follow `DOC-05` instead.

### MIG-10 · Changes survive either deploy order
`release` `major`

Code and schema reach an installation in two steps: the files are deployed, then the update runs.
The change works in the window between them, in both directions:

- **New code before its update has run.** While an update is pending (`MIG-01`) the UI redirects
  to the updater and API requests fail with a 503, so this window covers only code that runs
  ungated: tracking requests, console commands, and what every request runs before the updater
  (plugin loading, authentication, session, option and config reads). That code tolerates the
  absence of a table, column, index, option or config key an update adds instead of failing or
  dropping data. A column core adds from a log dimension's `$columnType` (`core/Columns/Updater.php`) is exempt in this window: that tracking fails until the update has run is core's to fix.
- **Previous release after the update has run.** A multi-server or rolling deploy leaves the
  previous release running against the new schema. Outside a major release (`deprecation.md`),
  updates are additive:
  they add tables, columns, indexes and options, and do not drop, rename, retype or make
  restrictive (`NOT NULL`, unique key) anything the previous release reads or writes. A major
  release may (`MIG-05`, `MIG-06`, `DEP-01`).

Outside a major release, stage a destructive change across releases: add the new structure, backfill
it, switch the code to it, and remove the old structure in a later release that no longer has to run
beside the code that used it. When a change cannot work in both windows, the PR states the deploy
order it needs and why. That statement is for whoever deploys it and does not lower the finding
(`references/severity.md`): a violation that loses tracking data meets a `blocking` floor, and so
does, outside a major release, an update that drops, renames, retypes or restricts what a released
version or a plugin reads or writes (database schemas are public surface, `DEP-01`), whatever the
failing code does with the error; additive changes do not. Accepting it is the merger's decision.

### MIG-11 · `log_*` columns are sized to what they hold
`release` `major`

A column added to or changed in a `log_*` table uses the smallest type that fits the values it really
holds: the smallest integer type for the range, `VARCHAR` with a length derived from the real maximum,
`TEXT` or `BLOB` only when values can exceed that, `NULL` instead of a filler default where the value
is often absent. Every byte is multiplied by billions of rows on large instances, and the row size
counts against MySQL's limit.

### MIG-12 · Store the fewest columns that carry the feature
`quality` `major`

A change adds only the stored columns the feature cannot do without, and retrieves the rest on
demand. A value that can be computed from existing data when it is read, at a cost that read can
bear, is computed then and not stored. A new column states why its value cannot be derived, or
which read it spares (a dimension stored at tracking time so that archiving needs no join). On
`log_*` tables, `MIG-06` and `MIG-11` apply as well.
