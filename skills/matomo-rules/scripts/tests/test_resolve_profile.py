#!/usr/bin/env python3
"""Fixture tests for resolve_profile.py: the `risk_areas` key, its validation and its layering;
`rules` paths relative to the AGENTS.md that supplied them; and host repositories (a repository
vendoring Matomo core in a tracked subdirectory): their detection, the out-of-scope cases (untracked
core, nested repository, more than one core), `--root <core dir>` and `--root` at a plugin directory
in it, the component kinds with their files and envelope, and the host root's block applying to every
component while the vendored core's is ignored.

Each case builds a throwaway git repository (by default a Matomo checkout with `core/Version.php`),
runs the resolver on explicit paths and asserts the exit code, the errors and selected output
fields. Run after changing how the resolver reads profiles or classifies components:

    python3 skills/matomo-rules/scripts/tests/test_resolve_profile.py

Exit codes: 0 all passed, 1 a case failed. Python 3 standard library and git only.
"""
import json
import os
import subprocess
import sys
import tempfile

RESOLVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'resolve_profile.py')
VERSION = "<?php\nfinal class Version\n{\n    public const VERSION = '6.0.0';\n}\n"
AREA = ('### %s\n\nSignals: `Licensing/**`, `Usage.php`\n\nLicence checks.\n\n'
        '| Level | When | Expected tests and evidence |\n| --- | --- | --- |\n'
        '| medium | Changes a licence check | A test per licence state |\n')


def agents(*files):
    return '# Agents\n\n```matomo-skills\nrisk_areas:\n' + ''.join(f'  - {f}\n' for f in files) + '```\n'


def write(d, files):
    for path, content in files.items():
        full = os.path.join(d, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'wb' if isinstance(content, bytes) else 'w') as fh:
            fh.write(content)


def commit(d):
    for cmd in (['init', '-q'], ['add', '-A'],
                ['-c', 'user.email=t@t', '-c', 'user.name=t', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'x']):
        subprocess.run(['git', '-C', d, *cmd], check=True, capture_output=True)


def resolve(files, paths, *args, root='', core=True, untracked=None, nested=None, link=False, change=None):
    """Return (exit code, output) of the resolver for `paths` in a repository holding `files`.

    core: add a root `core/Version.php` (a Matomo checkout); change: files committed in a second
    commit; untracked: files written after the commits; nested: {dir: files} committed as a separate git repository in `dir` after the commit;
    link: pass `--root` through a symlink to the repository.
    Output paths of profile, rule and risk-area files are made relative to the repository.
    """
    with tempfile.TemporaryDirectory() as d:
        d = os.path.realpath(d)
        write(d, {'core/Version.php': VERSION, **files} if core else files)
        commit(d)
        if change:
            write(d, change)
            commit(d)
        write(d, untracked or {})
        for sub, sub_files in (nested or {}).items():
            write(os.path.join(d, sub), sub_files)
            commit(os.path.join(d, sub))
        with tempfile.TemporaryDirectory() as link_dir:
            base = d
            if link:
                base = os.path.join(link_dir, 'repo')
                os.symlink(d, base)
            out = subprocess.run([sys.executable, RESOLVER, '--root', os.path.join(base, root), *args, *paths],
                                 capture_output=True, text=True)
        data = json.loads(out.stdout)
        data['root'] = os.path.relpath(data['root'], d)
        for comp in data['components']:
            for key in ('risk_area_files', 'local_rule_files', 'profile_sources'):
                if key in comp:
                    comp[key] = [os.path.relpath(f, d) for f in comp[key]]
        return out.returncode, data


results = []


def check(name, result, code=0, error=None, files=None):
    """error: substring of one reported error; files: {component: risk_area_files, or None for no key}."""
    got, data = result
    why = [] if got == code else [f'exit {got}, expected {code}']
    if error and not any(error in e for e in data['errors']):
        why.append(f'no error containing {error!r}')
    if not error and data['errors']:
        why.append('unexpected errors')
    comps = {comp['name']: comp for comp in data['components']}
    for comp_name, expected in (files or {}).items():
        if comp_name not in comps or comps[comp_name].get('risk_area_files') != expected:
            why.append(f"{comp_name}: risk_area_files {comps.get(comp_name, {}).get('risk_area_files', 'no component')}")
    results.append((not why, name, why, data['errors']))


