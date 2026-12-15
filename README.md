# Agent Skills for Matomo

Skills that let coding agents (Claude Code, Codex) develop and review Matomo core and Matomo
plugins at Matomo's quality bar. They also cover host repositories that vendor Matomo core in a
subdirectory, such as Matomo for WordPress, and apply the companion skills installed beside them
for the domains the Matomo rules do not cover.

## Available Skills

1. `matomo-develop`
- Writing or changing code in a Matomo core, plugin or host repository: smallest change that works, idiomatic, secure, self-reviewed, checked and tested.
- Applies: release + quality + process rules, plus the companion skills that cover the change (their procedures within its guardrails).
- Runs tools: yes (ddev checks, builds, tests; in a host repository's own code, the host's documented tooling).
2. `matomo-ci-review`
- Unattended PR gate for a Matomo core, plugin or host repository: would this break customers once released? Fails only on security or privacy defects, data loss, directly broken UI/UX/API, broken installs or upgrades, severely degraded performance; `incomplete` when it could not finish such a check.
- Applies: release rules, and the criteria of the companion skills that cover the change for what meets a floor; reports blocking and all security findings; `incomplete` when a required companion skill is not installed or a companion pass leaves a security topic open.
- Runs tools: read-only, never tests.
3. `matomo-dev-review`
- Reviewing a branch/PR of a Matomo core, plugin or host repository before merge: everything CI checks, plus engineering quality and whether the development guardrails were applied.
- Applies: release + quality + process rules, plus the criteria of the companion skills that cover the change.
- Runs tools: read-only (offers to run checks).
4. `matomo-rules`
- The shared rule library, plugin profiles and companion-skill mechanism the other three use; ask it directly which rules apply where.
- Runs tools: profile resolver and inventory script.

`matomo-develop`, `matomo-ci-review` and `matomo-dev-review` never define rules of their own. They read the same rules from
`matomo-rules` and differ only in which **tiers** they apply:

- `release` — what reaches customers: security, privacy, correctness, data integrity, stability,
  performance, compatibility, public documentation.
- `quality` — engineering quality: idiom, structure, conventions, test adequacy.
- `process` — how the change was made: minimal scope, no drive-bys, checks and tests actually run,
  the companion skills that cover the change applied, and the change's risk classified with the tests and evidence it calls for
  (`skills/matomo-rules/references/risk.md`; informal, never gates a release).

So the dev review is a superset of the CI review (it only caps findings resting on an unconfirmed
fact at `major`), and develop applies all of it while
writing code.

## Repository-specific rules and risk areas

