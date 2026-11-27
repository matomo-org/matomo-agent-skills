---
set: php
title: PHP
applies: ["**/*.php"]
---

# PHP

`php_min` and `matomo_min` come from the component profile (`references/profiles.md`): Matomo core's
`composer.json` for core and bundled plugins, `plugin.json` `require` for other plugins.

### PHP-01 · Code runs on the component's minimum PHP
`release` `blocking`

Syntax and native functions stay within `php_min`, or the code fatals on supported installations.
Typical traps: typed properties and arrow functions (7.4); union types, `match`, nullsafe `?->`,
named arguments, `str_contains`/`str_starts_with` without a polyfill (8.0); enums, `readonly`
properties, `never`, first-class callables, `new` in initialisers (8.1); `readonly` classes, DNF
types (8.2); typed class constants, `#[\Override]` (8.3); property hooks, asymmetric visibility
(8.4). Code must also not rely on behaviour removed in newer PHP versions Matomo supports.

### PHP-02 · Core APIs exist in the lowest supported Matomo version
`release` `blocking`

A plugin only calls core classes, methods, events and Vue exports that exist in `matomo_min`. When
it needs something newer, raise `require.matomo` in `plugin.json` in the same change (a release
decision to state explicitly) or guard the call.

### PHP-03 · Errors are not swallowed
`release` `major`

Do not catch broad exceptions and continue silently. Catch the specific exception, log with context
(no secrets, `SEC-09`) and surface a translated message where a user sees it. A failure path must not
report success.

### PHP-04 · No new static-analysis debt
`quality` `major`

Touched code is PHPCS clean against the component's standard (root `phpcs.xml`, or
`plugins/<Plugin>/phpcs.xml` when present) and adds no PHPStan errors. No new `phpstan-baseline.neon`
entries without maintainer approval; removing entries for fixed issues is welcome. Suppressions
(`phpcs:ignore`, `@phpstan-ignore`) are line-targeted and carry a reason.

Check: `git diff <range> | grep -nE '^\+.*(phpcs:ignore|phpcs:disable|@phpstan-ignore|@psalm-suppress)'`

Check: `git diff --name-only <range> | grep -E 'phpstan-baseline\.neon$'`

### PHP-05 · Native types first
`quality` `minor`

New and changed signatures use native parameter, return and property types as far as `php_min` allows.
PHPDoc types only where native types cannot express the contract (see `DOC-06`). Exceptions: an
override or a redeclared property keeps exactly the parent's native types, and narrower types go into
PHPDoc; on an `@api` member plugins may override or redeclare, `DEP-02` decides.

### PHP-06 · Modern request access in new code
`quality` `minor`

New code reads request values through `Request::fromRequest()` / `fromGet()` / `fromPost()`, not
`Common::getRequestVar()`. Existing `getRequestVar()` calls that are touched pass an explicit type.

### PHP-07 · Follow the file's local conventions
`quality` `minor`

`declare(strict_types=1)` is used in a minority of Matomo files: follow the file (and for new files,
the neighbouring files); add or remove it only in a change made for that purpose (`DEV-02`). The same applies to import style, `final`
usage and property promotion.

### PHP-08 · Loosely typed values are converted where they are read
`release` `major`

Values from config (including environment overrides), options, DB rows, cache entries and event
payloads have no reliable type: INI numbers usually arrive as int but overrides and the environment
give strings, PDO returns strings and `NULL`, payloads carry whatever the poster passed. Convert or
validate them where they are read — `(int)`, `(bool)`, `(string)`, a range or allow-list check, an
explicit `null` default — before they reach a native parameter, property or return type, a strict
comparison (`===`, `in_array(..., true)`, `match`), or arithmetic. A value used only as a string
needs no conversion. Existing reads are not findings unless the change adds a typed or strict use.
This rule owns such a defect even when its consequence is a security or privacy one; the floor
(`references/severity.md`) sets its severity.

Check: `git diff <range> -- '*.php' ':!**/tests/**' ':!tests/**' | grep -nE '^\+.*(Config::getInstance\(\)->|->(General|Tracker|Debug|database|mail)\[|(General|Tracker)Config::getConfigValue\(|Option::get\(|(->|::)fetch(One|Row|All|Assoc)?\(|getenv\(|\$_ENV)'`

### PHP-09 · User-caused errors answer with 4xx
`release` `major`

A new or changed `throw` that a request can trigger through its input, target or permissions, in an
API method, controller action, tracking code or code they call, leaves the request as an exception
implementing `Piwik\Http\HttpCodeException` (core's or the component's own) whose code matches the
cause: 400 for invalid input, 404 for a missing entity, 403 for missing permission or a disabled
feature or setting. A sibling's plain exception is no precedent (`DEV-03`); untouched throws are not
findings. Not covered: failures no request can cause, console commands and updates.

Check: `git diff <range> -- '*.php' ':!**/tests/**' ':!tests/**' ':!**/Commands/**' ':!**/Updates/**' | grep -nE '^\+.*new \\?(Exception|InvalidArgumentException|RuntimeException)\('`