def check_fields(name, result, code=0, error=None, top=None, comps=None, only=False):
    """top: {key: value} of the output; comps: {component root: {key: value}}; only: the components
    are exactly those of `comps`."""
    got, data = result
    why = [] if got == code else [f'exit {got}, expected {code}']
    if error and not any(error in e for e in data['errors'] + [data.get('out_of_scope') or '']):
        why.append(f'no error containing {error!r}')
    if not error and data['errors']:
        why.append('unexpected errors')
    for key, expected in (top or {}).items():
        if data.get(key) != expected:
            why.append(f'{key}: {data.get(key)!r}')
    by_root = {comp['root']: comp for comp in data['components']}
    if only and set(by_root) != set(comps or {}):
        why.append(f'components {sorted(by_root)}')
    for root, fields in (comps or {}).items():
        comp = by_root.get(root)
        if comp is None:
            why.append(f'{root}: no component')
            continue
        for key, expected in fields.items():
            if comp.get(key) != expected:
                why.append(f'{root}: {key} {comp.get(key)!r}')
    results.append((not why, name, why, data['errors']))


ROOT = {'AGENTS.md': agents('RISKS.md'), 'RISKS.md': AREA % 'Billing'}
PLUGIN = {'plugins/Foo/plugin.json': '{"name": "Foo", "version": "1.0.0"}', 'plugins/Foo/API.php': '<?php\n'}

# the key and the area format
check('key accepted, file reported', resolve(ROOT, ['core/Piwik.php']), files={'core': ['RISKS.md']})
check('no key: empty list', resolve({}, ['core/Piwik.php']), files={'core': []})
check('other text in the file is ignored',
      resolve({**ROOT, 'RISKS.md': '# Risks\n\nIntro.\n\n## Areas\n\n' + AREA % 'Billing' + '\n## Notes\n\nText.\n'},
              ['core/Piwik.php']), files={'core': ['RISKS.md']})
check('file not found', resolve({'AGENTS.md': agents('RISKS.md')}, ['core/Piwik.php']), 1, 'risk area file not found',
      files={'core': []})
check('missing Signals line', resolve({**ROOT, 'RISKS.md': (AREA % 'Billing').replace('Signals:', 'Paths:')},
                                      ['core/Piwik.php']), 1, "'Billing' needs a Signals line")
check('empty Signals line', resolve({**ROOT, 'RISKS.md': (AREA % 'Billing').replace('`Licensing/**`, `Usage.php`', '')},
                                    ['core/Piwik.php']), 1, "'Billing' has an empty Signals line")
check('missing level table', resolve({**ROOT, 'RISKS.md': (AREA % 'Billing').split('| Level')[0]}, ['core/Piwik.php']),
      1, "'Billing' needs a level table")
check('level table without a level row', resolve({**ROOT, 'RISKS.md': (AREA % 'Billing').split('| medium')[0]},
                                                 ['core/Piwik.php']), 1, "'Billing' needs a level table")
check('no area heading', resolve({**ROOT, 'RISKS.md': 'Signals: `a/**`\n'}, ['core/Piwik.php']), 1, 'no risk area')
check('key must be a list', resolve({**ROOT, 'AGENTS.md': '```matomo-skills\nrisk_areas: RISKS.md\n```\n'},
                                    ['core/Piwik.php']), 1, 'risk_areas must be a list')

# clashes, ignoring case: a core area, the other layer
check('clash with a core area', resolve({**ROOT, 'RISKS.md': AREA % 'archiving'}, ['core/Piwik.php']), 1,
      "'archiving' already defined", files={'core': ['RISKS.md']})
check('clash with the new core area', resolve({**ROOT, 'RISKS.md': AREA % 'Data deletion'}, ['core/Piwik.php']), 1,
      "'Data deletion' already defined")
LAYERS = {**ROOT, **PLUGIN, 'plugins/Foo/AGENTS.md': agents('docs/RISKS.md'),
          'plugins/Foo/docs/RISKS.md': AREA % 'Quotas'}
check('clash between the root and the plugin layer',
      resolve({**LAYERS, 'plugins/Foo/docs/RISKS.md': AREA % 'BILLING'}, ['plugins/Foo/API.php']), 1,
      "'BILLING' already defined")

