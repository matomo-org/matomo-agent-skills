# Component Profiles

A **component** is the unit that owns a changed path: Matomo core, one plugin, or the host
repository (see "Host repositories"). Every component gets an effective profile, built in three
layers. Later layers win; anything a layer does not say falls back to the layer before it, and
ultimately to the Matomo core rules in `rules/`.

1. **Built-in defaults** — every rule in `rules/`, core's Vue style, and the PHP / Matomo version
   envelope of the checkout (in a host repository, of the vendored core).
2. **Metadata** — for a plugin, `plugin.json` `require.php` and `require.matomo`. A plugin without
   `require.php` inherits the PHP minimum of the lowest Matomo version it supports.
3. **`matomo-skills` blocks in `AGENTS.md`** — the root `AGENTS.md` block (the Matomo checkout's, or
   the host repository's) applies to every component in the repository; a
   `plugins/<Plugin>/AGENTS.md` block applies to that plugin and overrides the root block key by key
   (`risk_areas` adds up instead; `companion_skills` merges per skill name).

Run the resolver instead of doing this by hand:

```sh
python3 <skill-dir>/scripts/resolve_profile.py --root <matomo-plugin-or-host-root> --base <base-sha> --head <head-sha>
python3 <skill-dir>/scripts/resolve_profile.py --root <root> --worktree       # uncommitted and untracked changes vs HEAD
python3 <skill-dir>/scripts/resolve_profile.py --root <root> path/to/file ...  # explicit paths
python3 <skill-dir>/scripts/resolve_profile.py ... --tiers release              # only sets with release rules
```

`<skill-dir>` is this skill's directory. The output is JSON: per component, its kind, versioning,
whether core ships it, version envelope, the rule files to read, variant files, plugin-local rule
files, the files of added risk areas, the rule IDs that are disabled with their reason, and its
`companion_skills` and `companion_evidence_dirs`. The top-level `installed_companion_skills` lists the companion skills installed
beside this skill (`references/companion-skills.md`). It exits `1` with a message when a profile is invalid (unknown key, unknown variant, exclusion of a
`locked` rule), and `2` on usage errors. Treat exit `1` as a finding against the profile itself;
continue with core defaults for that component.

Exit `3` (`out_of_scope` in the output, the reason) means the root is neither a Matomo checkout, a
plugin repository nor a host repository, such as a CI-tooling repository that checks Matomo out in a
subdirectory, or it is a host repository with more than one vendored core (the reason names them).
The Matomo skills do not apply there: say so and stop, without reviewing it against core rules.

The output's top-level `layout` is `core` (Matomo checkout), `plugin` (plugin repository) or `host`;
`core_dir` is the vendored core's directory relative to `root` in a host repository, else `null`.
`matomo_root` is the absolute path of the Matomo core: the checkout, the one around a plugin
repository (else `null`), or the vendored core.

| `kind` | Component |
| --- | --- |
| `core` | Matomo core, and any path not owned by a plugin (in a host repository: under the core dir) |
| `plugin-bundled` | a plugin in core's own repository |
| `plugin-separate` | a plugin under `plugins/` in its own repository (submodule or checkout) |
| `plugin-repository` | the plugin repository given as `--root` |
| `plugin-deleted` | a removed plugin directory that was not a submodule |
| `host` | a host repository: every path not under the core dir or `plugins/<Name>/` |
| `plugin-host` | a Matomo plugin under a host repository's `plugins/<Name>/`, outside the vendored core |

`versioning` says whose version a release bumps: `own` when the plugin carries its own version
(`plugin.json` `version`, or `getInformation()['version']` in a legacy plugin class), `core` for
core, bundled plugins and a plugin in its own repository without one that core lists as its own
(TagManager), and `null` for `plugin-deleted` and when neither can be shown (uninitialised
submodule, third-party plugin without a version, no core checkout around a plugin repository), and
for `host` and `plugin-host`: say then that the versioning was unresolved. `DOC-05` and the `MIG-*`
version marker follow it, not `kind`.

`shipped_with_core` says whether the component ships with the core it runs on and changes together
with it: `true` for a bundled plugin and for one core lists (`[Plugins]` in `config/global.ini.php`,
`$corePluginsDisabledByDefault` in `core/Application/Kernel/PluginList.php`), such as TagManager, and
for `host` and `plugin-host`, which ship with the vendored core they are pinned to; `false` for any
other plugin; `null` for core and `plugin-deleted` (nothing to judge), and for a plugin repository
with no core checkout around it: treat that plugin as not shipped and say it was unresolved.
`ARCH-10` and `ARCH-11` follow it. `ARCH-12` follows it too, but also covers `host` and
`plugin-host`.

The resolver needs only Python 3 and works in a full Matomo checkout, in a standalone plugin
repository (root contains `plugin.json` and no `core/Version.php`) and in a host repository.

## Host repositories

A host repository vendors Matomo core as files tracked in its own repository, in one immediate
subdirectory, the core dir (Matomo for WordPress: `app/`). The root qualifies when it has no
`core/Version.php` and no `plugin.json`, is its repository's top level, and exactly one immediate
subdirectory `<d>` has a tracked `<d>/core/Version.php`. An untracked checkout, a nested repository
or a submodule in `<d>` does not count. A `--root` below the host's top level, in the host
repository and holding files it tracks (`<d>`, `<d>/plugins/<Name>` with or without `plugin.json`,
`plugins/<Name>`, any other directory), resolves from the host repository's top level, which the
output reports as `root`; explicit paths stay relative to `--root` as given, and `--worktree` and
`--base` diff the whole host repository. A plugin directory that is its own repository (a nested
clone or a submodule), or one the host does not track (an ignored `<d>/plugins/<Name>`), resolves
as a plugin repository. Under `<d>` such a plugin is not host code: neither script reads a root
block for it, neither the host root's nor the vendored core's.

- `host` — root `.`. `php_min` from the host's `composer.json` `require.php`, else the vendored
  core's; `matomo_min` is the vendored core's version.
- `core` — root `<d>`; its `files` are relative to `<d>`. The core's plugins under
  `<d>/plugins/<Name>` are classified as in a checkout (tracked: `plugin-bundled`).
- `plugin-host` — root `plugins/<Name>`. Envelope from its `plugin.json` `require`, else the host's
  PHP minimum and the vendored core's version. Its own `plugins/<Name>/AGENTS.md` block applies.

The root block is the host root's `AGENTS.md` and applies to every component. The vendored
`<d>/AGENTS.md` is not read: it is upstream's copy, replaced on each core update.

`inventory.py` accepts the same roots. Its rows and findings cite repository paths
(`app/core/...`), not paths relative to the core dir.

## The `matomo-skills` block

Put it anywhere in the component's `AGENTS.md`, as a fenced block with the info string
`matomo-skills`. The content is a restricted YAML subset: top-level `key: value`, two-space nested
`key: value` maps, and `- item` lists. A line whose first non-blank character is `#` is a comment.
A trailing comment starts at a `#` that follows whitespace and is followed by whitespace or the end
of the line, outside quotes: `value  # note` and `value #` give `value`, while `see #123` and
`#123 legacy` stay as written. A value may be quoted; in single quotes `''` is one `'`.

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

# Local rules, relative to this AGENTS.md, in rule-format.md format
rules:
  - .agents/matomo-rules.md

# Additional risk areas, relative to this AGENTS.md
risk_areas:
  - .agents/risk-areas.md

# Companion skills, by bare name: required, or excluded from selection
companion_skills:
  some-framework-skill: require
  some-environment-skill: exclude
```
````

Keys:

| Key | Meaning |
| --- | --- |
| `php` | Composer-style constraint; the lower bound becomes `php_min`. |
| `matomo` | Composer-style constraint; the lower bound becomes `matomo_min`. |
| `variants` | Map of `set` → variant name. Must match a file in `variants/` with that `set` and `variant`. |
| `exclude` | Map of rule ID → reason. Locked rules cannot be excluded. |
| `rules` | List of local rule files, relative to the `AGENTS.md` naming them. They may `replaces:` non-locked rules. |
| `risk_areas` | List of files of additional risk areas, relative to the `AGENTS.md` naming them. Root and plugin entries add up. |
| `companion_skills` | Map of bare skill name → `require` or `exclude` (`references/companion-skills.md`). A plugin's entry for a skill replaces the root's entry for it; the root's other entries still apply. An entry with a `<set>:` prefix, another value, or a Matomo skill's name is an error; the other entries still apply. |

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

## Companion skills

Each component's `companion_skills` is
`{"required": [...], "excluded": [...], "missing": [...], "invalid": [...]}`: the skill names the
merged `companion_skills` maps require and exclude, sorted, the required ones that are not
installed, and the names of the entries that are invalid (each also a profile error, exit `1`;
a component block's valid entry for the name replaces a root block's invalid one). A name matches an installed skill by its frontmatter `name` or its
directory name. A missing skill is not a profile error (exit `0`): the entry skills report it as a
gap (`references/companion-skills.md`, "Gaps"). Its `companion_evidence_dirs` lists, sorted, the
absolute directories (the directory of each `skill_file`, symlinks not resolved) of the installed
companion skills its `excluded` does not name, by either name: the component's companion evidence.
Both keys are resolved and reported with every `--tiers`.

## How the entry skills use a profile

1. Read the rule files listed for the component, filtered by the tiers the entry skill applies.
2. Skip rule IDs listed under `disabled`, and mention that they were skipped with the reason
   when they would otherwise have applied.
3. Read variant and local rule files after the core files; their rules apply in place of the IDs
   they replace.
4. Judge PHP syntax and Matomo API usage against `php_min` and `matomo_min` (`PHP-01`, `PHP-02`).
5. When a changed path's owner is unclear, treat it as core (in a host repository: as `host`).
6. A review does not apply a profile change made in the range it reviews (`release-review.md`
   step 2).
7. Select the companion skills per component from `installed_companion_skills` and the component's
   `companion_skills` (`references/companion-skills.md`).
