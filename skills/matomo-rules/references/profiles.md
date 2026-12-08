# Component Profiles

A **component** is the unit that owns a changed path: Matomo core, or one plugin. Every component
gets an effective profile, built in three layers. Later layers win; anything a layer does not say
falls back to the layer before it, and ultimately to the Matomo core rules in `rules/`.

1. **Built-in defaults** — every rule in `rules/`, core's Vue style, and the PHP / Matomo version
   envelope of the checkout.
2. **Metadata** — for a plugin, `plugin.json` `require.php` and `require.matomo`. A plugin without
   `require.php` inherits the PHP minimum of the lowest Matomo version it supports.
3. **`matomo-skills` blocks in `AGENTS.md`** — the Matomo root `AGENTS.md` block applies to every
   component in the checkout; a `plugins/<Plugin>/AGENTS.md` block applies to that plugin and
   overrides the root block key by key (`risk_areas` adds up instead).

Run the resolver instead of doing this by hand:

```sh
python3 <skill-dir>/scripts/resolve_profile.py --root <matomo-or-plugin-root> --base <base-sha> --head <head-sha>
python3 <skill-dir>/scripts/resolve_profile.py --root <root> --worktree       # uncommitted and untracked changes vs HEAD
python3 <skill-dir>/scripts/resolve_profile.py --root <root> path/to/file ...  # explicit paths
python3 <skill-dir>/scripts/resolve_profile.py ... --tiers release              # only sets with release rules
```

`<skill-dir>` is this skill's directory. The output is JSON: per component, its kind, versioning,
whether core ships it, version envelope, the rule files to read, variant files, plugin-local rule
files, the files of added risk areas, and the rule IDs that are disabled with their reason. It
exits `1` with a message when a profile is invalid (unknown key, unknown variant, exclusion of a
`locked` rule), and `2` on usage errors. Treat exit `1` as a finding against the profile itself;
continue with core defaults for that component.

Exit `3` (`out_of_scope` in the output) means the root is neither a Matomo checkout nor a plugin
repository, such as a CI-tooling repository. The Matomo skills do not apply there: say so and stop,
without reviewing it against core rules.

| `kind` | Component |
| --- | --- |
| `core` | Matomo core, and any path not owned by a plugin |
| `plugin-bundled` | a plugin in core's own repository |
| `plugin-separate` | a plugin under `plugins/` in its own repository (submodule or checkout) |
| `plugin-repository` | the plugin repository given as `--root` |
| `plugin-deleted` | a removed plugin directory that was not a submodule |

`versioning` says whose version a release bumps: `own` when the plugin carries its own version
(`plugin.json` `version`, or `getInformation()['version']` in a legacy plugin class), `core` for
core, bundled plugins and a plugin in its own repository without one that core lists as its own
(TagManager), and `null` for `plugin-deleted` and when neither can be shown (uninitialised
submodule, third-party plugin without a version, no core checkout around a plugin repository): say
then that the versioning was unresolved. `DOC-05` and the `MIG-*` version marker follow it, not
`kind`.

`shipped_with_core` says whether core ships the plugin as its own: `true` for a bundled plugin and for
one core lists (`[Plugins]` in `config/global.ini.php`, `$corePluginsDisabledByDefault` in
`core/Application/Kernel/PluginList.php`), such as TagManager; `false` for any other plugin; `null`
for core and `plugin-deleted` (nothing to judge), and for a plugin repository with no core checkout
around it: treat that plugin as not shipped and say it was unresolved. `ARCH-10`..`ARCH-12` follow it.

The resolver needs only Python 3 and works both in a full Matomo checkout and in a standalone plugin
repository (root contains `plugin.json` and no `core/Version.php`).

## The `matomo-skills` block

Put it anywhere in the component's `AGENTS.md`, as a fenced block with the info string
`matomo-skills`. The content is a restricted YAML subset: top-level `key: value`, two-space nested
`key: value` maps, and `- item` lists. Comments start with `#`.

````markdown
## Agent skill profile

```matomo-skills
# PHP/Matomo envelope overrides; normally derived from plugin.json
php: ">=8.1"
matomo: ">=5.2.0,<6.0.0-b1"

# Swap a core rule set for a shipped variant (see variants/)
variants:
  vue: composition-api

# Switch off individual non-locked rules; a reason is mandatory
exclude:
  CSS-03: Plugin keeps kebab-case class names until the UI rewrite (#123)
  UI-02: Plugin wraps a jQuery library by design

# Plugin-local rules, relative to the plugin root, in rule-format.md format
rules:
  - .agents/matomo-rules.md

# Additional risk areas, relative to this AGENTS.md
risk_areas:
  - .agents/risk-areas.md
```
````

Keys:

| Key | Meaning |
| --- | --- |
| `php` | Composer-style constraint; the lower bound becomes `php_min`. |
| `matomo` | Composer-style constraint; the lower bound becomes `matomo_min`. |
| `variants` | Map of `set` → variant name. Must match a file in `variants/` with that `set` and `variant`. |
| `exclude` | Map of rule ID → reason. Locked rules cannot be excluded. |
| `rules` | List of plugin-local rule files. They may `replaces:` non-locked rules. |
| `risk_areas` | List of files of additional risk areas, relative to the `AGENTS.md` naming them. Root and plugin entries add up. |

Nothing else is accepted, so a typo fails loudly rather than silently doing nothing.

## Added risk areas

A `risk_areas` file adds areas to those of `references/risk.md`, in the same format plus a
`Signals:` line under the heading:

```markdown
### <Area>

Signals: `<glob>`, `<glob>`

<What the area covers, and when it is not listed.>

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | <trigger> | <tests and evidence> |
```

Every `###` heading in the file is an area; other text is ignored. The globs are relative to the
directory of the `AGENTS.md` naming the file (`**/` spans directories) and are evaluated like the
path signals of `RISK_SIGNALS`. An area without a `Signals:` line or a level table, and a name that
equals a core area or an area of the other layer, ignoring case, is a profile error. The resolver
lists the files as `risk_area_files`; without the `process` tier (`--tiers`) it neither checks nor
lists them.

## How the entry skills use a profile

1. Read the rule files listed for the component, filtered by the tiers the entry skill applies.
2. Skip rule IDs listed under `disabled`, and mention that they were skipped with the reason
   when they would otherwise have applied.
3. Read variant and local rule files after the core files; their rules apply in place of the IDs
   they replace.
4. Judge PHP syntax and Matomo API usage against `php_min` and `matomo_min` (`PHP-01`, `PHP-02`).
5. When a changed path's owner is unclear, treat it as core.
6. A review does not apply a profile change made in the range it reviews (`release-review.md`
   step 2).