# layering: root and plugin entries add up, each relative to its AGENTS.md
check('root and plugin files add up', resolve(LAYERS, ['plugins/Foo/API.php', 'core/Piwik.php']),
      files={'Foo': ['RISKS.md', 'plugins/Foo/docs/RISKS.md'], 'core': ['RISKS.md']})
check('plugin repository inside a checkout', resolve(LAYERS, ['API.php'], root='plugins/Foo'),
      files={'Foo': ['RISKS.md', 'plugins/Foo/docs/RISKS.md']})
check('plugin file alone', resolve({**LAYERS, 'AGENTS.md': '# none\n'}, ['plugins/Foo/API.php', 'core/Piwik.php']),
      files={'Foo': ['plugins/Foo/docs/RISKS.md'], 'core': []})

check('unreadable (non-UTF-8) file is a profile error', resolve({**ROOT, 'RISKS.md': b'### Foo \xff\n'}, ['core/Piwik.php']),
      1, 'codec', files={'core': []})

# a release run accepts the key but neither validates nor reports it
check('--tiers release: not validated, not reported',
      resolve({'AGENTS.md': agents('missing.md')}, ['core/Piwik.php'], '--tiers', 'release'), files={'core': None})
check('--tiers release: unknown keys still fail',
      resolve({'AGENTS.md': '```matomo-skills\nrisk: RISKS.md\n```\n'}, ['core/Piwik.php'], '--tiers', 'release'), 1,
      "unknown profile key 'risk'")

# `rules` paths are relative to the AGENTS.md that supplied the key
LOCAL = '---\nset: local\n---\n\n### LOC-%s · Local rule\n`quality` `minor`\n\nText.\n'
check_fields('root rules entry inherited by a plugin is found',
             resolve({**PLUGIN, 'AGENTS.md': '```matomo-skills\nrules:\n  - rules/local.md\n```\n',
                      'rules/local.md': LOCAL % 1}, ['plugins/Foo/API.php', 'core/Piwik.php']),
             comps={'plugins/Foo': {'local_rule_files': ['rules/local.md']},
                    '.': {'local_rule_files': ['rules/local.md']}})
check_fields("a plugin's own rules entry stays relative to the plugin",
             resolve({**PLUGIN, 'plugins/Foo/AGENTS.md': '```matomo-skills\nrules:\n  - rules/local.md\n```\n',
                      'plugins/Foo/rules/local.md': LOCAL % 1}, ['plugins/Foo/API.php']),
             comps={'plugins/Foo': {'local_rule_files': ['plugins/Foo/rules/local.md']}})

# a bare `plugins/<x>` is a plugin unless it is a regular file
check_fields('checkout: a file directly in plugins/ is core; bare plugin dirs, submodules and gone plugins are plugins',
             resolve({**PLUGIN, 'plugins/.htaccess': 'deny\n',
                      '.gitmodules': '[submodule "plugins/Sub"]\n\tpath = plugins/Sub\n\turl = x\n'},
                     ['plugins/.htaccess', 'plugins/Foo', 'plugins/Sub', 'plugins/Gone']), only=True,
             comps={'.': {'kind': 'core', 'files': ['plugins/.htaccess']},
                    'plugins/Foo': {'kind': 'plugin-bundled', 'files': ['.']},
                    'plugins/Sub': {'kind': 'plugin-separate', 'files': ['.']},
                    'plugins/Gone': {'kind': 'plugin-deleted', 'files': ['.']}})

# host repositories: Matomo core tracked in one immediate subdirectory
HOST = {'composer.json': '{"require": {"php": ">=7.2.5"}}', 'classes/Foo.php': '<?php\n',
        'app/core/Version.php': VERSION, 'app/composer.json': '{"require": {"php": ">=8.1.0"}}',
        'app/core/Piwik.php': '<?php\n', 'app/plugins/Goals/Goals.php': '<?php\n',
        'plugins/WordPress/plugin.json': '{"name": "WordPress", "version": "0.1.0"}',
        'plugins/WordPress/WordPress.php': '<?php\n',
        'plugins/Req/plugin.json': '{"name": "Req", "require": {"php": ">=8.2.0", "matomo": ">=6.1.0"}}',
        'plugins/Req/Req.php': '<?php\n'}
HOST_PATHS = ['classes/Foo.php', 'app/core/Updates/6.0.1.php', 'app/plugins/Goals/Goals.php',
              'plugins/WordPress/WordPress.php', 'plugins/Req/Req.php', 'plugins/Gone/Gone.php']
