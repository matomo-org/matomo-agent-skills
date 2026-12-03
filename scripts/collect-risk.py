#!/usr/bin/env python3
"""Evaluate the Risk blocks of a cycle's dev-review reports.

Reads <cycle>/<case>/<agent>-dev-review/<ts>/report.md and compares each run's listed risk areas
(area and level; dismissed areas are ignored) with the other repeats and with
eval/risk-expectations.tsv.  For cases with a PR description (eval/pr-records), it also compares
the comparison with that description, the "PR Risk section" value, the RISK-* findings and the
areas of the differs lines, with eval/risk-record-expectations.tsv.
Writes <cycle>/analysis/risk.md and prints it.

Usage: collect-risk.py <cycle-dir> [--expect eval/risk-expectations.tsv] [--records eval/risk-record-expectations.tsv]
"""
import collections, json, re, sys
from pathlib import Path

AREAS = ['Tracking path', 'Archiving', 'Live-data reporting', 'Report processing',
         'Authentication and sessions', 'User-provided data', 'Privacy controls', 'Data deletion',
         'Upgrade cost', 'Extension surface', 'Client contracts', 'Direct core dependency use',
         'Dependency updates']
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


def parse_record(text):
    """(PR Risk section value, sorted RISK-* IDs under Guardrails, set of differs areas), or None."""
    m = re.search(r'^###\s+Risk\s*$(.*?)(?=^###\s|\Z)', text, re.M | re.S)
    if not m:
        return None
    header = re.search(r'PR Risk section:\**\s*([A-Za-z -]+?)[\s.*]*$', m.group(1), re.M)
    differs = set()
    for d in re.finditer(r'^-\s+differs:\s+(.+)$', m.group(1), re.M):
        name = d.group(1).strip().strip('*').lower()
        area = next((a for a in sorted(AREAS, key=len, reverse=True) if name.startswith(a.lower())), None)
        if area:
            differs.add(area)
    g = re.search(r'^###\s+Guardrails\s*$(.*?)(?=^###\s|\Z)', text, re.M | re.S)
    # The rule a finding is filed under (template position), once per ID: the review groups one rule's
    # findings of the same kind, and an ID named in a finding's prose is not its rule.
    ids = sorted(set(re.findall(r'^\s*\d+\.\s+\*\*\w+\*\*\s+(?:`[^`]+`\s+)?—\s+`(RISK-0\d)`', g.group(1), re.M))) if g else []
    return (header.group(1).strip() if header else '?'), ids, differs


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
        # areas a case's own profile adds (risk_areas) are known once an expectation names them
        KNOWN.update({a.strip().lower(): a.strip() for a in listed if a.strip().lower() not in KNOWN})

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
    rec_file = Path(sys.argv[sys.argv.index('--records') + 1]) if '--records' in sys.argv \
        else Path(__file__).resolve().parent.parent / 'eval' / 'risk-record-expectations.tsv'
    if rec_file.exists():
        recs = {}
        for line in rec_file.read_text().splitlines():
            if not line.strip() or line.startswith('#'):
                continue
            cid, header, cands, differs = (line.split('\t') + ['', '', '', ''])[:4]
            ids = sorted({c.split(':', 1)[0].strip() for c in cands.split(';') if c.strip() not in ('', '-')})
            areas = {d.strip() for d in differs.split(';') if d.strip() not in ('', '-')}
            recs[cid] = (header.strip(), ids, areas)
        out += ['', '## Comparison with the PR description', '',
                '*Header*: runs whose "PR Risk section" value is the expected one. *Findings*: runs whose RISK-* '
                'finding IDs equal the expected ones exactly. *Differs*: runs whose differs lines name every '
                'expected area.', '',
                '| case | runs | expected | header | findings | differs | observed findings | observed differs |',
                '|---|---|---|---|---|---|---|---|']
        tot = collections.Counter()
        for case_dir in sorted(p for p in cycle.iterdir() if p.is_dir() and p.name in recs):
            runs = [r for r in (parse_record(f.read_text(errors='replace'))
                                for f in sorted(case_dir.glob('*-dev-review/*/report.md'))
                                if json.loads((f.parent / 'meta.json').read_text()).get('pr_record')) if r]
            if not runs:
                continue
            header, ids, areas = recs[case_dir.name]
            h = sum(r[0] == header for r in runs)
            f = sum(r[1] == ids for r in runs)
            d = sum(areas <= r[2] for r in runs)
            tot.update(runs=len(runs), header=h, findings=f, differs=d)
            seen = collections.Counter(','.join(r[1]) or 'none' for r in runs)
            seen_d = collections.Counter(', '.join(sorted(r[2])) or 'none' for r in runs)
            out.append(f"| {case_dir.name} | {len(runs)} | {header}; {','.join(ids) or 'none'}"
                       f"{'; differs ' + ', '.join(sorted(areas)) if areas else ''} | {h}/{len(runs)} | {f}/{len(runs)} | "
                       f"{d}/{len(runs)} | {'; '.join(f'{k}×{v}' for k, v in seen.most_common())} | "
                       f"{'; '.join(f'{k}×{v}' for k, v in seen_d.most_common())} |")
        if tot['runs']:
            out += ['', f"Header {tot['header']}/{tot['runs']} · findings {tot['findings']}/{tot['runs']} · "
                        f"differs {tot['differs']}/{tot['runs']} runs."]
    (cycle / 'analysis').mkdir(exist_ok=True)
    (cycle / 'analysis' / 'risk.md').write_text('\n'.join(out) + '\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
