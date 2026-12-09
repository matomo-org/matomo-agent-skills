---
set: deprecation
title: Compatibility and deprecation
applies: ["**/*.php", "**/*.vue", "vue/src/**", "**/*.ts", "config/**", "composer.json", "composer.lock", "js/**"]
---

# Compatibility and deprecation

Matomo has a large plugin ecosystem. **Public surface** is:

- classes, methods, properties and constants tagged `@api`, except members marked `@internal` or
  `@ignore`; a class's tag covers its public members, a protected member counts only with its own
  `@api`;
- the DI entries of `@api` classes and interfaces, which plugins may resolve, replace or decorate as
  their docblocks describe;
- HTTP API methods and their parameters and return shapes, posted events and their parameters, config
  and option keys, segment/metric/dimension names, database schemas (especially `log_*`), the
  JavaScript tracker and HTTP tracking API, and exported Vue components, props and helpers.

Untagged code is internal and may change; plugins that rely on it break the rules (`ARCH-11`).

A **major release** target is a branch whose `core/Version.php` `VERSION` is `X.0.0` or a pre-release
of it (`X.0.0-alpha`, `-bN`, `-rcN`); a component with `versioning: core` takes the target of the core
branch named like its own target branch (in core's repository, the branch itself). For a plugin with
`versioning: own`, it is a change that raises the major part of the plugin's `version` in
`plugin.json`. Outside a major release only backward-compatible changes are allowed.

`DEP-02` and `DEP-03` judge released surface only. Surface is released when it exists at the
component's newest release tag of the review base's major version, not merely in the review base:
a base on a stacked or unmerged branch can hold surface no release has shipped. Published betas
and release candidates count as releases; nightly `-alpha.<timestamp>` tags do not. Surface absent
from that tag is new: `DEP-02` and `DEP-03` do not apply to it (`DEP-01` still does). A member added
to a released `@api` interface or class is judged on the released type, so `DEP-02`'s not-additive
list applies. Fetch tags
first. With no tag of that major yet, use the newest release tag of the previous major; with no
usable tags (shallow clone, untagged repository), compare against the target dev branch and say the
release state was unresolved.

Check (from the component root; `<major>` is the major version of `core/Version.php` or `plugin.json` at the review base, or the major before it when nothing matches): `git -c versionsort.suffix=-b -c versionsort.suffix=-rc tag --sort=-v:refname | grep -m1 -E '^<major>\.[0-9]+\.[0-9]+(-(b|rc)[0-9]+)?$'`, then `git show <tag>:<path> | grep -n '<name>'`

A component with `versioning: core` (`references/profiles.md`) uses core's tags. In its own
repository, read it at the commit core pins at that tag:
`git -C <core> rev-parse <tag>:plugins/<Plugin>`, then `git show <commit>:<path>`.

### DEP-01 · Public surface is not removed or renamed without a deprecation path
`release` `blocking`

Removing or renaming public surface requires it to have been deprecated in an earlier release, and
removal happens only in a major release. Outside a major release, keep the old name working (wrapper
method, alias event, config fallback, segment alias) and deprecate it. Removing `@api`, adding
`@internal` or `@ignore` to an `@api` member, and adding `@ignore` or `@hideExceptForSuperUser` to an
existing `API.php` method remove public surface.

Check: `git diff <range> -- '*config/*.php' | grep -nE '^-.*=>'`

Check: `git diff <range> -- ':!*tests/*' | grep -nE '^-\s*((final|abstract|static|readonly)\s+)*(public|protected)\b'`

Check: `git diff <range> -- '*.php' ':!*tests/*' | grep -nE '^-\s*/?\*+\s*@api\b|^\+\s*/?\*+\s*@(internal|ignore|hideExceptForSuperUser)\b'`

Check: `git diff --name-only --diff-filter=DR <range> -- '*.php' ':!*tests/*'`

### DEP-02 · Released signatures and behaviour stay compatible
`release` `blocking`

Outside a major release, changing a released public method's parameter order, meaning, types,
defaults or return shape breaks callers. Additive changes only: new optional trailing parameters, new
methods, new optional return keys. These are not additive: a method added to an `@api` interface,
unless the released interface's docblock says it is not meant to be implemented by plugins; an
abstract method added to an `@api` class; core no longer resolving an `@api` service through its DI
entry; and — on an `@api` method or property plugins may override or redeclare — a new parameter, a
new native return type or a new native property type, because every overriding plugin class then
fails to load. A new native parameter type does not break overrides; it
can break callers that pass other types. Rejecting a value the documented contract never accepted is
not a change of meaning (`API-02`).

### DEP-03 · Event contracts are additive only
`release` `blocking`

A released event's parameters are a contract. Only a new trailing parameter is allowed; reordering,
removing, repurposing, or changing by-reference behaviour is breaking. Renames fire both events
during the transition.

Check: `git diff <range> | grep -nE '^[-+].*Piwik::postEvent\('`

### DEP-04 · Config key renames read both keys
`release` `blocking`

A renamed config or option key is read from the new key first and the old key as fallback during the
transition, so existing installations keep their configuration.

Check: `git diff <range> | grep -nE '^[-+].*(Config::getInstance\(\)|GeneralConfig::getConfigValue|Option::get)\('`

### DEP-05 · Deprecations are complete
`release` `minor`

`@deprecated` states since which version, what replaces it, and when removal is planned, and the old
path delegates to the new one. `@deprecated` is Matomo's norm; add a runtime notice
(`trigger_error($message, E_USER_DEPRECATED)`) only when the old path changes behaviour. The
developer changelog records it (`DOC-01`).

Check: `git diff <range> | grep -nE '^[-+].*(@deprecated|E_USER_DEPRECATED)'`

### DEP-06 · Do not expand use of deprecated APIs
`quality` `minor`

New code does not call already-deprecated methods, events or helpers when the replacement exists in
`matomo_min`.
