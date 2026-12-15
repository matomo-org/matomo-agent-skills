#!/usr/bin/env python3
"""Enumerate the inventory rows of a Matomo change (release-review.md step 6).

Reads the added lines of `git diff -U0 <base>...<head>` and prints, as JSON, one row per match of
the input, sink and stored-state patterns, each with its path and its line in the file at head.
Stored state the change touches without re-declaring it is found too: every changed file is also
scanned at head for stored-state definitions (a log table whose writes or joins change, a table
whose creation moves), marked `"via": "changed-file"`; and every `LogTable` class of a plugin the
change touches is listed (`"via": "component-log-table"`), because a change that creates or fills a
table makes its erasure and retention joins live even when the class itself is unchanged.
Behaviour rows are the existing PHP, JS and TS functions, Twig templates and Vue components whose
body the change alters, each with its direct callers (tests included): what calls the function,
includes or renders the template, or imports or mounts the component. A method of a plugin's `API.php` also
lists what calls it by its HTTP API name (`'<Plugin>.<method>'`), such as a Vue store's request.
The same range always yields the same rows; the review answers the questions per row and may add
rows the patterns miss, but never drops one without saying why.
`risk_signals` lists every area of references/risk.md with whether its signal fires (`RISK_SIGNALS`),
then the areas the profiles add (`risk_areas`, references/profiles.md), marked `"added": true`.
`--root` is a Matomo checkout, a plugin's own repository or a host repository that vendors Matomo core in a
tracked subdirectory (resolve_profile.py); a directory below a host repository's top level holding files the host
tracks, such as the core dir (`--root app`) or a plugin directory, resolves from the host repository. Core's
patterns see a host's core paths without the core dir (`core_path`, `signal_path`); paths outside it are matched as
they are. Every path in the output is a repository path.

    python3 inventory.py --root <repo> --base <base-sha> --head <head-sha>
    python3 inventory.py --root <repo> --base <base-sha>          # working tree (matomo-develop)
    python3 inventory.py --root <repo> --planned <path>...        # risk signals of planned paths only

Exit codes: 0 ok, 2 usage/environment error. Python 3 standard library only.
"""

import argparse
import fnmatch
import functools
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resolve_profile  # noqa: E402  (sibling script: profile parsing and added risk areas)

EXCLUDE = ['*/tests/*', 'tests/*', '*/vue/dist/*', 'vue/dist/*', '*.min.js', '*.spec.ts', '*/libs/*', 'libs/*',
           'vendor/*', 'node_modules/*']
# Callers keep tests (behaviour question 3 asks which tests rely on the old behaviour), not built or vendored code.
CALLER_EXCLUDE = ['*/vue/dist/*', 'vue/dist/*', '*.min.js', '*/libs/*', 'libs/*', 'vendor/*', 'node_modules/*']
TESTS = ['*/tests/*', 'tests/*', '*.spec.ts']
COMMENT = re.compile(r'^\s*(\*|//|#(?!\[)|/\*)')

# (table, kind, file globs, pattern). Kinds name the row type the review answers questions for.
PATTERNS = [
    ('inputs', 'request-parameter', ['*.php'],
     r'(getParam|getParameters?|get(String|Integer|Float|Bool|Array|Json)Parameter|Common::getRequestVar)\('),
    ('inputs', 'superglobal', ['*.php'], r'\$_(GET|POST|REQUEST|COOKIE|SERVER|FILES)\['),
    ('inputs', 'third-party-response', ['*.php'], r'sendHttpRequest(By)?\('),
    ('inputs', 'console-argument', ['*.php'], r'(getOption|getArgument)\('),
    ('inputs', 'config-value', ['*.php'], r'Config::getInstance\(\)'),
    ('inputs', 'endpoint', ['*API.php', '*Controller.php'], r'^\s*public function \w+'),
    ('inputs', 'client-side', ['*.vue', '*.ts', '*.js'],
     r'MatomoUrl\.(parsed|urlParsed|hashParsed)|window\.location|location\.(hash|search)|URLSearchParams|'
     r'addEventListener\(.message'),
    ('inputs', 'workflow-expression',
     ['.github/workflows/*.yml', '.github/workflows/*.yaml', '*/.github/workflows/*.yml', '*/.github/workflows/*.yaml'],
     r'\$\{\{[^}]*\b(github\.(event|head_ref|ref_name)\b|inputs\.|secrets\.)'),

    ('sinks', 'raw-html', ['*.twig', '*.vue', '*.ts', '*.js'], r'\|raw\b|v-html|\.html\(|innerHTML'),
    ('sinks', 'sql', ['*.php'], r'(Db::|->)(query|exec|fetch[A-Za-z]*)\('),
    ('sinks', 'redirect', ['*.php'], r'redirectToUrl|redirectToModule'),
    ('sinks', 'unserialize', ['*.php'], r'\bunserialize\('),
    ('sinks', 'shell', ['*.php'], r'(?<![>:$])\b(shell_exec|exec|passthru|proc_open|system)\('),
    ('sinks', 'file', ['*.php'], r'\b(file_put_contents|file_get_contents|fopen|unlink)\(|'
                                 r'\b(include|require)(_once)?\s*\(?\s*\$'),
    ('sinks', 'server-side-fetch', ['*.php'], r'sendHttpRequest'),
    ('sinks', 'log', ['*.php'], r'(logger|getLogger\(\)|LoggerInterface::class\))->'
                                r'(emergency|alert|critical|error|warning|notice|info|debug)\('),
    ('sinks', 'exception-message', ['*.php'], r'throw new [A-Za-z\\]*Exception\([^;]*\$'),

    ('stored', 'table-or-column', ['*.php'],
     r'CREATE TABLE|ALTER TABLE|ADD COLUMN|createTable|addColumn|extends LogTable|getColumnToJoinOn'),
    ('stored', 'log-dimension', ['*.php'],
     r'extends (VisitDimension|ActionDimension|ConversionDimension)|protected \$columnName\s*='),
    ('stored', 'setting-or-option', ['*.php'], r'Option::set|makeSetting'),
    ('stored', 'archive-record', ['*.php'], r'Record::make|insert(Blob|Numeric)Record'),
    ('stored', 'file-on-disk', ['*.php'], r'file_put_contents|Filesystem::mkdir|path\.tmp'),
    ('stored', 'cache-or-session', ['*.php'], r'Cache::get(Lazy|Eager|Transient)Cache|new SessionNamespace|\$_SESSION'),
]
COMPILED = [(t, k, g, re.compile(p)) for t, k, g, p in PATTERNS]
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@')


