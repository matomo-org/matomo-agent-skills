---
set: architecture
title: Plugin architecture
applies: ["**/*.php"]
---

# Plugin architecture

Structure and boundaries. Apply to core and plugin PHP alike; "plugin" below includes core plugins.

### ARCH-01 · Event names and handler signatures match the hook
`release` `major`

Events are registered in `registerEvents()`. Hook names are case-sensitive and must match the posted
name exactly — a typo is a silent no-op. Handlers keep by-reference parameters by reference.
`before`/`after` ordering only when ordering matters.

Check: `rg "registerEvents|Piwik::postEvent\('" plugins/<Plugin>/`

### ARCH-02 · Configuration uses the settings system
`release` `major`

Plugin configuration uses `SystemSettings`, `UserSettings` or `MeasurableSettings` (or `Config` for
INI-level options), not ad-hoc option rows or files. Settings that affect tracking or privacy have a
safe default for existing installations.

### ARCH-03 · Layers keep their responsibility
`quality` `major`

Controllers render and orchestrate the request; API classes expose operations; Models own
plugin-local database access; Archivers / RecordBuilders aggregate and persist report data; Report
classes carry report metadata. No archiving in controllers or API, no rendering in models or
archivers, no DB access in controllers.

Check: `rg -n 'Db::|->query\(|->fetch' plugins/<Plugin>/Controller.php plugins/<Plugin>/API.php`

### ARCH-04 · Reuse before writing
`quality` `major`

Check for an existing helper first: `Request`, `Piwik::translate()`, `Common::prefixTable()`,
`Segment->getHash()`, `Url`, `Date`/`Period` factories, `Site`, `Piwik\Cache`, `Matomo.helper` and
the CoreHome / CorePluginsAdmin Vue components. Do not re-implement redirect, URL, translation,
segment-hash, date or table-prefix logic locally.

Check: `git diff <range> -- '*.php' ':!**/tests/**' | grep -nE "^\+.*['\"](matomo|piwik)_(log_|option|site|user|archive_)"`

### ARCH-05 · Cross-plugin integration goes through public surfaces
`quality` `major`

Integrate with another plugin through its API, events, DI services or shared packages, not by
instantiating its internal classes. Guard optional integrations with
`Plugin\Manager::getInstance()->isPluginActivated()`.

Check: `rg -n '^use Piwik\\Plugins\\' plugins/<Plugin>/ | rg -v 'Plugins\\<Plugin>\\'`

### ARCH-06 · Services come from DI
`quality` `minor`

Services are obtained through constructor injection or `StaticContainer::get()` where the
surrounding code does so, not by `new`-ing shared services or adding new singletons. Configure
service wiring in the plugin's `config/config.php`.

### ARCH-07 · Standard plugin layout
`quality` `minor`

Follow the standard layout (`API.php`, `Controller.php`, `Model.php`, `Archiver.php`,
`RecordBuilders/`, `Reports/`, `Columns/`, `Widgets/`, `Updates/`, `lang/en.json`, `templates/`,
`vue/src/index.ts`, `plugin.json`). A new top-level file or folder needs a clear reason.

### ARCH-08 · Dimension and report conventions
`quality` `minor`

Dimensions extend `VisitDimension`, `ActionDimension` or `ConversionDimension` according to their
tracking context. Reports map cleanly to the data they expose and keep metadata in the Report class.

### ARCH-09 · JSON controller actions declare it
`quality` `minor`

A controller action that returns JSON carries `#[\Piwik\Http\JsonResponse]`, returns the encoded
string, and does not send the `Content-Type` header, echo or exit itself; an overriding action
re-declares the attribute. The PHPStan rules in `tests/PHPUnit/PHPStan/rules.neon` enforce this.

### ARCH-10 · Plugins use Matomo's wrappers for core libraries
`quality` `major`

A plugin not shipped with core (`ARCH-11`) uses Matomo's wrapper where one covers the library:
`Piwik\Log\LoggerInterface` (Monolog, `psr/log`), `StaticContainer` (PHP-DI), `ConsoleCommand`
(Symfony Console, including the input and output types it exposes), `Piwik\View` (Twig),
`DeviceDetectorFactory`, `Piwik\Http`. Parts no wrapper covers are a risk, not a finding
(`references/risk.md`).

Check: `git diff <range> -- '*.php' ':(exclude,glob)**/tests/**' | grep -nE '^\+\s*use (Monolog|Psr\\Log|DI|Symfony\\Component\\Console|Twig|DeviceDetector)\\'`

### ARCH-11 · Plugins not shipped with core use only `@api` core code
`quality` `major`

A plugin not shipped with core (resolver `shipped_with_core` `false`, or `null` for a plugin
repository; `references/profiles.md`) uses only core code tagged `@api` and the other plugin-facing
surfaces (`deprecation.md`). Core code here is `Piwik\` outside `Piwik\Plugins\`; another plugin's
classes, shipped with core or not, are `ARCH-05`'s. Using untagged core code is a finding: tag it in
core (`DOC-10`), or use another `@api` path or rebuild it in the plugin. Plugins shipped with core
change together with it and may use any core code, as does code in a repository that vendors the
core it is pinned to (resolver `host` and `plugin-host`); tests may use core's test framework.

Check (not with `shipped_with_core: true`, not for core): `git diff <range> -- '*.php' ':(exclude,glob)**/tests/**' | grep -nE '^\+(\s*use Piwik\\|.*[^A-Za-z0-9_\\]\\Piwik\\)' | grep -v 'Piwik\\Plugins\\'`

### ARCH-12 · Plugins and host code scope their composer dependencies
`quality` `major`

A plugin not shipped with core (`ARCH-11`), or code in a repository that vendors the core it is
pinned to (resolver `host` and `plugin-host`), that ships composer dependencies scopes them with
matomo-scoper (committed `scoper.inc.php`, classes under a prefix of its own, such as
`Matomo\Dependencies\<Plugin>\`), so they cannot collide with core's, another plugin's or a host
application's versions. Polyfills and other
packages that only define guarded global functions are exempt; `require-dev` packages are not shipped.
A package the plugin already ships unscoped is not a finding when the change only updates it; a
package the change adds is.

Check (not with `shipped_with_core: true` except for `host` and `plugin-host`, not for core; per
component, `<root>` its resolver `root`): `git diff <range> -- '<root>/composer.lock' | grep -nE '^[-+] {12}"name": '`