HOST_CODE = {'versioning': None, 'shipped_with_core': True}
check_fields('host repository: every component kind', resolve(HOST, HOST_PATHS, core=False),
             top={'root': '.', 'layout': 'host', 'core_dir': 'app'}, only=True, comps={
                 '.': {'kind': 'host', 'name': 'host', 'files': ['classes/Foo.php'], 'php_min': '7.2.5',
                       'matomo_min': '6.0.0', **HOST_CODE},
                 'app': {'kind': 'core', 'files': ['core/Updates/6.0.1.php'], 'php_min': '8.1.0',
                         'matomo_min': '6.0.0', 'versioning': 'core'},
                 'app/plugins/Goals': {'kind': 'plugin-bundled', 'files': ['Goals.php'], 'php_min': '8.1.0',
                                       'matomo_min': '6.0.0', 'versioning': 'core', 'shipped_with_core': True},
                 'plugins/WordPress': {'kind': 'plugin-host', 'name': 'WordPress', 'files': ['WordPress.php'],
                                       'php_min': '7.2.5', 'matomo_min': '6.0.0', **HOST_CODE},
                 'plugins/Req': {'kind': 'plugin-host', 'files': ['Req.php'], 'php_min': '8.2.0',
                                 'matomo_min': '6.1.0', **HOST_CODE},
                 'plugins/Gone': {'kind': 'plugin-host', 'files': ['Gone.php'], 'php_min': '7.2.5',
                                  'matomo_min': '6.0.0', **HOST_CODE}})
code, host_data = resolve(HOST, ['app/core/Updates/6.0.1.php'], core=False)
host_sets = host_data['components'][0]['rule_sets'] if host_data['components'] else []
results.append((code == 0 and 'migrations' in host_sets, 'host core files match core rule globs (core/Updates/**)',
                [f'exit {code}, rule_sets {host_sets}'], host_data['errors']))
check_fields('--root <core dir> resolves from the host repository',
             resolve(HOST, ['core/Piwik.php', 'plugins/Goals/Goals.php'], root='app', core=False),
             top={'root': '.', 'layout': 'host', 'core_dir': 'app'}, only=True,
             comps={'app': {'kind': 'core', 'files': ['core/Piwik.php']},
                    'app/plugins/Goals': {'kind': 'plugin-bundled', 'files': ['Goals.php']}})
check_fields('--root <core dir> --worktree: git paths are host-relative',
             resolve(HOST, ['--worktree'], root='app', core=False,
                     untracked={'classes/New.php': '<?php\n', 'app/core/New.php': '<?php\n'}),
             top={'root': '.', 'layout': 'host'}, only=True,
             comps={'.': {'kind': 'host', 'files': ['classes/New.php']},
                    'app': {'kind': 'core', 'files': ['core/New.php']}})
check_fields('symlinked --root <core dir> gives host paths',
             resolve(HOST, ['core/Piwik.php', 'plugins/Goals/Goals.php'], root='app', core=False, link=True),
             top={'root': '.', 'layout': 'host'}, only=True,
             comps={'app': {'kind': 'core', 'files': ['core/Piwik.php']},
                    'app/plugins/Goals': {'kind': 'plugin-bundled', 'files': ['Goals.php']}})
check_fields('files directly in a plugins/ directory are host or core files',
             resolve({**HOST, 'plugins/index.php': '<?php\n', 'app/plugins/.htaccess': 'deny\n'},
                     ['plugins/index.php', 'app/plugins/.htaccess', 'plugins/WordPress', 'app/plugins/Goals'],
                     core=False), only=True,
             comps={'.': {'kind': 'host', 'files': ['plugins/index.php']},
                    'app': {'kind': 'core', 'files': ['plugins/.htaccess']},
                    'plugins/WordPress': {'kind': 'plugin-host', 'files': ['.']},
                    'app/plugins/Goals': {'kind': 'plugin-bundled', 'files': ['.']}})
NO_CORE = {k: v for k, v in HOST.items() if k != 'app/core/Version.php'}
check_fields('untracked core in a subdirectory: out of scope',
             resolve(NO_CORE, ['classes/Foo.php'], core=False, untracked={'app/core/Version.php': VERSION}),
             3, 'neither a Matomo checkout', top={'layout': None})