The rules default to Matomo core. A plugin, or the Matomo checkout itself, can adjust them and add
its own rules and risk areas, never below the `locked` security rules. Each changed path is mapped
to its component (core, a plugin, or a host repository's own code), and that component's profile is
built from:

1. **Matomo core rules** (`skills/matomo-rules/rules/`).
2. **`plugin.json`** — `require.php` and `require.matomo` set the PHP and Matomo version envelope
   (a plugin supporting Matomo 5 is held to PHP 7.2.5 syntax and Matomo 5 APIs).
3. **A `matomo-skills` block in the repository's `AGENTS.md`** — the root's first (the Matomo
   checkout's, or the host repository's, never the vendored core's), then the plugin's own, which
   overrides it key by key (`risk_areas` entries add up instead).

### Declaring a profile

Add a fenced block with the info string `matomo-skills` anywhere in the `AGENTS.md` at the
repository root (core: the Matomo checkout; a plugin: the plugin root; a host repository: its
root). Every key is optional:

````markdown
```matomo-skills
variants:
  vue: composition-api          # use <script setup> instead of core's Options API
exclude:
  CSS-05: Legacy nesting kept until the UI redesign (#123)   # a reason is mandatory
rules:
  - .agents/matomo-rules.md     # the repository's own rules
risk_areas:
  - .agents/risk-areas.md       # the repository's own risk areas
companion_skills:
  some-framework-skill: require # applied even if selection would not choose it
  some-ops-skill: exclude       # never applied here
```
````

Paths are relative to the `AGENTS.md` that names them. Unknown keys, unknown variants, missing
files and attempts to exclude or replace a `locked` rule fail loudly.

### Adding rules

A rules file uses the same format as the core rule files
([`references/rule-format.md`](skills/matomo-rules/references/rule-format.md)), with `set: local`
and IDs `LOCAL-<NN>`:

```markdown
---
set: local
title: Foo plugin
applies: ["Api/**", "*.php"]      # globs relative to each component root (here: the plugin root)
---

### LOCAL-01 · Remote calls to the Foo service go through FooClient
`release` `major`

Body: one to four sentences stating the rule and, where it is not obvious, why.

Check: `git diff <range> -- '*.php' | grep -n '^+.*Http::sendHttpRequest'`
```

The tier (`release`, `quality`, `process`) decides which skill applies it: the CI review applies
only `release` rules. A local file may add `replaces: [<ID>, ...]` to its frontmatter to replace
non-locked core rules.

### Adding risk areas

A risk-areas file adds areas to the core change-risk rubric
([`references/risk.md`](skills/matomo-rules/references/risk.md)), in the same format plus a
`Signals:` line of path globs that decides when the area is considered:

```markdown
### Billing

Signals: `Billing/**`, `Licensing/**`

Usage counted for charging and licence checks. Not listed when none of it changes.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | Changes how a usage figure is shown without changing what counts | Tests of the figure on a fixture with known counts |
| high | Changes what counts as usage, or a licence check | Before/after usage figures on the same dataset; tests for every licence state |
```

Every `###` heading is an area and needs a `Signals:` line and a level table. Added areas only add:
an area named like a core area (or like one the other `AGENTS.md` adds) is an error, and they never
change or lower a core area. A plugin's areas apply to changes in that plugin, the Matomo root's to
every change. They appear in planning, the Risk section and the developer review like core areas;
the CI review ignores risk.

### Companion skills

A skill set can install other skills beside the Matomo skills, for example WordPress skills for
Matomo for WordPress or ClickHouse skills for a ClickHouse-backed plugin. The Matomo skills call them
**companion skills**. Per component, the entry skills select them as the agent itself chooses
skills: every installed skill whose description covers the changed code, by the kind of code (a
skill for developing WordPress plugins covers Matomo for WordPress's plugin code) or by the APIs,
subsystems and topics the changed and enclosing code use, including when in doubt, plus those the
profile's `companion_skills` requires, minus those it excludes. Reviews leave out a skill that only
sets up environments, triages projects, routes to other skills or runs tooling. Each selected skill
gets one read-only companion pass: a sub-agent that loads the skill as the agent harness would
(its `SKILL.md`, then every file it points to for what the change touches, always including its
authentication, permissions, input, escaping and information-exposure guidance), reviews the
change against it and returns candidates that quote their criterion with its source lines. The
candidates are verified like any other, and the verifier quotes the source lines it checked, or the
finding counts as not verified. A security topic a pass could not decide leaves the CI review
`incomplete`. `matomo-develop` loads the selected skills while planning and runs the same pass in
its self-review. Findings cite a Matomo rule where one covers the mechanism, else a companion label
`<skill>:<ref>`, with severity from the Matomo severity rules. Reviews never run a companion
skill's scripts or environments; every report names the selected skills with their reasons, the
ones not selected, how many companion candidates were kept or dropped, and the security topics
left open. A required skill that is not installed makes the CI review `incomplete` and
is a `DEV-10` finding in the dev review. Details:
[`skills/matomo-rules/references/companion-skills.md`](skills/matomo-rules/references/companion-skills.md).

### Checking a profile

```sh
python3 skills/matomo-rules/scripts/resolve_profile.py --root /path/to/matomo-plugin-or-host --worktree
```

It prints each component's rule files (local ones included), variants, exclusions, `risk_area_files`
and `companion_skills`, the installed companion skills, or the profile errors, and exits `1` on an
error. Details, including how a host
repository is detected:
[`skills/matomo-rules/references/profiles.md`](skills/matomo-rules/references/profiles.md).

## Installation

### Claude Code

```text
/plugin marketplace add matomo-org/matomo-agent-skills
/plugin install matomo@matomo-agent-skills
```

The plugin also installs two Claude Code hooks for `matomo-develop`: inside a Matomo checkout,
plugin repository or host repository, the first edit is denied until a development plan has been recorded, and a
plan-mode plan must be built with the skill. They take no decision anywhere else. Set
`MATOMO_DEVELOP_GATE=off` to disable them (do so in CI). Details:
[`skills/matomo-develop/hooks/README.md`](skills/matomo-develop/hooks/README.md).

A plugin install holds only these skills, so no companion skill is discovered beside them there.

### Codex and other agents with `SKILL.md` support

Install all skill directories side by side (they reference each other by relative path). Companion
skills installed in the same directory are discovered there:

```sh
git clone https://github.com/matomo-org/matomo-agent-skills.git
mkdir -p ~/.codex/skills
for s in matomo-agent-skills/skills/*/; do ln -s "$PWD/$s" ~/.codex/skills/; done
```

## Repository layout

```text
.claude-plugin/          Claude Code plugin and marketplace manifests
skills/
  matomo-develop/        local development cycle
    hooks/               Claude Code plan-enforcement hooks
  matomo-ci-review/      CI release gate
  matomo-dev-review/     developer review
  matomo-rules/
    rules/               core rule sets (one file per set, stable rule IDs)
    variants/            opt-in style variants for plugins
    references/          profiles, companion skills, severity, change risk, review target, release review procedure, tooling
    scripts/             resolve_profile.py, inventory.py
hooks/hooks.json         Claude Code plugin hook registration
scripts/                 repository validators (see AGENTS.md)
AGENTS.md                how to change the skills in this repository
```
