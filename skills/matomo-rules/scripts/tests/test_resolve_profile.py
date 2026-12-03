#!/usr/bin/env python3
"""Fixture tests for resolve_profile.py `risk_areas`: the key, its validation and its layering.

Each case builds a throwaway Matomo checkout (a git repository with `core/Version.php`), runs the
resolver on explicit paths and asserts the exit code, the errors and `risk_area_files`. Run after
changing how the resolver reads `risk_areas`:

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


def resolve(files, paths, *args, root=''):
    """Return (exit code, output) of the resolver for `paths` in a checkout holding `files`."""
    with tempfile.TemporaryDirectory() as d:
        d = os.path.realpath(d)
        for path, content in {'core/Version.php': VERSION, **files}.items():
            full = os.path.join(d, path)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, 'wb' if isinstance(content, bytes) else 'w') as fh:
                fh.write(content)
        for cmd in (['init', '-q'], ['add', '-A'],
                    ['-c', 'user.email=t@t', '-c', 'user.name=t', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'x']):
            subprocess.run(['git', '-C', d, *cmd], check=True, capture_output=True)
        out = subprocess.run([sys.executable, RESOLVER, '--root', os.path.join(d, root), *args, *paths],
                             capture_output=True, text=True)
        data = json.loads(out.stdout)
        for comp in data['components']:
            if 'risk_area_files' in comp:
                comp['risk_area_files'] = [os.path.relpath(f, d) for f in comp['risk_area_files']]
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
    for name, expected in (files or {}).items():
        if name not in comps or comps[name].get('risk_area_files') != expected:
            why.append(f"{name}: risk_area_files {comps.get(name, {}).get('risk_area_files', 'no component')}")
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

failed = [r for r in results if not r[0]]
for ok, name, why, errors in results:
    if not ok:
        print(f'FAIL {name}: {", ".join(why)}  errors={errors}')
print(f'{len(results) - len(failed)}/{len(results)} passed')
sys.exit(1 if failed else 0)