def excluded(path):
    """`path` is a core path (`core_path`)."""
    return any(fnmatch.fnmatch(path, g) for g in EXCLUDE)


def resolve_root(root, paths=None):
    """(root, paths) with a directory below a host repository's top level holding files the host tracks (`--root
    app`, `app/plugins/<Name>`, `plugins/<Name>`; not one that is its own repository or untracked), resolved to the host repository's top
    level, as resolve_profile.py does (`host_root_of`); `paths` given relative to `root` become relative to the
    host."""
    root = os.path.abspath(root)
    top = resolve_profile.host_root_of(root)
    if not top:
        return root, paths
    return top, resolve_profile.rebase_to_host(root, top, paths) if paths is not None else None


@functools.lru_cache(maxsize=None)
def layout(root):
    """(plugin, core_prefix) of the repository at `root`: the plugin's name in a plugin's own repository, and
    `<core_dir>/` in a host repository that vendors Matomo core in `<core_dir>` (resolve_profile.host_core_dir)."""
    root = os.path.abspath(root)
    plugin = plugin_repository(root)
    core_dir = None if plugin else resolve_profile.host_core_dir(root)
    return plugin, f'{core_dir}/' if core_dir else ''


def core_path(root, path):
    """The repository path `path` as core's patterns see it: in a host repository a path under the core dir loses
    that prefix (`app/core/Foo.php` -> `core/Foo.php`), every other path stays as it is. All matching of
    core-checkout paths goes through this or `signal_path`; output, rows and git commands keep repository paths."""
    prefix = layout(root)[1]
    return path[len(prefix):] if prefix and path.startswith(prefix) else path


def signal_path(root, path):
    """The path RISK_SIGNALS globs match: `core_path`, prefixed with `plugins/<Name>/` in a plugin's own
    repository."""
    plugin = layout(root)[0]
    return (f'plugins/{plugin}/' if plugin else '') + core_path(root, path)


def plugin_dir(root, path):
    """The repository directory (`plugins/<Name>/`, `app/plugins/<Name>/` in a host) of the plugin holding
    repository path `path` in a checkout or host repository, else None."""
    local = core_path(root, path)
    if not local.startswith('plugins/') or local.count('/') < 2:
        return None
    return path[:len(path) - len(local)] + 'plugins/' + local.split('/')[1] + '/'


def added_lines(root, base, head):
    """Yield (path, head_line, text) for every added line in base...head."""
    target = [f'{base}...{head}'] if head else [base]
    out = subprocess.run(['git', '-C', root, 'diff', '--relative', '-U0', '--no-color', '--no-ext-diff', '--no-renames', *target],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f'git diff failed: {out.stderr.strip()}')
    path, line = None, 0
    for raw in out.stdout.splitlines():
        if raw.startswith('+++ '):
            path = raw[6:] if raw.startswith('+++ b/') else None
        elif raw.startswith('@@'):
            m = HUNK.match(raw)
            line = int(m.group(1)) if m else 0
        elif raw.startswith('+') and path:
            yield path, line, raw[1:]
            line += 1


HUNK_OLD_NEW = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')
FUNCTION = re.compile(r'^\s*(?:(?:abstract|final|public|protected|private|static)\s+)*function\s+&?(\w+)\s*\(')
# JS/TS/Vue: `function f(`, a method `f(...) {` or `f(...): T {` (a call taking a callback is not one),
# `const f = (...) =>` / `= async (`, and `f: function (` / `X.prototype.f = function (`.
JS_FUNCTION = re.compile(r'^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(\w+)\s*[(<]'
                         r'|^\s*(?:async\s+)?(?!(?:if|for|while|switch|catch|return|function|else)\b)(\w+)\s*'
                         r'\((?:(?!\bfunction\b|=>).)*\)\s*(?::\s*[^{=;]+)?\{\s*$'
                         r'|^\s*(?:export\s+)?(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*(?::[^=]+)?=>'
                         r'|^\s*(?:[\w$]+\.)*(\w+)\s*[:=]\s*(?:async\s+)?function\b')
JS_FILES = ('.ts', '.js', '.vue')
CALLER_LIMIT = 20


def changed_hunks(root, base, head):
    """Yield (path, head_line) for every hunk, additions and deletions alike."""
    target = [f'{base}...{head}'] if head else [base]
    out = subprocess.run(['git', '-C', root, 'diff', '--relative', '-U0', '--no-color', '--no-ext-diff', '--no-renames', *target],
                         capture_output=True, text=True)
    path = None
    for raw in out.stdout.splitlines():
        if raw.startswith('+++ '):
            path = raw[6:] if raw.startswith('+++ b/') else None
        elif raw.startswith('@@') and path:
            m = HUNK_OLD_NEW.match(raw)
            if m:
                yield path, max(int(m.group(3)), 1)


def function_name(path, text):
    """(name, is_method) when the line declares a function, else (None, False)."""
    m = (JS_FUNCTION if path.endswith(JS_FILES) else FUNCTION).match(text)
    if not m:
        return None, False
    return next(g for g in m.groups() if g), path.endswith(JS_FILES) and bool(m.group(2) or m.group(4))


def body_end(lines, start):
    """Last line (1-based) of the body that opens at or after line `start`; None if it has no body."""
    depth, opened = 0, False
    for n in range(start, len(lines) + 1):
        for ch in lines[n - 1]:
            if ch == '{':
                depth, opened = depth + 1, True
            elif ch == '}':
                depth -= 1
            elif ch == ';' and not opened:
                return None
            if opened and depth == 0:
                return n
    return None


def enclosing_function(path, lines, line):
    """The innermost function whose body contains `line`: (name, declaration line, is_method)."""
    for n in range(min(line, len(lines)), 0, -1):
        name, method = function_name(path, lines[n - 1])
        if name:
            end = body_end(lines, n)
            if end and end >= line:
                return name, n, method
    return None, None, False


def grep_callers(root, head, pattern, globs, fixed=False):
    grep = subprocess.run(['git', '-C', root, 'grep', '-n', '-F' if fixed else '-E', pattern,
                           *([head] if head else []), '--', *globs], capture_output=True, text=True)
    callers = []
    for hit in grep.stdout.splitlines():
        parts = hit.split(':', 3) if head else [None] + hit.split(':', 2)
        if not any(fnmatch.fnmatch(core_path(root, parts[1]), g) for g in CALLER_EXCLUDE):
            callers.append(f'{parts[1]}:{parts[2]}')
    return callers