check_fields('core in a nested repository: out of scope',
             resolve({'classes/Foo.php': '<?php\n'}, ['classes/Foo.php'], core=False,
                     nested={'app': {'core/Version.php': VERSION}}), 3, 'neither a Matomo checkout')
check_fields('two vendored cores: out of scope, both named',
             resolve({**HOST, 'wp/core/Version.php': VERSION}, ['classes/Foo.php'], core=False), 3,
             'more than one vendored Matomo core: app, wp')
check_fields('core deeper than one level: out of scope',
             resolve({**NO_CORE, 'vendor/matomo/core/Version.php': VERSION}, ['classes/Foo.php'], core=False),
             3, 'neither a Matomo checkout')

# the host root block applies to every component; the vendored core's block is ignored
HOST_BLOCK = ('```matomo-skills\nexclude:\n  CSS-01: host styles\nrules:\n  - rules/local.md\n'
              'risk_areas:\n  - RISKS.md\n```\n')
HOST_PROFILE = {**HOST, 'AGENTS.md': HOST_BLOCK, 'rules/local.md': LOCAL % 1, 'RISKS.md': AREA % 'Billing',
                'app/AGENTS.md': '```matomo-skills\nrisk_areas:\n  - missing.md\nexclude:\n  NOPE-1: x\n```\n'}
ROOT_LAYER = {'profile_sources': ['AGENTS.md'], 'local_rule_files': ['rules/local.md'],
              'risk_area_files': ['RISKS.md'], 'disabled': {'CSS-01': 'host styles'}}
check_fields('host root block applies to every component, vendored block ignored',
             resolve(HOST_PROFILE, ['classes/Foo.php', 'app/core/Piwik.php', 'app/plugins/Goals/Goals.php',
                                    'plugins/WordPress/WordPress.php'], core=False),
             comps={'.': ROOT_LAYER, 'app': ROOT_LAYER, 'app/plugins/Goals': ROOT_LAYER,
                    'plugins/WordPress': ROOT_LAYER})
check_fields('plugin-host reads its own block on top of the host root block',
             resolve({**HOST_PROFILE, 'plugins/WordPress/AGENTS.md': agents('docs/RISKS.md'),
                      'plugins/WordPress/docs/RISKS.md': AREA % 'Quotas'}, ['plugins/WordPress/WordPress.php'],
                     core=False),
             comps={'plugins/WordPress': {'profile_sources': ['AGENTS.md', 'plugins/WordPress/AGENTS.md'],
                                          'risk_area_files': ['RISKS.md', 'plugins/WordPress/docs/RISKS.md']}})


# `--root` at a tracked directory of a host repository resolves from the host, with or without plugin.json (most
# core plugins have none); its own repository and an untracked directory do not
HOST_GOALS = {**HOST_PROFILE, 'app/plugins/Goals/plugin.json': '{"name": "Goals"}'}
for fixture, linked, label in ((HOST_PROFILE, False, 'without plugin.json'), (HOST_PROFILE, True, 'symlinked'),
                               (HOST_GOALS, False, 'with plugin.json')):
    check_fields(f'--root <core dir>/plugins/<Name> resolves from the host repository ({label})',
                 resolve(fixture, ['Goals.php', '../../core/Piwik.php'], root='app/plugins/Goals', core=False,
                         link=linked),
                 top={'root': '.', 'layout': 'host', 'core_dir': 'app'}, only=True,
                 comps={'app/plugins/Goals': {'kind': 'plugin-bundled', 'files': ['Goals.php'],
                                              'shipped_with_core': True, 'profile_sources': ['AGENTS.md']},
                        'app': {'kind': 'core', 'files': ['core/Piwik.php'], 'profile_sources': ['AGENTS.md']}})
check_fields('--root plugins/<Name> of a host resolves from the host repository',
             resolve(HOST_PROFILE, ['WordPress.php', '../../classes/Foo.php'], root='plugins/WordPress', core=False),
             top={'root': '.', 'layout': 'host', 'core_dir': 'app'}, only=True,
             comps={'plugins/WordPress': {'kind': 'plugin-host', 'files': ['WordPress.php'], **HOST_CODE,
                                          'profile_sources': ['AGENTS.md']},
                    '.': {'kind': 'host', 'files': ['classes/Foo.php'], 'profile_sources': ['AGENTS.md']}})
