#!/usr/bin/env python3
"""Evaluate the Risk blocks of a cycle's dev-review reports.

Reads <cycle>/<case>/<agent>-dev-review/<ts>/report.md and compares each run's listed risk areas
(area and level; dismissed areas are ignored) with the other repeats and with
eval/risk-expectations.tsv.  Writes <cycle>/analysis/risk.md and prints it.

Usage: collect-risk.py <cycle-dir> [--expect eval/risk-expectations.tsv]
"""
import collections, re, sys
from pathlib import Path

AREAS = ['Tracking path', 'Archiving', 'Live-data reporting', 'Report processing',
         'Authentication and sessions', 'User-provided data', 'Privacy controls', 'Upgrade cost',
         'Extension surface', 'Client contracts', 'Direct core dependency use', 'Dependency updates']
KNOWN = {a.lower(): a for a in AREAS}
LEVELS = ('low', 'medium', 'high')
AREA_LINE = re.compile(r'^-\s+\**\s*([A-Za-z][A-Za-z /-]*?)\s*(?:\([^)]*\))?\s*\**\s*:\s*\**\s*(.*)$')


def parse(text):
    """(overall, {area: level}, [unknown area names]) from a report's Risk block, or None."""
    m = re.search(r'^###\s+Risk\s*$(.*?)(?=^###\s|\Z)', text, re.M | re.S)
    if not m:
        return None
    overall, listed, unknown = None, {}, []
    for line in m.group(1).splitlines():
        if line.startswith('Overall:'):
            overall = line[len('Overall:'):].split('·')[0].strip().strip('*').strip().lower()
            continue
        am = AREA_LINE.match(line)
        if not am:
            continue
        name, rest = am.group(1).strip(), am.group(2).strip().lower()
        if name.lower() == 'differs':
            continue
        area = KNOWN.get(name.lower())
        if area is None:
            unknown.append(name)
            continue
        if rest.startswith('not listed'):
            continue
        level = next((lv for lv in LEVELS if rest.startswith(lv)), None)
        if level:
            listed[area] = level
    return overall, listed, unknown


def fmt(listed):
    return '; '.join(f'{a}={listed[a]}' for a in sorted(listed)) or '(none)'


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cycle = Path(sys.argv[1])
    expect_file = Path(sys.argv[sys.argv.index('--expect') + 1]) if '--expect' in sys.argv \
        else Path(__file__).resolve().parent.parent / 'eval' / 'risk-expectations.tsv'
    expected = {}
    for line in expect_file.read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        cid, overall, areas = (line.split('\t') + ['', ''])[:3]
        listed = dict(p.split('=', 1) for p in areas.split(';') if '=' in p)
        expected[cid] = (overall.strip().lower(), listed)

    out = ['# Risk classification', '',
           'Listed areas only (dismissed areas are not compared). *Agree*: runs whose listed set equals '
           'the most common one. *Expected*: runs whose listed set equals the expectation exactly; '
           '*areas*: expected area/level pairs found, over all runs.', '',
           '| case | runs | overall levels | agree | expected | areas | unknown area names | most common set |',
           '|---|---|---|---|---|---|---|---|']
    totals = collections.Counter()
    for case_dir in sorted(p for p in cycle.iterdir() if p.is_dir() and p.name not in ('analysis', 'logs', 'quota-failed')):
        runs = []
        for rep in sorted(case_dir.glob('*-dev-review/*/report.md')):
            parsed = parse(rep.read_text(errors='replace'))
            if parsed:
                runs.append(parsed)
        if not runs:
            continue
        sets = collections.Counter(fmt(r[1]) for r in runs)
        common, common_n = sets.most_common(1)[0]
        overall = collections.Counter(r[0] or '?' for r in runs)
        unknown = sorted({u for r in runs for u in r[2]})
        exp = expected.get(case_dir.name)
        if exp:
            exact = sum(1 for r in runs if r[1] == exp[1])
            pairs = sum(1 for r in runs for a, lv in exp[1].items() if r[1].get(a) == lv)
            area_col = f'{pairs}/{len(exp[1]) * len(runs)}' if exp[1] else '–'
            exp_col = f'{exact}/{len(runs)}'
            totals['exact'] += exact
            totals['runs_expected'] += len(runs)
        else:
            exp_col = area_col = '–'
        totals['agree'] += common_n
        totals['runs'] += len(runs)
        out.append(f"| {case_dir.name} | {len(runs)} | {', '.join(f'{k}×{v}' for k, v in overall.most_common())} | "
                   f"{common_n}/{len(runs)} | {exp_col} | {area_col} | {', '.join(unknown) or '–'} | {common} |")
    out += ['', f"Agreement over all cases: {totals['agree']}/{totals['runs']} runs. "
            f"Exact expectation over cases with an expectation: {totals['exact']}/{totals['runs_expected']} runs."]
    (cycle / 'analysis').mkdir(exist_ok=True)
    (cycle / 'analysis' / 'risk.md').write_text('\n'.join(out) + '\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