def template_name(path):
    """`plugins/Foo/templates/bar.twig` (a core path) -> `@Foo/bar`, the name includes and renders use."""
    m = re.match(r'plugins/(\w+)/templates/(.+)\.twig$', path)
    return f'@{m.group(1)}/{m.group(2)}' if m else None


def module_name(path):
    return path.rsplit('/', 1)[-1].rsplit('.', 1)[0]


def importers(root, head, path):
    """Files that import a JS/TS/Vue module, and Twig/PHP that mount a Vue component by name."""
    name = module_name(path)
    callers = grep_callers(root, head, r"""(from|import\(?)\s*['"][^'"]*/""" + name + r"""(\.(vue|ts|js))?['"]""",
                           ['*.vue', '*.ts', '*.js'])
    m = re.match(r'plugins/(\w+)/vue/src/', core_path(root, path))
    if m and path.endswith('.vue'):
        callers += grep_callers(root, head, f'{m.group(1)}.{name}', ['*.twig', '*.php'], fixed=True)
    return [c for c in callers if not c.startswith(path + ':')]


def api_plugin(root, head, path):
    """The plugin whose HTTP API `path` defines: `plugins/Foo/API.php` in core, or `API.php` at a plugin repository's
    root, named by its `plugin.json`. None for any other file."""
    m = re.match(r'plugins/(\w+)/API\.php$', core_path(root, path))
    if m:
        return m.group(1)
    if path != 'API.php':
        return None
    try:
        name = json.loads(read_at(root, head, 'plugin.json') or '{}').get('name')
    except ValueError:
        return None
    return name if isinstance(name, str) and re.fullmatch(r'\w+', name) else None


def row(kind, path, line, name, callers):
    # Production callers first, so the cap drops tests before it drops them.
    callers = sorted(callers, key=lambda c: any(fnmatch.fnmatch(c.rsplit(':', 1)[0], g) for g in TESTS))
    return {'id': None, 'kind': kind, 'path': path, 'line': line, 'text': name, 'via': 'changed-hunk',
            'callers': callers[:CALLER_LIMIT], 'caller_count': len(callers)}


def changed_behaviour(root, base, head):
    """Existing code whose behaviour the change alters, with its direct consumers.

    PHP and JS/TS functions are one row per function. A Twig template and a Vue component are one row
    each, because their consumers are whatever includes, renders or mounts them; their props, markup
    and setup code change behaviour without being a function.
    """
    rows, seen = [], set()
    merge_base = base
    if head:
        mb = subprocess.run(['git', '-C', root, 'merge-base', base, head], capture_output=True, text=True)
        merge_base = mb.stdout.strip() or base
    for path, line in changed_hunks(root, base, head):
        if excluded(core_path(root, path)) or not path.endswith(('.php', '.twig') + JS_FILES):
            continue
        if path.endswith(('.twig', '.vue')):
            name = template_name(core_path(root, path)) if path.endswith('.twig') else module_name(path)
            if not name or path in seen or not read_at(root, merge_base, path):
                continue  # a new template or component: what it does is a row of the other tables
            seen.add(path)
            if path.endswith('.twig'):
                callers = [c for c in grep_callers(root, head, name, ['*.php', '*.twig'], fixed=True)
                           if not c.startswith(path + ':')]
                rows.append(row('changed-template', path, line, name, callers))
            else:
                rows.append(row('changed-component', path, line, name, importers(root, head, path)))
            continue
        name, at, method = enclosing_function(path, read_at(root, head, path).splitlines(), line)
        if not name or (path, name) in seen:
            continue
        if not any(function_name(path, text)[0] == name for text in read_at(root, merge_base, path).splitlines()):
            continue  # a new function: its inputs, sinks and state are rows of the other tables
        seen.add((path, name))
        if not path.endswith(JS_FILES):
            callers = grep_callers(root, head, r'(->|::)' + name + r'\s*\(', ['*.php'])
            plugin = api_plugin(root, head, path)
            if plugin:  # an HTTP API method is also called by name; listed first so the cap keeps them
                by_name = grep_callers(root, head, r'(^|[^A-Za-z0-9_.])' + plugin + r'\.' + name + r'([^A-Za-z0-9_]|$)',
                                       ['*.php', '*.twig', '*.vue', '*.ts', '*.js'])
                callers = by_name + [c for c in callers if c not in by_name]
        elif method:
            callers = importers(root, head, path)  # an object or class member: reached through its module
        else:
            callers = [c for c in grep_callers(root, head, r'\b' + name + r'\s*\(', ['*.vue', '*.ts', '*.js'])
                       if c != f'{path}:{at}']
        rows.append(row('changed-function', path, at, name, callers))
    return rows


def read_at(root, head, path):
    if head:
        return subprocess.run(['git', '-C', root, 'show', f'{head}:./{path}'], capture_output=True, text=True).stdout
    try:
        with open(f'{root}/{path}', encoding='utf-8', errors='replace') as fh:
            return fh.read()
    except OSError:
        return ''


def applies(path, globs):
    return any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path.rsplit('/', 1)[-1], g) for g in globs)


def inventory(root, base, head):
    rows = {'inputs': [], 'sinks': [], 'stored': [], 'behaviour': []}
    seen = set()

    def add(table, kind, path, line, text, via):
        key = (table, kind, path, line)
        if key not in seen:
            seen.add(key)
            rows[table].append({'id': None, 'kind': kind, 'path': path, 'line': line, 'text': text.strip()[:200],
                                'via': via})

    changed = set()
    for path, line, text in added_lines(root, base, head):
        if excluded(core_path(root, path)):
            continue
        changed.add(path)
        if COMMENT.match(text):
            continue
        for table, kind, globs, pattern in COMPILED:
            if applies(path, globs) and pattern.search(text):
                add(table, kind, path, line, text, 'added-line')
    for path in sorted(changed):
        stored = [(k, g, p) for t, k, g, p in COMPILED if t == 'stored' and applies(path, g)]
        if not stored:
            continue
        content = read_at(root, head, path)
        for n, text in enumerate(content.splitlines(), 1):
            if COMMENT.match(text):
                continue
            for kind, _, pattern in stored:
                if pattern.search(text):
                    add('stored', kind, path, n, text, 'changed-file')
    for directory in sorted({plugin_dir(root, p) for p in changed} - {None}):
        grep = subprocess.run(['git', '-C', root, 'grep', '-n', '-E', r'extends\s+(\\?Piwik\\Tracker\\)?LogTable\b',
                               *([head] if head else []), '--', directory], capture_output=True, text=True)
        for hit in grep.stdout.splitlines():
            parts = hit.split(':', 3) if head else [None] + hit.split(':', 2)
            _, path, line, text = parts
            if not excluded(core_path(root, path)):
                add('stored', 'table-or-column', path, int(line), text, 'component-log-table')
    for table in rows:
        rows[table].sort(key=lambda r: (r['path'], r['line'], r['kind']))
    rows['behaviour'] = changed_behaviour(root, base, head)
    for table, prefix in (('inputs', 'I'), ('sinks', 'S'), ('stored', 'T'), ('behaviour', 'C')):
        for n, row in enumerate(rows[table], 1):
            row['id'] = f'{prefix}{n:02d}'
    return rows