check_fields('--root plugins/<Name> of a host with --worktree: git paths are host-relative',
             resolve(HOST, ['--worktree'], root='plugins/WordPress', core=False,
                     untracked={'plugins/WordPress/New.php': '<?php\n'}),
             top={'root': '.', 'layout': 'host'}, only=True,
             comps={'plugins/WordPress': {'kind': 'plugin-host', 'files': ['New.php']}})
# git paths are relative to --root and limited to it, also below the top level without re-rooting
NEW = {'plugins/New/plugin.json': '{"name": "New", "version": "1.0.0"}', 'plugins/New/New.php': '<?php\n'}
check_fields('--worktree at an untracked plugin directory of a host lists only its files',
             resolve(HOST, ['--worktree'], root='plugins/New', core=False,
                     untracked={**NEW, 'classes/Foo.php': '<?php\n$x = 1;\n'}),
             top={'root': 'plugins/New', 'layout': 'plugin'}, only=True,
             comps={'.': {'kind': 'plugin-repository', 'files': ['New.php', 'plugin.json']}})
check_fields('--base at an untracked plugin directory of a host lists none of the host\'s commits',
             resolve(HOST, ['--base', 'HEAD~1'], root='plugins/New', core=False,
                     change={'classes/Foo.php': '<?php\n$x = 1;\n'}, untracked=NEW),
             top={'root': 'plugins/New', 'layout': 'plugin'}, only=True, comps={'.': {'files': []}})
check_fields('--root at any tracked directory of a host resolves from the host repository',
             resolve(HOST, ['Foo.php'], root='classes', core=False),
             top={'root': '.', 'layout': 'host'}, only=True,
             comps={'.': {'kind': 'host', 'files': ['classes/Foo.php']}})
check_fields("an ignored, untracked plugin in a host's core is not re-rooted and reads no root block",
             resolve({**HOST_PROFILE, '.gitignore': 'app/plugins/Market/\n'}, ['Market.php'], root='app/plugins/Market',
                     core=False, untracked={'app/plugins/Market/plugin.json': '{"name": "Market", "version": "1.0.0"}',
                                            'app/plugins/Market/Market.php': '<?php\n'}),
             top={'root': 'app/plugins/Market', 'layout': 'plugin', 'core_dir': None}, only=True,
             comps={'.': {'kind': 'plugin-repository', 'files': ['Market.php'], 'profile_sources': []}})
EXT = {'plugin.json': '{"name": "Ext", "version": "1.0.0"}', 'Ext.php': '<?php\n'}
check_fields("a plugin in its own repository in a host's core stays a plugin repository and reads no root block",
             resolve(HOST_PROFILE, ['Ext.php'], root='app/plugins/Ext', core=False, nested={'app/plugins/Ext': EXT}),
             top={'root': 'app/plugins/Ext', 'layout': 'plugin', 'core_dir': None}, only=True,
             comps={'.': {'kind': 'plugin-repository', 'files': ['Ext.php'], 'profile_sources': [],
                          'disabled': {}}})
check_fields("a plugin in its own repository at a host's plugins/ stays a plugin repository",
             resolve(HOST, ['Ext.php'], root='plugins/Ext', core=False, nested={'plugins/Ext': EXT}),
             top={'root': 'plugins/Ext', 'layout': 'plugin'}, only=True,
             comps={'.': {'kind': 'plugin-repository', 'files': ['Ext.php']}})
check_fields('a plugin repository mounted in a Matomo checkout stays a plugin repository',
             resolve(ROOT, ['Ext.php'], root='plugins/Ext', nested={'plugins/Ext': EXT}),
             top={'root': 'plugins/Ext', 'layout': 'plugin'}, only=True,
             comps={'.': {'kind': 'plugin-repository', 'files': ['Ext.php'], 'profile_sources': ['AGENTS.md']}})
check_fields('a tracked plugin directory of a Matomo checkout stays a plugin repository',
             resolve(LAYERS, ['API.php'], root='plugins/Foo'), top={'root': 'plugins/Foo', 'layout': 'plugin'})

failed = [r for r in results if not r[0]]
for ok, name, why, errors in results:
    if not ok:
        print(f'FAIL {name}: {", ".join(why)}  errors={errors}')
print(f'{len(results) - len(failed)}/{len(results)} passed')
sys.exit(1 if failed else 0)
