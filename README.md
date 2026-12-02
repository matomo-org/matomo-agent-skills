# Agent Skills for Matomo

Skills that let coding agents (Claude Code, Codex) develop and review Matomo core and Matomo
plugins at Matomo's quality bar.

## Available Skills

1. `matomo-develop`
- Writing or changing code, and fixing review findings: smallest change that works, planned against the callers, states and readers it affects, idiomatic, secure, reviewed independently with substantial fixes re-checked, checked and tested.
- Applies: release + quality + process rules.
- Runs tools: yes (ddev checks, builds, tests).
2. `matomo-ci-review`
- Unattended PR gate: would this break customers once released? Fails only on security or privacy defects, data loss, directly broken UI/UX/API, broken installs or upgrades, severely degraded performance; `incomplete` when it could not finish such a check.
- Applies: release rules; reports blocking and all security findings.
- Runs tools: read-only, never tests.
3. `matomo-dev-review`
- Reviewing a branch/PR before merge: everything CI checks, plus engineering quality and whether the development guardrails were applied.
- Applies: release + quality + process rules.
- Runs tools: read-only (offers to run checks).
4. `matomo-orchestrate`
- Running a feature through sub-agents: the session plans with the user and manages, a research agent grounds the plan in the code, a risk agent classifies its risk for the spec and verifies the hand-back's Risk section, implementation, review and fix agents do the work with `matomo-develop` and `matomo-dev-review` in committed packages, review and fix rounds run until they converge or the plan is revised, QA agents plan and run QA with `matomo-qa`, and every step and the hand-back are recorded under `.ai-artefacts/`.
- Applies: whatever the dispatched skills apply.
- Runs tools: none itself; its agents do.
5. `matomo-qa`
- QA of a change from outside: a QA document with behaviour, permission matrix, setup and executable checks, then, with your grant, a run against the checkout's DDEV instance with temporary users, test data and screenshots, reporting pass, fail or could not run per check.
- Applies: severities and rule ids for failed checks.
- Runs tools: plan read-only; run uses the API, the console and a browser on the DDEV instance, never edits code or the environment.
6. `matomo-rules`
- The shared rule library and plugin profiles the others use; ask it directly which rules apply where.
- Runs tools: profile resolver and inventory script.

The entry skills never define rules of their own. `matomo-develop`, `matomo-ci-review` and
`matomo-dev-review` read the same rules from `matomo-rules` and differ only in which **tiers** they apply:

- `release` — what reaches customers: security, privacy, correctness, data integrity, stability,
  performance, compatibility, public documentation.
- `quality` — engineering quality: idiom, structure, conventions, test adequacy.
- `process` — how the change was made: minimal scope, no drive-bys, checks and tests actually run,
  and the change's risk classified with the tests and evidence it calls for
  (`skills/matomo-rules/references/risk.md`; informal, never gates a release).

So the dev review is a superset of the CI review (it only caps findings resting on an unconfirmed
fact at `major`), and develop applies all of it while
writing code.

`matomo-orchestrate` adds no rules and no cycle of its own. It splits `matomo-develop` between a
planning session and sub-agents, so that the session that talks to the user stays out of the code:

```text
orchestrate .ai-artefacts/ticket.md          # a written requirement
let's plan <feature> and orchestrate it      # plan first, then run
```

The session runs on the model you selected (Fable when selected, otherwise the default), and
only the orchestrator does. Every sub-agent gets a lower model, set on each dispatch: research,
risk classification and QA planning run on Sonnet; implementation, review (with the passes it
starts), fixing, the final risk check and QA runs on Opus (the table in
`skills/matomo-orchestrate/SKILL.md`). QA runs against the checkout's DDEV instance only when you
grant it; the password or token you give for it is never written to a file. Spec, briefs, ledgers,
handoffs, QA documents and reports, and the final `handback.md` go to `.ai-artefacts/<feature>/`
in the checkout, which git must ignore; a later session resumes a feature from them. The agents
commit their work locally, on a feature branch, and nothing is pushed. Claude Code only: it needs
sub-agents that start without the session's conversation.

## Repository-specific rules and risk areas

The rules default to Matomo core. A plugin, or the Matomo checkout itself, can adjust them and add
its own rules and risk areas, never below the `locked` security rules. Each changed path is mapped
to its component (core or a plugin), and that component's profile is built from:

1. **Matomo core rules** (`skills/matomo-rules/rules/`).
2. **`plugin.json`** — `require.php` and `require.matomo` set the PHP and Matomo version envelope
   (a plugin supporting Matomo 5 is held to PHP 7.2.5 syntax and Matomo 5 APIs).
3. **A `matomo-skills` block in the repository's `AGENTS.md`** — the Matomo root's first, then the
   plugin's own, which overrides it key by key (`risk_areas` entries add up instead).

### Declaring a profile

Add a fenced block with the info string `matomo-skills` anywhere in the `AGENTS.md` at the
repository root (core: the Matomo checkout; a plugin: the plugin root). Every key is optional:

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
applies: ["Api/**", "*.php"]      # globs relative to the plugin root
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

### Checking a profile

```sh
python3 skills/matomo-rules/scripts/resolve_profile.py --root /path/to/matomo-or-plugin --worktree
```

It prints each component's rule files (local ones included), variants, exclusions and
`risk_area_files`, or the profile errors, and exits `1` on an error. Details:
[`skills/matomo-rules/references/profiles.md`](skills/matomo-rules/references/profiles.md).

## Installation

### Claude Code

```text
/plugin marketplace add matomo-org/matomo-agent-skills
/plugin install matomo@matomo-agent-skills
```

The plugin also installs two Claude Code hooks for `matomo-develop`: inside a Matomo checkout or
plugin repository, the first edit is denied until a development plan has been recorded, and a
plan-mode plan must be built with the skill. They take no decision anywhere else. Set
`MATOMO_DEVELOP_GATE=off` to disable them (do so in CI). Details:
[`skills/matomo-develop/hooks/README.md`](skills/matomo-develop/hooks/README.md).

### Codex and other agents with `SKILL.md` support

Install all skill directories side by side (they reference each other by relative path):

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
    references/          briefs for the independent review and the re-check of fixes
  matomo-orchestrate/    planning session that runs a feature through sub-agents
    references/          rules for dispatched agents, brief templates, artefact formats
  matomo-qa/             QA plans, and QA runs on the checkout's DDEV instance
    references/          QA document format, run procedure and report
  matomo-ci-review/      CI release gate
  matomo-dev-review/     developer review
  matomo-rules/
    rules/               core rule sets (one file per set, stable rule IDs)
    variants/            opt-in style variants for plugins
    references/          profiles, severity, change risk, review target, release review procedure, tooling
    scripts/             resolve_profile.py, inventory.py
hooks/hooks.json         Claude Code plugin hook registration
scripts/                 repository validators (see AGENTS.md)
AGENTS.md                how to change the skills in this repository
```