# Risk signals (references/risk.md, Signals). Each area has one or more signals; one hit fires the area.
#   paths:    a changed file, as `signal_path` maps its repository path: in a plugin's own repository prefixed
#             with plugins/<Name>/, in a host repository without the core dir (`app/core/X.php` as `core/X.php`;
#             paths outside the core dir unchanged). `in`, `outside`, `not`, BUILT, NON_CODE and the tests rule
#             see the same mapped path; hits and `files` name repository paths
#   not:      files excluded from `paths`
#   lines:    a changed code line (added or removed, not blank or a comment) matching the pattern, in files
#             matching `in` and not `outside`; `existing`: only in code that existed before the change;
#             `removed`: only removed lines
#   contains: a changed code file (matching `in`, not `outside`) whose content matches the pattern
#   rows:     inventory rows of these kinds on added lines
#   function: a changed code line inside a function of this name, in files matching `in`
#   api:      a changed code line in a PHP function or class whose docblock carries `@api`
#   listener: a changed code line registering a listener for an event matching the pattern, or inside a
#             method the same file registers for one
#   vendor:   a changed line using a namespace of core's composer packages, in a plugin's own repository
#   tags:     one of these docblock tags (of `TAG`) added to or removed from a declaration's docblock, in PHP
#             files matching `in` and not `outside`; `added` / `removed`: only that change; `existing`: only
#             on a declaration that existed before; `was_api`: only on one that was `@api` before. A tag moved
#             or reformatted within its docblock is no change
# Only changed code lines and changed docblock tags count, so a change to other comments or blank lines alone
# fires nothing. A file under a tests directory matches only a `paths` glob starting with `tests/`. An area
# marked `check` is judged by the agent from its `rows` hits; any other hit fires it.
# tests/test_risk_signals.py covers every match: extend it with any change here.
# Areas a profile adds are not listed here: `added_areas` reads them, each with one `paths` signal.
LOG_TABLE_QUERY = (r'\blog_(visit|link_visit_action|conversion|conversion_item|action)\b|\bLogAggregator\b|'
                   r'getLogAggregator\(|\bRawLogDao\b|\bLogQueryBuilder\b|->getSelectQuery\(')
TRACKING_PATHS = ['**/Tracker/**', '**/Tracker.php', '**/Columns/*.php', 'core/Plugin/Dimension/**', 'piwik.php',
                  'matomo.php', 'js/**', 'matomo.js', 'piwik.js', '**/tracker.js',
                  'plugins/CoreAdminHome/javascripts/optOut.js', 'plugins/TagManager/Template/**/*.js',
                  'plugins/TagManager/javascripts/**']
ENGINE_PATHS = ['core/Archive.php', 'core/Archive/**', 'core/ArchiveProcessor.php', 'core/ArchiveProcessor/**',
                'core/DataAccess/**', 'core/CronArchive.php', 'core/CronArchive/**', 'core/Segment.php',
                'core/Segment/**']
RECORD_PATHS = ['plugins/*/Archiver.php', 'plugins/*/Archiver/**', 'plugins/*/RecordBuilders/**']
UPDATE_PATHS = ['core/Updates/*.php', 'plugins/*/Updates/*.php']
# Engine code that raw-data queries outside archiving go through too: segment SQL, the log query builder,
# LogAggregator. Classified under both Archiving and Live-data reporting.
SHARED_QUERY_PATHS = ['core/Segment.php', 'core/Segment/**', 'core/DataAccess/LogQueryBuilder.php',
                      'core/DataAccess/LogQueryBuilder/**', 'core/DataAccess/LogAggregator.php']
