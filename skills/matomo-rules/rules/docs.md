---
set: docs
title: Public documentation and code docs
applies: ["**"]
---

# Public documentation and code docs

Public-facing documentation is what customers and plugin developers read: the developer changelog
(core `CHANGELOG.md`), a plugin's `CHANGELOG.md`, `README.md`, `docs/*.md` and `changes.json` (shown
on the Marketplace and in "What's new"), the API reference generated from `API.php` docblocks, and
the event reference generated from `Piwik::postEvent()` docblocks. PHPDoc templates are in
`references/api-doc-templates.md`.

### DOC-01 · Plugin-facing changes are in the developer changelog
`release` `major`

In core, a new, changed, deprecated or removed public API, event, config key, JS tracker behaviour,
or any breaking change gets an entry in `CHANGELOG.md` under the upcoming version's section
("Breaking Changes", "New APIs", "Deprecations", ...), written for plugin developers: what changed,
who is affected, what to do.

Public API means plugin-facing: a class, method or property tagged `@api`, the DI entry of an `@api`
class or interface, an HTTP API method
(`API.php`), an event, a config key, or the JS tracker. A `public` PHP method of an untagged class
(a `Model`, a `Dao`, a controller helper) is internal, and so is a controller action or endpoint
reached only from the plugin's own templates and scripts: changing them needs no entry unless it
breaks one of the plugin-facing surfaces above.

### DOC-02 · API docblocks state the real public contract
`release` `major`

Every public, non-`@ignore` method in `API.php` has a docblock that matches the code: a summary, every
`@param` in signature order with a description, and a specific `@return` (with a description unless
`void`). Types are request-facing and derived from code, never copied from the old docblock: a
parameter forwarded unchanged (to `Archive::build()`, `Site::getIdSitesFromIdSitesString()`)
documents that helper's accepted contract, and parser-only forms such as `["all"]` are not
advertised. A docblock rewrite keeps `@deprecated`, `@internal`, `@unsanitized`, `@ignore` and
`@hide*`; a deliberate tag change is judged by `DEP-01`, `SEC-01` or `SEC-06`.

Check: `git diff <range> -- '*.php' | grep -nE '^-.*@(internal|unsanitized|ignore|hide|deprecated)'`

### DOC-03 · Posted events are documented
`release` `major`

A new `Piwik::postEvent()` has a docblock above it: what the event is for, each parameter (and
whether it is by reference), and a short example. Core-only events are `@internal`. Changing an
event updates its docblock.

### DOC-04 · User-visible changes update user docs
`release` `minor`

When behaviour, settings or requirements users see change, update the component's `README.md`,
`docs/faq.md` / `docs/index.md` or in-app help text in the same change, or state why not.

### DOC-05 · Separately versioned plugins record the release
`release` `minor`

For a plugin that carries its own version (resolver `versioning: own`): bump that version
(`plugin.json`, or `getInformation()['version']` in a legacy plugin class; core throws if both
exist) and add a `CHANGELOG.md` entry. If an unreleased version is already pending (version ahead
of the newest release tag, selected as in `rules/deprecation.md`, and a changelog entry exists), append to that entry instead; with no
tags, or tags that do not track the version series and no `CHANGELOG.md`, bump per change and say
the release state was unresolved.

A plugin with `versioning: core` (`references/profiles.md`) never gets a version of its own, even
in its own repository (TagManager), since its update files are keyed on core
versions. If it keeps a `CHANGELOG.md`, add the entry to its unreleased top entry (one without a
release date); when every entry is dated, start a new top entry and say its version label needs
confirming.

### DOC-06 · Internal docblocks are minimal and correct
`quality` `minor`

Outside public API methods (including `@ignore` API methods), add PHPDoc only when native types are
missing or too broad, and keep it type-only: no summary unless it says what the signature cannot, no
`@throws` (remove existing ones in a docblock you update), no description on `@return void`. Fix
incorrect docblocks wherever touched and remove redundant ones; keep `@deprecated`, `@internal` and
similar tags. Canonical scalar names (`bool`, `int`); continuation lines align with the description;
do not align tags into columns or reformat untouched docblocks.

Check: `git diff <range> -- '*.php' | grep -nE '^\+.*@throws'`

### DOC-07 · Comments explain why, briefly
`quality` `minor`

Applies to non-docblock comments (`//`, `#`, `/* */`, `{# #}`) a change adds or edits in PHP, JS, Vue,
Twig or Less; leave other comments alone unless they are wrong. Follow the file's precedent; where it
is silent, match the codebase: about 70% of comment blocks in core and plugins are one line, nearly 90%
at most two, and four or more lines is the rare 5%. A comment carries what code cannot say — why this
approach, what a workaround works around and when it can go, units, encoding, ordering, invariants.
Do not narrate code, repeat the docblock, record change history, explain a name that should be
renamed, or use comments as section headings (a method needing them should be split).

### DOC-08 · Public API docblock form
`quality` `minor`

A public API summary is at most two sentences; keep an existing accurate one. `@param` constraints
and examples appear only when derived from the code; `@return` never carries examples. The `API.php`
class keeps, or gains, a short summary of what the API exposes, without a forced opening phrase.

### DOC-09 · Docblock types come from code
`quality` `minor`

Native type hints are authoritative. Without one, derive the type from how the value is validated,
normalised, forwarded or returned — never from the old docblock. Array shapes and `@phpstan-param` /
`@phpstan-return` appear only when the structure is stable and matters to callers.

### DOC-10 · Plugin-facing code is tagged `@api`
`quality` `major`

Code meant for plugins is tagged `@api`: base classes plugins extend and their overridable methods,
services plugins call, objects passed to plugins. Tag the class when its whole public surface is meant
for plugins, otherwise tag the methods; a protected member meant for plugin subclasses gets its own
`@api`; mark public members of an `@api` class that plugins must not use `@internal`. An `@api`
interface plugins only use as a type says in its docblock that it is not meant to be implemented by
plugins. A static accessor of an injectable service (`getInstance()`) is not tagged `@api`; the
service's docblock points plugins to constructor injection, or to `StaticContainer::get()` where
injection is not available. Code not meant for plugins is not tagged. Tagging new or existing code adds the
`DOC-01` entry. Tag code when it becomes meant for plugins, with the first use or the change
that opens it to them; code nothing outside its component uses yet (a dormant bundled plugin) is not
tagged in advance.

### DOC-11 · Big user-facing changes get a "What's new" entry
`release` `minor`

A big, meaningful change customers should be aware of (a feature users will want to discover, or a
change they have to act on) adds an entry to the owning plugin's `changes.json`: `title`,
`description` and `version` (core ignores an entry without one of them), and optionally `link_name`
with `link` (stored only together). The file is newest first, so add the entry at the top. Small
features, fixes, internal changes and small adjustments get none. Only plugins have a `changes.json`
(`Plugin::getChanges()`); when it is unclear whether a change is big enough, or which plugin's file
a change outside any plugin goes in, the user decides.