RISK_SIGNALS = [
    ('Tracking path', None, [
        {'name': 'tracking paths', 'paths': TRACKING_PATHS, 'not': ['**/Columns/Metrics/**']},
        {'name': 'Tracker event listener', 'listener': r'Tracker\.[\w.]+'},
        {'name': 'tracking request set processing', 'in': ['**/*.php'], 'outside': TRACKING_PATHS,
         'contains': r'\bRequestSet\b'},
    ]),
    ('Archiving', None, [
        {'name': 'engine paths', 'paths': ENGINE_PATHS},
        {'name': 'plugin record code', 'paths': RECORD_PATHS},
        {'name': 'archive records', 'rows': ['archive-record']},
        {'name': 'invalidation calls outside update files', 'in': ['**/*.php'], 'outside': UPDATE_PATHS, 'lines':
            r'(->|::)(invalidateArchivedReports\w*|markArchivesAsInvalidated|markArchivesOverlappingRangeAsInvalidated|'
            r'rememberToInvalidateArchivedReportsLater|scheduleReArchiving|reArchiveReport)\('},
    ]),
    ('Live-data reporting', None, [
        {'name': 'query building shared with archiving', 'paths': SHARED_QUERY_PATHS},
        {'name': 'class extending the shared query building', 'in': ['**/*.php'], 'outside': RECORD_PATHS,
         'contains': r'extends\s+\\?(?:\w+\\)*(?:LogQueryBuilder|LogAggregator)\b'},
        {'name': 'log table query outside tracking, archiving and updates', 'in': ['**/*.php'],
         'outside': TRACKING_PATHS + ENGINE_PATHS + RECORD_PATHS + UPDATE_PATHS, 'lines': LOG_TABLE_QUERY},
    ]),
    ('Report processing', None, [
        {'name': 'report processing paths', 'paths': [
            'core/DataTable/**', 'core/API/DataTableManipulator/**', 'core/API/DataTablePostProcessor.php',
            'core/ReportRenderer.php', 'core/ReportRenderer/**', 'plugins/*/DataTable/**',
            'plugins/*/Columns/Metrics/**', 'plugins/API/ProcessedReport.php', 'plugins/API/RowEvolution.php',
            'plugins/*/Visualizations/**', 'plugins/CoreHome/javascripts/dataTable*.js',
            'plugins/CoreHome/vue/src/DataTable/**']},
    ]),
    ('Authentication and sessions', None, [
        {'name': 'authentication code', 'paths': [
            'core/Auth.php', 'core/Auth/**', 'core/Access.php', 'core/Access/**', 'core/Session.php',
            'core/Session/**', 'plugins/Login*/**', 'plugins/TwoFactorAuth/**', '**/Auth.php',
            '**/SessionInitializer.php', '**/PasswordVerifier.php']},
        {'name': 'changed access check in existing code', 'in': ['**/*.php'], 'existing': True, 'lines':
            r'Piwik::(checkUser\w+|isUser\w+|hasUserSuperUserAccess\w*|hasTheUserSuperUserAccess)\(|'
            r'->(checkUser\w+|isUserHas\w+|hasSuperUserAccess|hasSomeAdminAccess|getRoleForSite|reloadAccess)\('},
        {'name': 'super user elevation, token, password or session authentication', 'in': ['**/*.php'], 'lines':
            r'doAsSuperUser|setSuperUserAccess|\btoken_auth\b|AppSpecificToken|\bSessionAuth\b|'
            r'\bPassword(Verifier|Resetter|StrengthChecker)\b|PasswordChange|confirmCurrentUserPassword|'
            r'password_(hash|verify|needs_rehash)\(|Auth\\Password\b'},
        {'name': '@ignore removed from an API method or class', 'in': ['**/API.php'], 'removed': True, 'tags': ['ignore']},
        {'name': '@hideExceptForSuperUser added to or removed from an API method or class', 'in': ['**/API.php'],
         'tags': ['hideExceptForSuperUser']},
    ]),
    ('User-provided data', 'check', [
        {'name': 'input and sink rows (whether they carry free-form values is judged)',
         'rows': ['request-parameter', 'superglobal', 'third-party-response', 'endpoint', 'client-side', 'raw-html',
                  'unserialize', 'shell', 'file', 'server-side-fetch']},
        {'name': '@unsanitized added to or removed from an API method', 'in': ['**/API.php'],
         'tags': ['unsanitized']},
        {'name': 'input sanitising of an API class', 'in': ['**/API.php'], 'lines': r'\$autoSanitizeInputParams\b'},
    ]),
    ('Privacy controls', None, [
        {'name': 'privacy plugin', 'paths': ['plugins/PrivacyManager/**']},
        {'name': 'consent, opt-out, identification, anonymisation, retention, outgoing request or cookie code',
         'in': ['**/*.php', '**/*.js', '**/*.ts', '**/*.vue'],
         'lines': r'[Cc]onsent|[Oo]pt_?[Oo]ut|DoNotTrack|\bDNT\b|[Aa]nonymi[sz]|[Cc]onfig_?[Ii]d\b|DataSubjects|'
                  r'[Rr]etention|deleteLogsOlderThan|delete_logs|LogDataPurger|userIdSalt|[Cc]ookieless|'
                  r'disableCookies|Http::(sendHttpRequest|sendHttpRequestBy|fetchRemoteFile|downloadChunk)\(|'
                  r'curl_init|\bsetCookie\(|document\.cookie|\bsetcookie\(|\bnew Cookie\(|Set-Cookie'},
    ]),
    ('Data deletion', None, [
        {'name': 'delete, truncate or drop statements and calls', 'in': ['**/*.php'], 'lines':
            r'\b(DELETE\s+FROM|TRUNCATE|DROP\s+TABLE)\b|Option::delete(Like)?\(|deleteAllRows\(|Db::drop\w*\('},
        {'name': 'plugin uninstall', 'in': ['**/*.php'], 'function': 'uninstall'},
    ]),
    ('Upgrade cost', None, [
        {'name': 'update files', 'paths': UPDATE_PATHS},
        {'name': 'log dimension column definitions', 'in': ['**/*.php'], 'lines': r'\$columnType\s*='},
    ]),
    ('Extension surface', None, [
        {'name': 'changed @api code', 'api': True},
        {'name': '@api tag removed', 'outside': ['**/API.php'], 'removed': True, 'tags': ['api']},
        {'name': '@internal or @ignore added to an @api member', 'outside': ['**/API.php'], 'added': True,
         'was_api': True, 'tags': ['internal', 'ignore']},
        {'name': 'DI definitions, CoreHome exports, test framework', 'paths': [
            '**/config/**/*.php', 'plugins/CoreHome/vue/src/index.ts', 'tests/PHPUnit/Framework/**'],
         'not': ['**/*.ini.php']},
        {'name': 'changed posted events or Twig blocks in existing code', 'in': ['**/*.php', '**/*.twig'],
         'existing': True, 'lines': r'postEvent\(|\{%-?\s*(block|endblock)\b'},
    ]),
    ('Client contracts', None, [
        {'name': 'API request, response and renderer code', 'paths': [
            'core/API/Proxy.php', 'core/API/Request.php', 'core/API/ResponseBuilder.php', 'core/API/ApiRenderer.php',
            'core/DataTable/Renderer/**', 'plugins/API/Renderer/**', 'core/Tracker/Response.php']},
        {'name': 'changed API method signature', 'in': ['**/API.php'], 'removed': True,
         'lines': r'^\s*public function '},
        {'name': '@ignore or @hideExceptForSuperUser added to an existing API method or class', 'in': ['**/API.php'],
         'added': True, 'existing': True, 'tags': ['ignore', 'hideExceptForSuperUser']},
        {'name': 'changed status code in existing code', 'in': ['**/*.php'], 'existing': True, 'status': True,
         'lines': r'setHttpStatus|http_response_code|sendResponseCode|setHttpResponseCode|HttpCodeException|'
                  r'getHttpCode\('},
        {'name': 'authentication sources, trusted host or proxy handling', 'in': ['**/*.php'],
         'lines': r'force_api_session|\btoken_auth\b|trusted_hosts|isValidHost|proxy_client_headers|'
                  r'proxy_host_headers|proxy_ips|getIpFromHeader|getNonProxyIpFromHeader'},
    ]),
    ('Direct core dependency use', None, [
        {'name': "core's composer namespaces used by a plugin in its own repository (the area applies only to "
                 'a plugin not shipped with core)', 'vendor': True},
    ]),
    ('Dependency updates', None, [
        {'name': 'lock files, libs and shipped bundles', 'paths': [
            'composer.lock', 'package-lock.json', 'node_modules/**', 'libs/**', 'plugins/CoreVue/polyfills/dist/**',
            'tests/lib/screenshot-testing/package-lock.json']},
    ]),
]
SIGNAL_TESTS = ['tests/**', '**/tests/**', '**/*.spec.ts', '**/*.spec.js', '**/config/test.php']
# Not code that can carry these risks, generated, or not the component's own: no signal looks at them.
NON_CODE = ['**/.github/**', '**/*.md', '**/lang/**', '**/screenshots/**', '**/images/**', '**/*.png', '**/*.svg',
            '**/*.gif', '**/*.jpg', '**/*.less', '**/*.css', 'plugins/*/vue/dist/**', 'plugins/*/vendor/**',
            '**/plugin.json', '**/*.neon', '**/phpcs.xml']
# Built from sources the diff also changes: they fire path signals, not line signals.
BUILT = ['**/*.min.js', 'matomo.js', 'piwik.js', 'plugins/CoreVue/polyfills/dist/**']
HIT_LIMIT = 10
CLASS_DECL = re.compile(r'^\s*(?:(?:abstract|final|readonly)\s+)*(class|interface|trait|enum)\s+\w+')
# Docblock tags that code or the plugin contract reads: adding or removing one changes behaviour.
TAG = re.compile(r'^\s*/?\*+\s*@(api|internal|ignore|hideExceptForSuperUser|unsanitized)\b')


@functools.lru_cache(maxsize=None)
def glob_re(glob):
    """`**/` spans directories; `*` and `?` stay within one path segment."""
    out, i = '', 0
    while i < len(glob):
        if glob.startswith('**/', i):
            out, i = out + '(?:.*/)?', i + 3
        elif glob.startswith('**', i):
            out, i = out + '.*', i + 2
        elif glob[i] in '*?':
            out, i = out + ('[^/]*' if glob[i] == '*' else '[^/]'), i + 1
        else:
            out, i = out + re.escape(glob[i]), i + 1
    return re.compile(out + r'\Z')


@functools.lru_cache(maxsize=65536)
def _matches(path, globs):
    return any(glob_re(g).match(path) for g in globs)


def matches(path, globs):
    return _matches(path, tuple(globs))


def changed_lines(root, base, head):
    """Yield (path, sign, line, text): added lines (+, line at head) and removed ones (-, line at base); a
    changed binary file yields one entry with text None."""
    target = [f'{base}...{head}'] if head else [base]
    out = subprocess.run(['git', '-C', root, 'diff', '--relative', '-U0', '--no-color', '--no-ext-diff', '--no-renames', *target],
                         capture_output=True, text=True)
    old_path = new_path = None
    old = new = 0
    header = False
    for raw in out.stdout.splitlines():
        if raw.startswith('diff --git '):
            header, old_path, new_path = True, None, None
        elif header and raw.startswith('Binary files '):
            m = re.match(r'Binary files (?:a/(.+?)|/dev/null) and (?:b/(.+?)|/dev/null) differ$', raw)
            if m:
                yield m.group(2) or m.group(1), '+', 0, None
        elif header and raw.startswith('--- '):
            old_path = raw[6:] if raw.startswith('--- a/') else None
        elif header and raw.startswith('+++ '):
            new_path = raw[6:] if raw.startswith('+++ b/') else None
        elif raw.startswith('@@'):
            header = False
            m = HUNK_OLD_NEW.match(raw)
            old, new = (int(m.group(1)), int(m.group(3))) if m else (0, 0)
        elif header:
            continue
        elif raw.startswith('+') and new_path:
            yield new_path, '+', new, raw[1:]
            new += 1
        elif raw.startswith('-') and old_path:
            yield old_path, '-', old, raw[1:]
            old += 1


def changed_code_lines(root, base, head):
    """The changed lines without blank and comment lines and submodule pointers; a changed binary file yields
    one entry without text."""
    for path, sign, line, text in changed_lines(root, base, head):
        if text is None:
            yield path, sign, line, ''
        elif text.strip() and not COMMENT.match(text) and not text.startswith('Subproject commit '):
            yield path, sign, line, text


def changed_tag_lines(root, base, head):
    """The changed docblock lines of PHP files that carry a tag of `TAG`, as (path, sign, line, tag)."""
    for path, sign, line, text in changed_lines(root, base, head):
        m = path.endswith('.php') and text is not None and TAG.match(text)
        if m:
            yield path, sign, line, m.group(1)


def declaration_name(path, text):
    """The function or class a line declares, else the line itself (a property or constant)."""
    m = CLASS_DECL.match(text)
    return function_name(path, text)[0] or (m.group(0).split()[-1] if m else text.strip())


def tagged_declaration(path, lines, line):
    """The declaration below the docblock that holds line `line` (1-based; attributes in between)."""
    n = line
    while n <= len(lines) and '*/' not in lines[n - 1]:
        n += 1
    n += 1
    while n <= len(lines) and (not lines[n - 1].strip() or lines[n - 1].strip().startswith('#[')):
        n += 1
    return declaration_name(path, lines[n - 1]) if n <= len(lines) else None


def plugin_repository(root):
    """The plugin's name when `root` is a plugin's own repository (plugin.json, no core/), else None."""
    if os.path.isdir(os.path.join(root, 'core')) or not os.path.isfile(os.path.join(root, 'plugin.json')):
        return None
    try:
        with open(os.path.join(root, 'plugin.json'), encoding='utf-8') as fh:
            name = json.load(fh).get('name')
    except (OSError, ValueError):
        name = None
    return name or os.path.basename(os.path.abspath(root))


def core_vendor_namespaces(root):
    """Namespaces of core's composer packages, from the core checkout the plugin sits in; None if absent."""
    core = os.path.abspath(os.path.join(root, '..', '..'))
    lock = os.path.join(core, 'composer.lock')
    if not (os.path.isfile(lock) and os.path.isdir(os.path.join(core, 'core'))):
        return None
    try:
        with open(lock, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    names = set()
    for pkg in data.get('packages', []):
        for kind in ('psr-4', 'psr-0'):
            names.update(ns.strip('\\') for ns in pkg.get('autoload', {}).get(kind, {}))
    return sorted(names - {'', 'Piwik', 'Matomo'})


def status_exceptions(root, head, plugin):
    """Exception classes that set an HTTP status code (`implements HttpCodeException`), in core and the plugin."""
    names = set()
    roots = [(root, head)] + ([(os.path.abspath(os.path.join(root, '..', '..')), None)] if plugin else [])
    for r, rev in roots:
        grep = subprocess.run(['git', '-C', r, 'grep', '-h', '-E',
                               r'class [A-Za-z0-9_]+ .*implements[^{]*HttpCodeException', *([rev] if rev else []),
                               '--', '*.php'], capture_output=True, text=True)
        names.update(m.group(1) for m in re.finditer(r'class (\w+) ', grep.stdout))
    return sorted(names)


def docblock_has_api(lines, decl):
    """True when the docblock right above line `decl` (1-based; attributes in between) carries `@api`."""
    n = decl - 1
    while n >= 1 and (not lines[n - 1].strip() or lines[n - 1].strip().startswith('#[')):
        n -= 1
    if n < 1 or not lines[n - 1].strip().endswith('*/'):
        return False
    while n >= 1:
        if re.search(r'@api\b', lines[n - 1]):
            return True
        if lines[n - 1].strip().startswith('/**'):
            return False
        n -= 1
    return False


def api_tagged(path, lines, line):
    """The changed line sits in an `@api` function, or in a class, interface or trait tagged `@api`."""
    _, at, _ = enclosing_function(path, lines, line)
    if at and docblock_has_api(lines, at):
        return True
    for n in range(min(line, len(lines)), 0, -1):
        if CLASS_DECL.match(lines[n - 1]):
            return docblock_has_api(lines, n)
    return False


def added_areas(root, plugin, paths):
    """Areas the profiles add (`risk_areas`, references/profiles.md), read through the resolver's functions, as
    (area, file, scope, globs). The Matomo root's areas apply to every change (scope ''), a plugin's to the
    changes in it (scope `plugins/<Name>/`, `app/plugins/<Name>/` for a plugin of a host repository's core); the
    globs are relative to the scope. In a host repository the root is the host's (as in resolve_profile.py), its
    globs relative to the host's top level. `paths` are repository paths, prefixed with `plugins/<Name>/` in a
    plugin's own repository. Invalid files and clashing names are left out: the resolver reports them."""
    core = os.path.abspath(os.path.join(root, '..', '..')) if plugin else root

    def layer(directory):
        try:
            profile, _ = resolve_profile.agents_profile(directory)
        except (resolve_profile.ProfileError, OSError, ValueError):
            profile = None
        return directory, (profile or {}).get('risk_areas') or []

    # A plugin repository mounted in a host repository's core reads no root layer, as in resolve_profile.py: it is not
    # host code, and the vendored core's AGENTS.md is upstream's.
    root_layer = [layer(core)] if not plugin or (resolve_profile.is_core_checkout(core)
                                                 and not resolve_profile.host_root_of(core)) else []
    scopes = [f'plugins/{plugin}/'] if plugin else sorted({plugin_dir(root, p) for p in paths} - {None})
    areas = []
    for scope_dir in scopes or [None]:
        own = [layer(root if plugin else os.path.join(root, scope_dir))] if scope_dir else []
        for area in resolve_profile.added_risk_areas(root_layer + own, [])[0]:
            scope = scope_dir if own and area['base'] == own[0][0] else ''
            entry = (area['area'], area['file'], scope, area['signals'])
            if entry not in areas:
                areas.append(entry)
    return areas


def risk_signals(root, base, head, rows, planned=None):
    """Per risk area: whether its signal fires (true, false or "check") and what fired it.

    With `planned` (paths a plan expects to touch, before any diff exists) only path signals are evaluated.
    """
    plugin = layout(root)[0]
    prefix = f'plugins/{plugin}/' if plugin else ''

    def full(path):
        return signal_path(root, path)

    def is_test(path):
        return matches(core_path(root, path), SIGNAL_TESTS)

    merge_base = base
    if head:
        mb = subprocess.run(['git', '-C', root, 'merge-base', base, head], capture_output=True, text=True)
        merge_base = mb.stdout.strip() or base
    code = [(p, '+', 0, '') for p in planned] if planned is not None else list(changed_code_lines(root, base, head))
    files = {}
    code = [c for c in code if not matches(full(c[0]), NON_CODE)]
    for path, sign, line, _ in code:
        if sign == '+' and not files.get(path):
            files[path] = line
        files.setdefault(path, 0)
    vendor = core_vendor_namespaces(root) if plugin else None
    vendor_re = re.compile(r'(?:^\s*use\s+|[^\w\\])\\?(?:' + '|'.join(re.escape(ns) for ns in vendor) + r')\\') \
        if vendor else None
    status = status_exceptions(root, head, plugin)
    status_re = re.compile(r'\bnew \\?(?:\w+\\)*(?:' + '|'.join(status) + r')\(') if status else None
    cache = {}
    api_files = {}

    def tagged_files(sign):
        """Files carrying `@api` at head (+) or at the merge base (-): one grep instead of a read per file."""
        if sign not in api_files:
            rev = head if sign == '+' else merge_base
            grep = subprocess.run(['git', '-C', root, 'grep', '-l', '-F', '@api', *([rev] if rev else []), '--',
                                   '*.php'], capture_output=True, text=True)
            api_files[sign] = {line.split(':', 1)[1] if rev else line for line in grep.stdout.splitlines()}
        return api_files[sign]

    def listeners(path, sign, registration):
        """Methods the file registers for the events `registration` matches (`=> 'm'` or `'function' => 'm'`)."""
        key = (path, sign, registration)
        if key not in cache:
            found = re.findall(registration + r"""\s*(?:['"](\w+)['"]|(?:\[|array\()[^\])]*?['"]function['"]\s*=>"""
                               r"""\s*['"](\w+)['"])""", '\n'.join(lines_of(path, sign)))
            cache[key] = {m for pair in found for m in pair if m}
        return cache[key]

    def lines_of(path, sign):
        if (path, sign) not in cache:
            cache[(path, sign)] = read_at(root, head if sign == '+' else merge_base, path).splitlines()
        return cache[(path, sign)]

    def tag_changes():
        """Tags added to (+) or removed from (-) a declaration, as (path, sign, line, tag, declaration): keyed
        by file, tag and declaration, so a tag that only moved within its docblock is on both sides and drops out."""
        keys = {'+': {}, '-': {}}
        for path, sign, line, tag in changed_tag_lines(root, base, head):
            if not matches(full(path), NON_CODE) and not is_test(path):
                decl = tagged_declaration(path, lines_of(path, sign), line)
                keys[sign].setdefault((path, tag, decl), line)
        return sorted((p, s, keys[s][p, t, d], t, d) for s, o in (('+', '-'), ('-', '+'))
                      for p, t, d in keys[s] if (p, t, d) not in keys[o])

    def tag_hit(sig, path, sign, tag, decl):
        mapped = full(path)
        if tag not in sig['tags'] or (sig.get('removed') and sign != '-') or (sig.get('added') and sign != '+') \
                or ('in' in sig and not matches(mapped, sig['in'])) or matches(mapped, sig.get('outside', [])):
            return False
        # a tag deleted together with its declaration is the declaration's removal, not a tag change
        if sign == '-' and not any(declaration_name(path, t) == decl for t in lines_of(path, '+')):
            return False
        if sig.get('existing') or sig.get('was_api'):
            before = lines_of(path, '-')
            at = next((n for n, t in enumerate(before, 1) if declaration_name(path, t) == decl), None)
            return bool(at) and (not sig.get('was_api') or api_tagged(path, before, at))
        return True

    def path_hit(path, sig, mapped=None):
        mapped = full(path) if mapped is None else mapped
        if sig.get('not') and matches(mapped, sig['not']):
            return False
        globs = sig['paths']
        if is_test(path):
            globs = [g for g in globs if g.startswith('tests/')]
        return matches(mapped, globs)

    def line_hit(sig, path, sign, line, text):
        mapped = full(path)
        if not text or is_test(path) or matches(mapped, BUILT):
            return False
        if sig.get('api'):
            return path.endswith('.php') and path in tagged_files(sign) and api_tagged(path, lines_of(path, sign), line)
        if sig.get('vendor'):
            return bool(vendor_re) and path.endswith('.php') and bool(vendor_re.search(text))
        if sig.get('function'):
            if not matches(mapped, sig['in']):
                return False
            name, _, _ = enclosing_function(path, lines_of(path, sign), line)
            return name == sig['function']
        if sig.get('listener'):
            if not path.endswith('.php'):
                return False
            registration = r"""['"]""" + sig['listener'] + r"""['"]\s*=>"""
            if re.search(registration, text):
                return True
            name, _, _ = enclosing_function(path, lines_of(path, sign), line)
            return bool(name) and name in listeners(path, sign, registration)
        if (sig.get('removed') and sign != '-') or ('in' in sig and not matches(mapped, sig['in'])) \
                or ('outside' in sig and matches(mapped, sig['outside'])):
            return False
        if not (re.search(sig['lines'], text) or (sig.get('status') and status_re and status_re.search(text))):
            return False
        if sig.get('existing') and sign == '+':
            before = lines_of(path, '-')
            name, _, _ = enclosing_function(path, lines_of(path, '+'), line)
            return bool(before) and (name is None or any(function_name(path, t)[0] == name for t in before))
        return True

    tags = tag_changes() if planned is None else []
    out = []
    for area, mode, signals in RISK_SIGNALS:
        hits, judged = [], True
        for sig in signals:
            found = []
            if 'paths' in sig:
                found += [f'{p}:{ln}' if ln else p for p, ln in sorted(files.items()) if path_hit(p, sig)]
            if planned is None and 'contains' in sig:
                for p, ln in sorted(files.items()):
                    mapped = full(p)
                    if is_test(p) or not matches(mapped, sig['in']) or matches(mapped, sig.get('outside', [])):
                        continue
                    text = '\n'.join(lines_of(p, '+') or lines_of(p, '-'))
                    if re.search(sig['contains'], text):
                        found.append(f'{p}:{ln}' if ln else p)
            if planned is None and 'rows' in sig:
                found += [f"{r['id']} {r['path']}:{r['line']}" for table in ('inputs', 'sinks', 'stored')
                          for r in rows[table] if r['kind'] in sig['rows'] and r['via'] == 'added-line'
                          and not is_test(r['path'])]
            if 'tags' in sig:
                found += [f'{p}:{ln}' + (' (removed)' if s == '-' else '') for p, s, ln, t, d in tags
                          if tag_hit(sig, p, s, t, d)]
            elif planned is None and any(k in sig for k in ('lines', 'function', 'api', 'vendor', 'listener')):
                found += [f'{p}:{ln}' + (' (removed)' if s == '-' else '') for p, s, ln, t in code
                          if line_hit(sig, p, s, ln, t)]
            found = list(dict.fromkeys(found))
            if found:
                judged = judged and 'rows' in sig
                hits.append({'signal': sig['name'], 'at': found[:HIT_LIMIT], 'count': len(found), 'all': found})
        hit_files = sorted({re.sub(r':\d+$', '', f.replace(' (removed)', '').split(' ')[-1])
                            for h in hits for f in h.pop('all')})
        out.append({'area': area, 'fires': (judged and mode or True) if hits else False, 'hits': hits,
                    'files': hit_files})
    for area, file, scope, globs in added_areas(root, plugin, [prefix + p for p in files]):
        found = [(p, ln) for p, ln in sorted(files.items()) if (prefix + p).startswith(scope)
                 and path_hit(p, {'paths': globs}, (prefix + p)[len(scope):])]
        at = [f'{p}:{ln}' if ln else p for p, ln in found]
        hits = [{'signal': 'Signals paths', 'at': at[:HIT_LIMIT], 'count': len(at)}] if at else []
        out.append({'area': area, 'fires': bool(hits), 'hits': hits, 'files': [p for p, _ in found],
                    'added': True, 'defined_in': os.path.relpath(file, root)})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--root', required=True,
                    help='Matomo checkout, plugin repository or host repository; a directory below a host '
                         "repository's top level holding files the host tracks, such as its core dir, resolves "
                         'from the host repository')
    ap.add_argument('--base')
    ap.add_argument('--head', default=None, help='omit to use the working tree against --base')
    ap.add_argument('--planned', nargs='+', metavar='PATH',
                    help='only the risk signals of the paths a plan expects to touch (no diff needed), relative to '
                         '--root as given')
    args = ap.parse_args()
    if not args.base and not args.planned:
        ap.error('--base is required unless --planned is given')
    args.root, args.planned = resolve_root(args.root, args.planned)
    if args.planned:
        json.dump({'risk_signals': risk_signals(args.root, None, None, None, args.planned)}, sys.stdout, indent=2)
        print()
        return 0
    try:
        rows = inventory(args.root, args.base, args.head)
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2
    json.dump({'base': args.base, 'head': args.head, **rows,
               'counts': {k: len(v) for k, v in rows.items()},
               'risk_signals': risk_signals(args.root, args.base, args.head, rows)}, sys.stdout, indent=2)
    print()
    return 0


if __name__ == '__main__':
    sys.exit(main())
