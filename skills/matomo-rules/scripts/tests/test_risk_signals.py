#!/usr/bin/env python3
"""Fixture tests for inventory.py risk_signals: one case per signal match, plus the boundaries.

Each case builds a throwaway git repository: files at base, a commit with the change, then
asserts which (area, signal) pairs fire and which must not. Run after changing RISK_SIGNALS:

    python3 skills/matomo-rules/scripts/tests/test_risk_signals.py

Exit codes: 0 all passed, 1 a case failed. Python 3 standard library and git only.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

spec = importlib.util.spec_from_file_location(
    'inventory', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'inventory.py'))
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)

PHP_CLASS = '<?php\nclass C\n{\n    public function run($idSite)\n    {\n        %s\n    }\n}\n'


def git(repo, *args):
    subprocess.run(['git', '-C', repo, *args], check=True, capture_output=True)


def write(repo, files):
    for path, content in files.items():
        full = os.path.join(repo, path)
        if content is None:
            if os.path.exists(full):
                os.remove(full)
            continue
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, 'w') as fh:
            fh.write(content)


def run(base, change, root_sub='', extra=None):
    """Return {area: set(signal names)} for the change, and the full signal output."""
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'core'), exist_ok=True)
        write(d, extra or {})
        repo = os.path.join(d, root_sub) if root_sub else d
        os.makedirs(repo, exist_ok=True)
        git(repo, 'init', '-q')
        git(repo, 'config', 'user.email', 't@t'); git(repo, 'config', 'user.name', 't')
        git(repo, 'config', 'commit.gpgsign', 'false')
        write(repo, {'README.txt': 'x\n', **base})
        git(repo, 'add', '-A'); git(repo, 'commit', '-qm', 'base')
        write(repo, change)
        git(repo, 'add', '-A'); git(repo, 'commit', '-qm', 'change')
        rows = inv.inventory(repo, 'HEAD~1', 'HEAD')
        sig = inv.risk_signals(repo, 'HEAD~1', 'HEAD', rows)
    return {a['area']: {h['signal'] for h in a['hits']} for a in sig if a['fires']}, sig


def planned(paths):
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'core'))
        sig = inv.risk_signals(d, None, None, None, paths)
    return {a['area']: {h['signal'] for h in a['hits']} for a in sig if a['fires']}


results = []


def check(name, fired, expect=(), absent=()):
    """expect: (area, signal-substring) pairs that must fire; absent: areas or pairs that must not."""
    ok, why = True, []
    for area, sub in expect:
        if not any(sub in s for s in fired.get(area, ())):
            ok = False; why.append(f'missing {area}/{sub}')
    for item in absent:
        area, sub = item if isinstance(item, tuple) else (item, '')
        if any(sub in s for s in fired.get(area, ())):
            ok = False; why.append(f'unexpected {area}/{sub or "*"}')
    results.append((ok, name, why, fired))


def change_line(path, before, after, wrap=PHP_CLASS):
    return {path: wrap % before}, {path: wrap % after}


# ---------------------------------------------------------------- path signals (planned mode)
PATH_CASES = [
    ('Tracking path', 'tracking paths', ['core/Tracker/Visit.php', 'plugins/Foo/Tracker/RequestProcessor.php',
                                         'plugins/Foo/Tracker.php', 'plugins/Foo/Columns/Bar.php',
                                         'core/Plugin/Dimension/VisitDimension.php', 'piwik.php', 'matomo.php',
                                         'js/piwik.js', 'matomo.js', 'piwik.js', 'plugins/Foo/tracker.js',
                                         'plugins/CoreAdminHome/javascripts/optOut.js',
                                         'plugins/TagManager/Template/Tag/MatomoTag.web.js',
                                         'plugins/TagManager/javascripts/piwik.js']),
    ('Archiving', 'engine paths', ['core/Archive.php', 'core/Archive/ArchiveInvalidator.php',
                                   'core/ArchiveProcessor.php',
                                   'core/ArchiveProcessor/Loader.php', 'core/DataAccess/LogAggregator.php',
                                   'core/CronArchive.php', 'core/CronArchive/QueueConsumer.php', 'core/Segment.php',
                                   'core/Segment/SegmentExpression.php']),
    ('Archiving', 'plugin record code', ['plugins/Foo/Archiver.php', 'plugins/Foo/Archiver/X.php',
                                         'plugins/Foo/RecordBuilders/X.php']),
    ('Report processing', 'report processing paths', [
        'core/DataTable/Filter/Sort.php', 'core/API/DataTableManipulator/Flattener.php',
        'core/API/DataTablePostProcessor.php', 'core/ReportRenderer.php', 'core/ReportRenderer/Html.php',
        'plugins/Foo/DataTable/Filter/X.php', 'plugins/Foo/Columns/Metrics/Rate.php', 'plugins/API/ProcessedReport.php',
        'plugins/API/RowEvolution.php', 'plugins/Foo/Visualizations/Graph.php',
        'plugins/CoreHome/javascripts/dataTable.js', 'plugins/CoreHome/vue/src/DataTable/DataTable.vue']),
    ('Authentication and sessions', 'authentication code', [
        'core/Auth.php', 'core/Auth/Password.php', 'core/Access.php', 'core/Access/Role/View.php', 'core/Session.php',
        'core/Session/SessionAuth.php', 'plugins/Login/Controller.php', 'plugins/LoginLdap/API.php',
        'plugins/TwoFactorAuth/API.php', 'plugins/Foo/Auth.php', 'plugins/Foo/SessionInitializer.php',
        'plugins/Foo/PasswordVerifier.php']),
    ('Privacy controls', 'privacy plugin', ['plugins/PrivacyManager/Config.php']),
    ('Upgrade cost', 'update files', ['core/Updates/6.0.0-b1.php', 'plugins/Foo/Updates/1.2.0.php']),
    ('Extension surface', 'DI definitions', ['config/global.php', 'config/environment/test.php',
                                             'plugins/Foo/config/config.php', 'plugins/CoreHome/vue/src/index.ts',
                                             'tests/PHPUnit/Framework/Fixture.php']),
    ('Client contracts', 'API request, response', [
        'core/API/Proxy.php', 'core/API/Request.php', 'core/API/ResponseBuilder.php', 'core/API/ApiRenderer.php',
        'core/DataTable/Renderer/Json.php', 'plugins/API/Renderer/Xml.php', 'core/Tracker/Response.php']),
    ('Dependency updates', 'lock files', ['composer.lock', 'package-lock.json', 'node_modules/jquery/dist/jquery.js',
                                          'libs/Zend/Db.php', 'plugins/CoreVue/polyfills/dist/MatomoPolyfills.min.js',
                                          'tests/lib/screenshot-testing/package-lock.json']),
]
for area, sig, paths in PATH_CASES:
    for p in paths:
        check(f'path {p}', planned([p]), expect=[(area, sig)])

for p, area in [('plugins/Foo/Columns/Metrics/Rate.php', 'Tracking path'),          # metrics are not tracking
                ('plugins/Foo/tests/Integration/Tracker/XTest.php', 'Tracking path'),  # tests
                ('tests/PHPUnit/Integration/Tracker/VisitTest.php', 'Tracking path'),
                ('plugins/Foo/Updates.php', 'Upgrade cost'),
                ('plugins/Foo/Sub/RecordBuilders/X.php', 'Archiving'),
                ('config/global.ini.php', 'Extension surface'),                       # ini is not DI
                ('plugins/Foo/config/test.php', 'Extension surface'),                 # test DI only
                ('plugins/Foo/package-lock.json', 'Dependency updates'),
                ('plugins/Foo/javascripts/piwik.js', 'Tracking path'),                # root piwik.js only
                ('core/DataAccess.php', 'Archiving'),
                ('plugins/Foo/.github/workflows/Tracker/ci.yml', 'Tracking path'),     # not code
                ('plugins/Foo/lang/en.json', 'Privacy controls')]:
    check(f'path negative {p}', planned([p]), absent=[area])

# ---------------------------------------------------------------- line and row signals
# Archiving: archive records (inventory row) and invalidation calls
b, c = change_line('plugins/Foo/Reports.php', '$x = 1;', '$this->insertNumericRecord("nb", 1);')
check('archive record row', run(b, c)[0], expect=[('Archiving', 'archive records')])
for call in ['$invalidator->markArchivesAsInvalidated([1], [], "day");', '$i->scheduleReArchiving([1], "Foo");',
             '$i->rememberToInvalidateArchivedReportsLater(1, $d);', '$i->reArchiveReport([1]);',
             'Foo::invalidateArchivedReportsForSitesThatNeedToBeArchivedAgain();',
             '$i->markArchivesOverlappingRangeAsInvalidated([1], []);']:
    b, c = change_line('plugins/Foo/Controller.php', '$x = 1;', call)
    check(f'invalidation {call[:40]}', run(b, c)[0], expect=[('Archiving', 'invalidation')])

# Live-data: each query form, outside tracking/archiving/updates; and the exclusions
for q in ["$t = Common::prefixTable('log_visit');", '$sql = "SELECT * FROM " . $x . " log_link_visit_action";',
          '$a = new LogAggregator($p, $s);', '$a = $this->getLogAggregator();', '$d = new RawLogDao();',
          '$b = StaticContainer::get(LogQueryBuilder::class);', '$q = $segment->getSelectQuery($s, $f);',
          '$sql = "SELECT idvisit FROM log_visit WHERE 1";', '$sql = "... JOIN log_action a ON 1";',
          "$t = 'log_conversion_item';"]:
    b, c = change_line('plugins/Live/Model.php', '$x = 1;', q)
    check(f'live query {q[:45]}', run(b, c)[0], expect=[('Live-data reporting', 'log table query')])
for p in ['plugins/Foo/RecordBuilders/X.php', 'core/Tracker/Model.php', 'core/Updates/6.0.0.php',
          'core/DataAccess/Model.php', 'plugins/Foo/Columns/Bar.php']:
    b, c = change_line(p, '$x = 1;', "$t = Common::prefixTable('log_visit');")
    check(f'live query excluded in {p}', run(b, c)[0], absent=['Live-data reporting'])
b, c = change_line('plugins/Live/Model.php', '$x = 1;', '$catalog = "dialog_visit";')
check('live query: dialog_visit is no log table', run(b, c)[0], absent=['Live-data reporting'])

# Authentication: changed access check (existing code only); elevation and token handling
b, c = change_line('plugins/Foo/API.php', 'Piwik::checkUserHasViewAccess($idSite);',
                   'Piwik::checkUserHasWriteAccess($idSite);')
check('access check changed', run(b, c)[0], expect=[('Authentication and sessions', 'changed access check')])
b, c = change_line('plugins/Foo/API.php', 'Piwik::checkUserHasViewAccess($idSite);', 'return 1;')
check('access check removed', run(b, c)[0], expect=[('Authentication and sessions', 'changed access check')])
b, c = change_line('plugins/Foo/API.php', '$x = 1;', 'Piwik::checkUserHasViewAccess($idSite);')
check('access check added to existing method', run(b, c)[0],
      expect=[('Authentication and sessions', 'changed access check')])
for chk in ['if (Piwik::isUserHasWriteAccess($idSite)) {}', 'Piwik::hasUserSuperUserAccess();',
            '$this->access->checkUserHasSomeAdminAccess();', '$access->isUserHasSomeWriteAccess();',
            '$access->getRoleForSite($idSite);', '$access->reloadAccess();', 'Piwik::checkUserIsNotAnonymous();']:
    b, c = change_line('plugins/Foo/API.php', '$x = 1;', chk)
    check(f'access check form {chk[:40]}', run(b, c)[0],
          expect=[('Authentication and sessions', 'changed access check')])
newmethod = ({'plugins/Foo/API.php': '<?php\nclass API\n{\n}\n'},
             {'plugins/Foo/API.php': '<?php\nclass API\n{\n    public function add($idSite)\n    {\n'
                                     '        Piwik::checkUserHasWriteAccess($idSite);\n    }\n}\n'})
check('access check in a new method does not fire', run(*newmethod)[0],
      absent=[('Authentication and sessions', 'changed access check')])
check('access check in a new file does not fire',
      run({}, {'plugins/Foo/API.php': PHP_CLASS % 'Piwik::checkUserHasViewAccess($idSite);'})[0],
      absent=[('Authentication and sessions', 'changed access check')])
for t in ['Access::doAsSuperUser(function () {});', '$a->setSuperUserAccess(true);', '$t = $r["token_auth"];',
          '$m->createAppSpecificTokenAuth($l, $p, $d);', '$a = new SessionAuth();', '$v = new PasswordVerifier();']:
    b, c = change_line('plugins/Foo/Controller.php', '$x = 1;', t)
    check(f'elevation/token {t[:40]}', run(b, c)[0], expect=[('Authentication and sessions', 'super user elevation')])

# User-provided data: rows, "check"
b, c = change_line('plugins/Foo/Controller.php', '$x = 1;', "$n = Common::getRequestVar('name', '', 'string');")
fired, sig = run(b, c)
check('request parameter row -> check', fired, expect=[('User-provided data', 'input and sink rows')])
results.append((next(a['fires'] for a in sig if a['area'] == 'User-provided data') == 'check',
                'user-provided data fires "check"', [], {}))
b, c = change_line('plugins/Foo/templates/x.twig', 'a', '{{ value|raw }}', wrap='%s\n')
check('raw-html sink row -> check', run(b, c)[0], expect=[('User-provided data', 'input and sink rows')])

# Privacy: each identifier group
for t in ['$c = $r->getConsent();', 'if ($optOut) {}', '$dnt = new DoNotTrackHeaderChecker();',
          '$a = $this->anonymizeIp($ip);', '$id = $visit->getConfigId();', "$c = 'config_id';",
          '$api->deleteDataSubjects($v);', '$d = $retentionDays;', '$p->deleteLogsOlderThan($d);',
          "$s = 'delete_logs_enable';", '$p = new LogDataPurger();', '$s = $c->userIdSalt;',
          '$x = $isCookieless;', 'tracker.disableCookies();']:
    path = 'plugins/Foo/tracker.js' if t.startswith('tracker.') else 'plugins/Foo/Model.php'
    wrap = 'function f() {\n  %s\n}\n' if path.endswith('.js') else PHP_CLASS
    b, c = change_line(path, '$x = 1;' if wrap == PHP_CLASS else 'var x = 1;', t, wrap)
    check(f'privacy {t[:40]}', run(b, c)[0], expect=[('Privacy controls', 'consent, opt-out')])
# Privacy: outgoing requests and cookies
for path, t in [('plugins/Foo/Model.php', '$r = Http::sendHttpRequest($url, 10);'),
                ('plugins/Foo/Model.php', "$r = Http::sendHttpRequestBy('curl', $url, 10);"),
                ('plugins/Foo/Model.php', '$ok = Http::fetchRemoteFile($url, $destination);'),
                ('plugins/Foo/Model.php', '$r = Http::downloadChunk($url, $out, true);'),
                ('plugins/Foo/Model.php', '$ch = curl_init($url);'),
                ('plugins/Foo/Model.php', "setcookie('foo', '1', time() + 3600);"),
                ('plugins/Foo/Model.php', "$cookie = new Cookie('foo');"),
                ('plugins/Foo/Model.php', "Common::sendHeader('Set-Cookie: foo=1; Path=/');"),
                ('js/piwik.js', "setCookie('foo', 1, 3600, '/');"),
                ('plugins/Foo/javascripts/ui.js', "document.cookie = 'foo=1';")]:
    wrap = 'function f() {\n  %s\n}\n' if path.endswith('.js') else PHP_CLASS
    b, c = change_line(path, '$x = 1;' if wrap == PHP_CLASS else 'var x = 1;', t, wrap)
    check(f'privacy {t[:40]}', run(b, c)[0], expect=[('Privacy controls', 'outgoing request or cookie')])
for t in ['$r = $this->sendRequest($url);', '$c = $this->getCookieName();', '$v = $_COOKIE[$name];']:
    b, c = change_line('plugins/Foo/Model.php', '$x = 1;', t)
    check(f'privacy negative {t[:40]}', run(b, c)[0], absent=['Privacy controls'])
b, c = change_line('plugins/Foo/tests/Unit/HttpTest.php', '$x = 1;', '$r = Http::sendHttpRequest($url, 10);')
check('outgoing request in a test fires nothing', run(b, c)[0], absent=['Privacy controls'])
b, c = change_line('plugins/Foo/Model.php', '$x = 1;', '$c = $this->getConfigIdentifier();')
check('privacy: configIdentifier is not config id', run(b, c)[0], absent=[('Privacy controls', 'consent')])

# Extension surface: @api (method tag, class tag, removed line), untagged negative, events, Twig blocks
api_method = '<?php\nclass C\n{\n    /**\n     * @api\n     */\n    public function a()\n    {\n        %s\n    }\n\n' \
             '    public function b()\n    {\n        return 1;\n    }\n}\n'
b, c = change_line('core/C.php', 'return 1;', 'return 2;', api_method)
check('@api method body', run(b, c)[0], expect=[('Extension surface', '@api')])
untagged = ({'core/C.php': api_method % 'return 1;'},
            {'core/C.php': (api_method % 'return 1;').replace('    public function b()\n    {\n        return 1;',
                                                                '    public function b()\n    {\n        return 3;')})
check('untagged method in a class with an @api method', run(*untagged)[0], absent=[('Extension surface', '@api')])
api_class = '<?php\n/**\n * Foo.\n *\n * @api\n */\nabstract class C\n{\n    %s\n}\n'
b, c = change_line('core/C.php', 'public const X = 1;', 'public const X = 2;', api_class)
check('@api class member outside a function', run(b, c)[0], expect=[('Extension surface', '@api')])
attr = '<?php\n/**\n * @api\n */\n#[Attr]\nclass C\n{\n    %s\n}\n'
b, c = change_line('core/C.php', 'public $a = 1;', 'public $a = 2;', attr)
check('@api class with an attribute between docblock and class', run(b, c)[0], expect=[('Extension surface', '@api')])
b, c = change_line('core/C.php', 'public function gone() {}', '', api_class)
check('@api member removed', run(b, c)[0], expect=[('Extension surface', '@api')])
b, c = change_line('core/C.php', 'return 1;', 'return 2;', '<?php\n/**\n * Not tagged.\n */\nclass C\n{\n'
                   '    public function a()\n    {\n        %s\n    }\n}\n')
check('untagged class', run(b, c)[0], absent=['Extension surface'])
b, c = change_line('core/C.php', 'return 1;', 'return 1; // @api', '<?php\nclass C\n{\n    public function a()\n'
                   '    {\n        %s\n    }\n}\n')
check('@api in a code line is no tag', run(b, c)[0], absent=['Extension surface'])
for t in ["Piwik::postEvent('Foo.bar', [$x]);", "$this->eventDispatcher->postEvent('Foo.bar', []);"]:
    b, c = change_line('plugins/Foo/API.php', '$x = 1;', t)
    check(f'posted event {t[:30]}', run(b, c)[0], expect=[('Extension surface', 'posted events')])
b, c = change_line('plugins/Foo/templates/x.twig', '<p>a</p>', '{% block content %}<p>a</p>{% endblock %}',
                   wrap='%s\n')
check('twig block', run(b, c)[0], expect=[('Extension surface', 'Twig blocks')])

# Client contracts: signature change, status codes (setter and HttpCodeException throw), auth sources, hosts
sig_b = {'plugins/Foo/API.php': '<?php\nclass API\n{\n    public function get($idSite)\n    {\n'
                                '        return 1;\n    }\n}\n'}
sig_c = {'plugins/Foo/API.php': sig_b['plugins/Foo/API.php'].replace('get($idSite)', 'get(int $idSite)')}
check('API signature changed', run(sig_b, sig_c)[0], expect=[('Client contracts', 'signature')])
add_c = {'plugins/Foo/API.php': sig_b['plugins/Foo/API.php'].replace(
    '}\n}\n', '}\n\n    public function add()\n    {\n    }\n}\n')}
check('API method added is no signature change', run(sig_b, add_c)[0], absent=[('Client contracts', 'signature')])
core_exc = {'core/Http/BadRequestException.php':
            '<?php\nclass BadRequestException extends \\Exception implements HttpCodeException\n{\n}\n'}
for t in ['http_response_code(400);', 'Common::sendResponseCode(404);', '$r->setHttpStatus(403);',
          "throw new BadRequestException('x');", "throw new \\Piwik\\Http\\BadRequestException('x');"]:
    b, c = change_line('plugins/Foo/API.php', "throw new \\Exception('x');", t)
    check(f'status {t[:35]}', run({**core_exc, **b}, c)[0], expect=[('Client contracts', 'status code')])
b, c = change_line('plugins/Foo/API.php', "throw new \\Exception('x');", "throw new \\RuntimeException('x');")
check('status: exception without HTTP code', run({**core_exc, **b}, c)[0], absent=[('Client contracts', 'status')])
check('status: in a new file does not fire',
      run(core_exc, {'plugins/Foo/API.php': PHP_CLASS % "throw new BadRequestException('x');"})[0],
      absent=[('Client contracts', 'status')])
for t in ["$s = Common::getRequestVar('force_api_session', 0);", "$t = $_GET['token_auth'];",
          "$h = $config->General['trusted_hosts'];", 'Url::isValidHost($h);', "$c = $g['proxy_client_headers'];",
          "$c = $g['proxy_host_headers'];", "$c = $g['proxy_ips'];", '$ip = IP::getIpFromHeader();',
          '$ip = IP::getNonProxyIpFromHeader($d, $h);']:
    b, c = change_line('plugins/Foo/Controller.php', '$x = 1;', t)
    check(f'auth source/host {t[:35]}', run(b, c)[0], expect=[('Client contracts', 'authentication sources')])

# Direct core dependency use: plugin repository inside a core checkout
lock = json.dumps({'packages': [{'name': 'monolog/monolog', 'autoload': {'psr-4': {'Monolog\\': 'src/Monolog'}}},
                                {'name': 'twig/twig', 'autoload': {'psr-0': {'Twig_': 'lib/'},
                                                                   'psr-4': {'Twig\\': 'src/'}}}]})
plugin_base = {'plugin.json': '{"name": "Bar"}', 'Bar.php': PHP_CLASS % '$x = 1;'}
for t, expect in [('use Monolog\\Logger;', True), ('$l = new \\Monolog\\Logger("x");', True),
                  ('$t = new \\Twig\\Environment();', True), ('use Piwik\\Log;', False),
                  ('use Foo\\Monolog\\Logger;', False)]:
    change = {'Bar.php': (PHP_CLASS % t) if not t.startswith('use') else
              PHP_CLASS.replace('<?php\n', f'<?php\n{t}\n') % '$x = 1;'}
    fired = run(plugin_base, change, root_sub='plugins/Bar', extra={'composer.lock': lock})[0]
    if expect:
        check(f'vendor {t}', fired, expect=[('Direct core dependency use', 'composer namespaces')])
    else:
        check(f'vendor negative {t}', fired, absent=['Direct core dependency use'])
check('vendor: core repository never fires',
      run({'plugins/Foo/Foo.php': PHP_CLASS % '$x = 1;'},
          {'plugins/Foo/Foo.php': PHP_CLASS.replace('<?php\n', '<?php\nuse Monolog\\Logger;\n') % '$x = 1;'},
          extra={'composer.lock': lock})[0], absent=['Direct core dependency use'])

# Plugin repository paths are prefixed with plugins/<Name>/
fired = run({'plugin.json': '{"name": "Bar"}', 'Updates/1.0.php': '<?php\n', 'RecordBuilders/X.php': '<?php\n',
             'Columns/D.php': '<?php\n'},
            {'Updates/1.0.php': '<?php $a = 1;\n', 'RecordBuilders/X.php': '<?php $b = 1;\n',
             'Columns/D.php': '<?php $c = 1;\n'}, root_sub='plugins/Bar')[0]
check('plugin repository prefixes paths', fired, expect=[('Upgrade cost', 'update'), ('Archiving', 'plugin record'),
                                                         ('Tracking path', 'tracking')])

# ---------------------------------------------------------------- what never fires
b, c = change_line('core/Tracker/Visit.php', '// old comment', '// new comment')
check('comment-only change', run(b, c)[0], absent=['Tracking path'])
b = {'core/Tracker/Visit.php': '<?php\n/**\n * Doc.\n */\nclass V {}\n'}
c = {'core/Tracker/Visit.php': '<?php\n/**\n * Doc changed.\n *\n */\nclass V {}\n'}
check('docblock-only change', run(b, c)[0], absent=['Tracking path'])
b, c = change_line('core/Tracker/Visit.php', '$x = 1;', '$x = 2;')
check('code change in the same file fires', run(b, c)[0], expect=[('Tracking path', 'tracking')])
b, c = change_line('plugins/Foo/tests/Integration/ApiTest.php', '$x = 1;', 'Access::doAsSuperUser(function () {});')
check('test file lines fire nothing', run(b, c)[0], absent=['Authentication and sessions'])
b, c = change_line('plugins/Foo/vue/dist/Foo.umd.min.js', 'a', 'consent()', wrap='%s\n')
check('built file lines fire nothing', run(b, c)[0], absent=['Privacy controls'])
b, c = change_line('matomo.js', 'a', 'consent()', wrap='%s\n')
fired = run(b, c)[0]
check('root matomo.js: path signal only', fired, expect=[('Tracking path', 'tracking')], absent=['Privacy controls'])
b, c = change_line('plugins/Foo/README.md', 'a', 'Piwik::postEvent(', wrap='%s\n')
check('markdown fires nothing', run(b, c)[0], absent=['Extension surface'])

# ---------------------------------------------------------------- added after the real-commit sweep
check('twig block in a new template does not fire',
      run({}, {'plugins/Foo/templates/new.twig':
                   '{% extends "admin.twig" %}\n{% block content %}x{% endblock %}\n'})[0],
      absent=[('Extension surface', 'Twig')])
check('event posted in a new method does not fire',
      run({'plugins/Foo/API.php': '<?php\nclass API\n{\n}\n'},
          {'plugins/Foo/API.php': "<?php\nclass API\n{\n    public function add()\n    {\n"
                                  "        Piwik::postEvent('Foo.add');\n    }\n}\n"})[0],
      absent=[('Extension surface', 'posted events')])
b, c = change_line('plugins/Foo/API.php', "Piwik::postEvent('Foo.a', []);", '$x = 1;')
check('removed posted event fires', run(b, c)[0], expect=[('Extension surface', 'posted events')])
exc_b = {'core/Exception/E.php': '<?php\nclass E extends Exception\n{\n}\n'}
exc_c = {'core/Exception/E.php': '<?php\nuse Piwik\\Http\\HttpCodeException;\n'
                                 'class E extends Exception implements HttpCodeException\n{\n}\n'}
check('exception class gains an HTTP code', run(exc_b, exc_c)[0], expect=[('Client contracts', 'status code')])
b, c = change_line('plugins/Foo/API.php', "$ex = new \\Exception('x');", "$ex = new BadRequestException('x');")
check('status exception created without throw', run({**core_exc, **b}, c)[0],
      expect=[('Client contracts', 'status code')])
for t in ['$v = StaticContainer::get(PasswordVerifier::class);', '$r = new PasswordResetter();',
          '$this->processPasswordChange($login);', '$this->confirmCurrentUserPassword($p);',
          '$h = password_hash($p, PASSWORD_BCRYPT);', '$c = new PasswordStrengthChecker();',
          '$p = new \\Piwik\\Auth\\Password();']:
    b, c = change_line('plugins/UsersManager/Controller.php', '$x = 1;', t)
    check(f'password {t[:40]}', run(b, c)[0], expect=[('Authentication and sessions', 'password')])
b, c = change_line('plugins/UsersManager/Controller.php', '$x = 1;', "$label = 'Password';")
check('password: a plain label does not fire', run(b, c)[0], absent=['Authentication and sessions'])
b, c = change_line('plugins/CoreHome/javascripts/dataTable.spec.js', 'a', 'b', wrap='%s\n')
check('spec.js does not fire report processing', run(b, c)[0], absent=['Report processing'])

for p, area in [('plugins/TwoFactorAuth/vue/dist/umd.metadata.json', 'Authentication and sessions'),
                ('plugins/Login/stylesheets/login.less', 'Authentication and sessions'),
                ('plugins/Login/images/logo.png', 'Authentication and sessions')]:
    b, c = {p: 'a\n'}, {p: 'b\n'}
    check(f'generated or style file {p}', run(b, c)[0], absent=[area])
b, c = {'plugins/Login/templates/login.twig': 'a\n'}, {'plugins/Login/templates/login.twig': 'b\n'}
check('login template still fires', run(b, c)[0], expect=[('Authentication and sessions', 'authentication code')])

for p in ['plugins/LoginLdap/plugin.json', 'plugins/LoginLdap/phpstan.neon', 'plugins/LoginLdap/config/test.php']:
    check(f'metadata or test config {p}', run({p: 'a\n'}, {p: 'b\n'})[0], absent=['Authentication and sessions'])

check('committed node_modules vue dist is a dependency', planned(['node_modules/vue/dist/vue.global.js']),
      expect=[('Dependency updates', 'lock files')])
b, c = {'node_modules/vue/dist/vue.global.js': 'a\n'}, {'node_modules/vue/dist/vue.global.js': 'b\n'}
check('committed node_modules vue dist change fires', run(b, c)[0], expect=[('Dependency updates', 'lock files')])

b = {'core/Tracker/Visit.php': '<?php\n$sql = "SELECT 1\n-- old note\n";\n'}
c = {'core/Tracker/Visit.php': '<?php\n$sql = "SELECT 1\n";\n'}
check('removed line starting with "-- " is not a file header', run(b, c)[0], expect=[('Tracking path', 'tracking')])
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, 'core'))
    git(d, 'init', '-q'); git(d, 'config', 'user.email', 't@t'); git(d, 'config', 'user.name', 't')
    git(d, 'config', 'commit.gpgsign', 'false')
    os.makedirs(os.path.join(d, 'plugins/Foo/RecordBuilders'))
    with open(os.path.join(d, 'plugins/Foo/RecordBuilders/data.bin'), 'wb') as fh:
        fh.write(b'\x00\x01')
    git(d, 'add', '-A'); git(d, 'commit', '-qm', 'base')
    with open(os.path.join(d, 'plugins/Foo/RecordBuilders/data.bin'), 'wb') as fh:
        fh.write(b'\x00\x02')
    git(d, 'commit', '-qam', 'change')
    sig = inv.risk_signals(d, 'HEAD~1', 'HEAD', inv.inventory(d, 'HEAD~1', 'HEAD'))
    check('changed binary file fires its path signal', {a['area']: {h['signal'] for h in a['hits']} for a in sig
                                                         if a['fires']}, expect=[('Archiving', 'plugin record')])

# Shared query building fires Archiving and Live-data
for p in ['core/Segment.php', 'core/Segment/SegmentExpression.php', 'core/DataAccess/LogQueryBuilder.php',
          'core/DataAccess/LogQueryBuilder/JoinGenerator.php', 'core/DataAccess/LogAggregator.php']:
    check(f'shared query building {p}', planned([p]),
          expect=[('Archiving', 'engine paths'), ('Live-data reporting', 'shared with archiving')])
check('engine-only path does not fire Live-data', planned(['core/DataAccess/ArchiveWriter.php']),
      absent=['Live-data reporting'])
dec = ('<?php\nclass D extends \\Piwik\\DataAccess\\LogQueryBuilder\n{\n    public function f()\n    {\n'
       '        %s\n    }\n}\n')
b, c = change_line('plugins/SegmentEditor/SegmentQueryDecorator.php', 'return 1;', 'return 2;', dec)
check('class extending LogQueryBuilder', run(b, c)[0], expect=[('Live-data reporting', 'extending')])
b, c = change_line('plugins/Foo/Archiver/LogAggregator.php', 'return 1;', 'return 2;',
                   dec.replace('LogQueryBuilder', 'LogAggregator'))
check('LogAggregator subclass in plugin record code is archiving only', run(b, c)[0],
      expect=[('Archiving', 'plugin record')], absent=['Live-data reporting'])
b, c = change_line('plugins/Actions/Segment.php', 'return 1;', 'return 2;',
                   dec.replace('\\Piwik\\DataAccess\\LogQueryBuilder', '\\Piwik\\Plugin\\Segment'))
check('segment metadata class does not fire Live-data', run(b, c)[0], absent=['Live-data reporting'])

# Tracking code outside tracking paths: Tracker.* listeners and request-set processing
plugin_main = ("<?php\nclass Foo extends \\Piwik\\Plugin\n{\n    public function registerEvents()\n    {\n"
               "        return [\n            'Tracker.newConversionInformation' => 'onConversion',\n"
               "            'Tracker.isExcludedVisit' => ['function' => 'checkExcluded', 'after' => true],\n"
               "            'API.getReportMetadata.end' => 'onMetadata',\n        ];\n    }\n\n"
               "    public function onConversion($c)\n    {\n        %s\n    }\n\n"
               "    public function checkExcluded($e)\n    {\n        %s\n    }\n\n"
               "    public function onMetadata($r)\n    {\n        %s\n    }\n}\n")
base = {'plugins/Foo/Foo.php': plugin_main % ('$a = 1;', '$b = 1;', '$c = 1;')}
check('Tracker listener (string form)',
      run(base, {'plugins/Foo/Foo.php': plugin_main % ('$a = 2;', '$b = 1;', '$c = 1;')})[0],
      expect=[('Tracking path', 'Tracker event listener')])
check('Tracker listener (array form)',
      run(base, {'plugins/Foo/Foo.php': plugin_main % ('$a = 1;', '$b = 2;', '$c = 1;')})[0],
      expect=[('Tracking path', 'Tracker event listener')])
check('non-Tracker listener does not fire',
      run(base, {'plugins/Foo/Foo.php': plugin_main % ('$a = 1;', '$b = 1;', '$c = 2;')})[0],
      absent=['Tracking path'])
check('new Tracker listener registration fires',
      run(base, {'plugins/Foo/Foo.php': (plugin_main % ('$a = 1;', '$b = 1;', '$c = 1;')).replace(
          "'API.getReportMetadata.end' => 'onMetadata',", "'Tracker.end' => 'onMetadata',")})[0],
      expect=[('Tracking path', 'Tracker event listener')])
b, c = change_line('plugins/Foo/Queue/Processor.php', '$x = 1;', '$x = 2;',
                   '<?php\nuse Piwik\\Tracker\\RequestSet;\n' + PHP_CLASS[6:])
check('request set processing', run(b, c)[0], expect=[('Tracking path', 'request set')])
b, c = change_line('plugins/Foo/Reports.php', '$x = 1;', '$x = 2;',
                   '<?php\nuse Piwik\\Tracker;\n' + PHP_CLASS[6:].replace('%s', '$t = new Tracker(); %s'))
check('new Tracker() alone does not fire', run(b, c)[0], absent=['Tracking path'])

# Upgrade cost: a log dimension's column definition; update-file invalidation is not Archiving's
dim = '<?php\nclass D extends VisitDimension\n{\n    %s\n}\n'
b, c = change_line('plugins/Foo/Columns/Bar.php', "protected $columnType = 'VARCHAR(100) NULL';",
                   "protected $columnType = 'VARCHAR(255) NULL';", dim)
check('changed columnType', run(b, c)[0], expect=[('Upgrade cost', 'log dimension column')])
check('new dimension with columnType',
      run({}, {'plugins/Foo/Columns/New.php': dim % "protected $columnType = 'INT NULL';"})[0],
      expect=[('Upgrade cost', 'log dimension column')])
b, c = change_line('plugins/Foo/Columns/Bar.php', "protected $columnName = 'a';", "protected $columnName = 'b';", dim)
check('columnName alone does not fire Upgrade cost', run(b, c)[0], absent=['Upgrade cost'])
b, c = change_line('core/Updates/6.0.0.php', '$x = 1;', '$i->markArchivesAsInvalidated([1], [], "day");')
fired = run(b, c)[0]
check('invalidation in an update file is Upgrade cost, not Archiving', fired,
      expect=[('Upgrade cost', 'update files')], absent=[('Archiving', 'invalidation')])

# Data deletion: delete statements and calls (update files too), and changed lines inside uninstall()
for t in ['$sql = "DELETE FROM " . $table . " WHERE idsite = ?";', "Db::query('TRUNCATE TABLE ' . $table);",
          "Db::exec('DROP TABLE IF EXISTS `' . $table . '`');", "Option::delete('Foo.setting');",
          "Option::deleteLike('Foo.%');", '$this->dao->deleteAllRows();', "Db::dropTables(['foo']);",
          'Db::dropAllTables();']:
    b, c = change_line('plugins/Foo/Model.php', '$x = 1;', t)
    check(f'data deletion {t[:40]}', run(b, c)[0], expect=[('Data deletion', 'delete, truncate or drop')])
b, c = change_line('plugins/Foo/Model.php', '$sql = "DELETE FROM t WHERE idsite = ?";', '$sql = "DELETE FROM t";')
check('data deletion: changed delete condition', run(b, c)[0], expect=[('Data deletion', 'delete, truncate or drop')])
b, c = change_line('core/Updates/6.0.0.php', '$x = 1;', "Option::deleteLike('Foo.%');")
check('delete in an update file fires Data deletion too', run(b, c)[0],
      expect=[('Data deletion', 'delete, truncate or drop'), ('Upgrade cost', 'update files')])
for t in ['$this->delete($idGoal);', '$model->deleteGoal($idSite, $idGoal);', '$isDeleted = true;']:
    b, c = change_line('plugins/Foo/Model.php', '$x = 1;', t)
    check(f'data deletion negative {t[:40]}', run(b, c)[0], absent=['Data deletion'])
b, c = change_line('plugins/Foo/tests/Integration/ModelTest.php', '$x = 1;', "Db::query('DELETE FROM t');")
check('delete in a test fires nothing', run(b, c)[0], absent=['Data deletion'])
plugin_setup = ('<?php\nclass Foo extends \\Piwik\\Plugin\n{\n    public function install()\n    {\n'
                '        %s\n    }\n\n    public function uninstall()\n    {\n        %s\n    }\n}\n')
base = {'plugins/Foo/Foo.php': plugin_setup % ('$a = 1;', '$b = 1;')}
check('changed line inside uninstall()',
      run(base, {'plugins/Foo/Foo.php': plugin_setup % ('$a = 1;', '$b = 2;')})[0],
      expect=[('Data deletion', 'plugin uninstall')])
check('changed line inside install() does not fire',
      run(base, {'plugins/Foo/Foo.php': plugin_setup % ('$a = 2;', '$b = 1;')})[0], absent=['Data deletion'])
check('new uninstall() fires',
      run({'plugins/Foo/Foo.php': '<?php\nclass Foo extends \\Piwik\\Plugin\n{\n}\n'}, base)[0],
      expect=[('Data deletion', 'plugin uninstall')])
check('removed uninstall() fires',
      run(base, {'plugins/Foo/Foo.php': '<?php\nclass Foo extends \\Piwik\\Plugin\n{\n}\n'})[0],
      expect=[('Data deletion', 'plugin uninstall')])
check('uninstall() in a test fires nothing',
      run({'plugins/Foo/tests/Fixtures/Foo.php': base['plugins/Foo/Foo.php']},
          {'plugins/Foo/tests/Fixtures/Foo.php': plugin_setup % ('$a = 1;', '$b = 2;')})[0], absent=['Data deletion'])

# Docblock tags: added or removed tags fire, per area; moved tags, code comments and tests do not
def tagged(tags, name='a', body='return 1;', class_tags=''):
    doc = ''.join(f'     * {t}\n' for t in tags)
    return (f'<?php\n/**\n * Foo.\n{class_tags} */\nclass C\n{{\n    /**\n     * Does it.\n{doc}     */\n'
            f'    public function {name}()\n    {{\n        {body}\n    }}\n}}\n')


def tags(path, before, after):
    return run({path: before}, {path: after})


API, CORE = 'plugins/Foo/API.php', 'core/C.php'
TAG_AREAS = ['Extension surface', 'Client contracts', 'Authentication and sessions', 'User-provided data']
check('@api removed from a method', tags(CORE, tagged(['@api']), tagged([]))[0],
      expect=[('Extension surface', '@api tag removed')])
check('@api removed from a class', tags(CORE, tagged([], class_tags=' * @api\n'), tagged([]))[0],
      expect=[('Extension surface', '@api tag removed')])
check('@api removed in API.php is not extension surface', tags(API, tagged(['@api']), tagged([]))[0],
      absent=[('Extension surface', '@api tag removed')])
for tag in ['@internal', '@ignore']:
    check(f'{tag} added to an @api method', tags(CORE, tagged(['@api']), tagged(['@api', tag]))[0],
          expect=[('Extension surface', '@internal or @ignore added')])
    check(f'{tag} added to a method of an @api class',
          tags(CORE, tagged([], class_tags=' * @api\n'), tagged([tag], class_tags=' * @api\n'))[0],
          expect=[('Extension surface', '@internal or @ignore added')])
    check(f'{tag} added to an untagged method', tags(CORE, tagged([]), tagged([tag]))[0], absent=TAG_AREAS)
check('@internal on a new method', tags(CORE, '<?php\nclass C\n{\n}\n', tagged(['@api', '@internal']))[0],
      absent=[('Extension surface', '@internal or @ignore added')])
for tag in ['@ignore', '@hideExceptForSuperUser']:
    check(f'{tag} added to an existing API method', tags(API, tagged([]), tagged([tag]))[0],
          expect=[('Client contracts', 'added to an existing API method')])
    check(f'{tag} on a new API method', tags(API, tagged([]), tagged([tag], name='b'))[0],
          absent=[('Client contracts', 'added to an existing API method')])
    check(f'{tag} removed is no client contract', tags(API, tagged([tag]), tagged([]))[0],
          absent=[('Client contracts', 'added to an existing API method')])
EMPTY = '<?php\n/**\n * Foo.\n */\nclass C\n{\n}\n'
for tag, area in [('@ignore', 'Authentication and sessions'), ('@hideExceptForSuperUser', 'Authentication and sessions'),
                  ('@unsanitized', 'User-provided data')]:
    check(f'API method deleted with its {tag}', tags(API, tagged([tag]), EMPTY)[0], absent=[(area, tag)])
check('@api method deleted is no removed tag', tags(CORE, tagged(['@api']), EMPTY)[0],
      absent=[('Extension surface', '@api tag removed')])
check('@ignore removed from an API method', tags(API, tagged(['@ignore']), tagged([]))[0],
      expect=[('Authentication and sessions', '@ignore removed')])
check('@ignore added is no authentication change', tags(API, tagged([]), tagged(['@ignore']))[0],
      absent=['Authentication and sessions'])
check('@hideExceptForSuperUser added', tags(API, tagged([]), tagged(['@hideExceptForSuperUser']))[0],
      expect=[('Authentication and sessions', '@hideExceptForSuperUser')])
check('@hideExceptForSuperUser removed', tags(API, tagged(['@hideExceptForSuperUser']), tagged([]))[0],
      expect=[('Authentication and sessions', '@hideExceptForSuperUser')])
check('@ignore removed outside API.php', tags(CORE, tagged(['@ignore']), tagged([]))[0], absent=TAG_AREAS)
for before, after, what in [([], ['@unsanitized'], 'added'), (['@unsanitized'], [], 'removed')]:
    fired, sig = tags(API, tagged(before), tagged(after))
    check(f'@unsanitized {what}', fired, expect=[('User-provided data', '@unsanitized')])
    results.append((next(a['fires'] for a in sig if a['area'] == 'User-provided data') is True,
                    f'@unsanitized {what} fires without a row to judge', ['fires != True'], fired))
check('@unsanitized outside API.php', tags(CORE, tagged([]), tagged(['@unsanitized']))[0], absent=TAG_AREAS)
api_class = '<?php\nclass API extends \\Piwik\\Plugin\\API\n{\n    %s\n}\n'
fired, sig = tags(API, api_class % '', api_class % 'protected $autoSanitizeInputParams = false;')
check('autoSanitizeInputParams turned off', fired, expect=[('User-provided data', 'input sanitising')])
results.append((next(a['fires'] for a in sig if a['area'] == 'User-provided data') is True,
                'autoSanitizeInputParams fires without a row to judge', ['fires != True'], fired))
check('autoSanitizeInputParams outside API.php',
      tags(CORE, api_class % '', api_class % 'protected $autoSanitizeInputParams = false;')[0],
      absent=['User-provided data'])
for tag in ['@api', '@internal', '@ignore', '@hideExceptForSuperUser', '@unsanitized']:
    for p in [API, CORE]:
        check(f'{tag} moved within its docblock ({p})',
              tags(p, tagged([tag, '@return int']), tagged(['@return int', '', tag + ' since 5.0']))[0],
              absent=TAG_AREAS)
check('// @api comment is no tag', tags(CORE, tagged([], body='// @api\n        return 1;'), tagged([]))[0],
      absent=TAG_AREAS)
check('tags mentioned in docblock text are no tags',
      tags(API, tagged(['Not @ignore, not @unsanitized.']), tagged([]))[0], absent=TAG_AREAS)
check('@hide and @deprecated are not read', tags(API, tagged([]), tagged(['@hide', '@deprecated']))[0],
      absent=TAG_AREAS)
for p in ['plugins/Foo/tests/Fixtures/API.php', 'tests/PHPUnit/Framework/Mock/API.php']:
    for before, after in [(['@api', '@ignore'], []), ([], ['@ignore', '@hideExceptForSuperUser', '@unsanitized'])]:
        check(f'tags changed in a test file {p}', tags(p, tagged(before), tagged(after))[0], absent=TAG_AREAS)
fired, sig = tags(API, tagged(['@ignore']), tagged([]))
auth = next(a for a in sig if a['area'] == 'Authentication and sessions')
results.append((auth['hits'][0]['at'] == [f'{API}:9 (removed)'] and auth['files'] == [API],
                'tag hit names the tag line and its file', [str(auth)], fired))
results.append(('Authentication and sessions' not in planned([API]), 'tags are not evaluated while planning', [], {}))

# Areas a profile adds (`risk_areas`): the root's apply to every change, a plugin's to changes in that plugin
def added(sig):
    return {a['area']: a['fires'] for a in sig if a.get('added')}


RISKS = ('### %s\n\nSignals: %s\n\nScope.\n\n| Level | When | Expected tests and evidence |\n| --- | --- | --- |\n'
         '| medium | Changes it | A test |\n')
PROFILE = '```matomo-skills\nrisk_areas:\n  - RISKS.md\n```\n'
root_area = {'AGENTS.md': PROFILE, 'RISKS.md': RISKS % ('Billing', '`core/Usage.php`, `plugins/*/Licensing/**`')}
plugin_area = {'plugins/Foo/AGENTS.md': PROFILE, 'plugins/Foo/RISKS.md': RISKS % ('Quotas', '`Limits/**`')}


def php(*paths):
    return {p: '<?php\n$x = 1;\n' for p in paths}, {p: '<?php\n$x = 2;\n' for p in paths}


b, c = php('core/Usage.php')
fired, sig = run({**root_area, **b}, c)
check('added area: signal hit', fired, expect=[('Billing', 'Signals paths')])
billing = next(a for a in sig if a['area'] == 'Billing')
results.append((billing.get('added') is True and billing['defined_in'] == 'RISKS.md'
                and billing['files'] == ['core/Usage.php'], 'added area is marked added, with its file',
                ['not marked'], fired))
results.append(([a['area'] for a in sig][:-1] == [a for a, _, _ in inv.RISK_SIGNALS],
                'added areas follow the core areas', ['order'], fired))
b, c = php('core/Other.php', 'plugins/Foo/tests/Licensing/XTest.php')
fired, sig = run({**root_area, **b}, c)
results.append((added(sig) == {'Billing': False}, 'added area: listed without a hit, tests do not fire',
                [str(added(sig))], fired))
b, c = php('plugins/Foo/Licensing/Check.php', 'plugins/Foo/Limits/Quota.php')
fired, sig = run({**root_area, **plugin_area, **b}, c)
results.append((added(sig) == {'Billing': True, 'Quotas': True}, 'root and plugin areas add up', [str(added(sig))],
                fired))
quotas = next(a for a in sig if a['area'] == 'Quotas')
results.append((quotas['defined_in'] == 'plugins/Foo/RISKS.md' and quotas['files'] == ['plugins/Foo/Limits/Quota.php'],
                "plugin area: globs relative to the plugin's AGENTS.md", [str(quotas)], fired))
b, c = php('plugins/Bar/Limits/Quota.php', 'Limits/Quota.php')
fired, sig = run({**plugin_area, **b}, c)
results.append((added(sig) == {}, 'plugin area does not apply to another plugin or to core', [str(added(sig))], fired))
b, c = php('plugins/Foo/API.php', 'plugins/Bar/Limits/Quota.php')
fired, sig = run({**plugin_area, **b}, c)
results.append((added(sig) == {'Quotas': False}, "plugin area does not fire on another plugin's files",
                [str(added(sig))], fired))
b, c = php('Licensing/Check.php', 'Limits/Quota.php')
fired, sig = run({'plugin.json': '{"name": "Foo"}', 'AGENTS.md': PROFILE, 'RISKS.md': RISKS % ('Quotas', '`Limits/**`'),
                  **b}, c, root_sub='plugins/Foo',
                 extra={'core/Version.php': '<?php\n', **root_area})
results.append((added(sig) == {'Billing': True, 'Quotas': True}, 'plugin repository: root and own areas',
                [str(added(sig))], fired))
b, c = php('core/Usage.php')
fired, sig = run({**root_area, 'RISKS.md': RISKS % ('archiving', '`core/Usage.php`') + RISKS % ('Billing', '`core/**`'),
                  **b}, c)
results.append((added(sig) == {'Billing': True} and [a['area'] for a in sig].count('Archiving') == 1,
                'area named like a core area is left out', [str(added(sig))], fired))
fired, sig = run({**root_area, 'RISKS.md': '### Billing\n\nNo signals.\n', **b}, c)
results.append((added(sig) == {}, 'invalid risk area file is left out', [str(added(sig))], fired))
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, 'core'))
    write(d, {**root_area, **plugin_area})
    sig = inv.risk_signals(d, None, None, None, ['plugins/Foo/Limits/Quota.php', 'core/Usage.php'])
    results.append((added(sig) == {'Billing': True, 'Quotas': True}, 'added areas in planned mode', [str(added(sig))],
                    {}))

# files: every changed file of a fired area, untruncated and without line numbers
many = {f'plugins/Foo/RecordBuilders/R{i}.php': '<?php\n$x = %d;\n' % i for i in range(inv.HIT_LIMIT + 2)}
fired, sig = run({k: '<?php\n' for k in many}, many)
arch = next(a for a in sig if a['area'] == 'Archiving')
results.append((arch['files'] == sorted(many), 'files lists every hit file untruncated', ['files mismatch'], fired))

# Host repository: Matomo core vendored in a tracked `app/`; core's patterns see `app/` stripped, output keeps
# repository paths, host code keeps its own paths.
INV = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'inventory.py')
HOST_BASE = {'app/core/Version.php': "<?php\nfinal class Version\n{\n    const VERSION = '5.4.0';\n}\n",
             'composer.json': '{"require": {"php": ">=7.2"}}'}


def host(base, change, planned_root=None):
    """(fired, signals, rows, repo) for a change in a host repository; the repository is removed afterwards, so
    callers that need it pass a callback through `planned_root` instead."""
    with tempfile.TemporaryDirectory() as d:
        git(d, 'init', '-q')
        git(d, 'config', 'user.email', 't@t'); git(d, 'config', 'user.name', 't')
        git(d, 'config', 'commit.gpgsign', 'false')
        write(d, {**HOST_BASE, **base})
        git(d, 'add', '-A'); git(d, 'commit', '-qm', 'base')
        write(d, change)
        git(d, 'add', '-A'); git(d, 'commit', '-qm', 'change')
        rows = inv.inventory(d, 'HEAD~1', 'HEAD')
        sig = inv.risk_signals(d, 'HEAD~1', 'HEAD', rows)
        extra = planned_root(d) if planned_root else None
    return {a['area']: {h['signal'] for h in a['hits']} for a in sig if a['fires']}, sig, rows, extra


def area(sig, name):
    return next(a for a in sig if a['area'] == name)


def cli(root, *args):
    out = subprocess.run([sys.executable, INV, '--root', root, *args], capture_output=True, text=True)
    return out.returncode, out.stdout


for path, area_name, signal in [('app/core/ArchiveProcessor/Loader.php', 'Archiving', 'engine paths'),
                                ('app/plugins/Foo/RecordBuilders/R.php', 'Archiving', 'plugin record code'),
                                ('app/core/Updates/6.0.0.php', 'Upgrade cost', 'update files'),
                                ('app/piwik.php', 'Tracking path', 'tracking paths'),
                                ('app/js/piwik.js', 'Tracking path', 'tracking paths'),
                                ('app/core/Plugin/Dimension/VisitDimension.php', 'Tracking path', 'tracking paths'),
                                ('app/plugins/PrivacyManager/Config.php', 'Privacy controls', 'privacy plugin')]:
    b, c = php(path)
    fired, sig, _, _ = host(b, c)
    check(f'host: {path} fires {area_name}', fired, expect=[(area_name, signal)])
    results.append((area(sig, area_name)['files'] == [path], f'host: {path} reported as repository path',
                    [str(area(sig, area_name))], fired))
b, c = change_line('app/core/Updates/6.0.0.php', '$x = 1;', '$i->markArchivesAsInvalidated([1], [], "day");')
check('host: invalidation in a core update file is not Archiving', host(b, c)[0],
      expect=[('Upgrade cost', 'update files')], absent=[('Archiving', 'invalidation')])
b, c = change_line('app/plugins/Foo/Model.php', '$x = 1;', "Db::query('DELETE FROM t');")
fired, sig, _, _ = host(b, c)
check('host: line signal in core', fired, expect=[('Data deletion', 'delete, truncate or drop')])
results.append((area(sig, 'Data deletion')['hits'][0]['at'] == ['app/plugins/Foo/Model.php:6'],
                'host: line hit names the repository path', [str(area(sig, 'Data deletion'))], fired))
b, c = change_line('app/plugins/Foo/tests/Integration/ModelTest.php', '$x = 1;', "Db::query('DELETE FROM t');")
check('host: delete in a core test fires nothing', host(b, c)[0], absent=['Data deletion'])
b, c = php('app/tests/PHPUnit/Framework/Fixture.php')
check('host: core test framework matches a tests/ glob', host(b, c)[0],
      expect=[('Extension surface', 'DI definitions')])
b, c = php('app/composer.lock', 'app/libs/Foo/Bar.php')
fired, sig, _, _ = host(b, c)
results.append((area(sig, 'Dependency updates')['files'] == ['app/composer.lock', 'app/libs/Foo/Bar.php'],
                "host: core's lock file and libs", [str(area(sig, 'Dependency updates'))], fired))

fired, sig, _, _ = host({'app/matomo.js': 'var a = 1;\n'}, {'app/matomo.js': 'var a = document.cookie;\n'})
check("host: core's built tracker fires its path, not its lines", fired, expect=[('Tracking path', 'tracking paths')],
      absent=['Privacy controls'])
fired, sig, _, _ = host({'app/plugins/Foo/vue/dist/x.js': 'var a = 1;\n'},
                        {'app/plugins/Foo/vue/dist/x.js': 'var a = document.cookie; window.location = 1;\n'})
results.append((not any(a['fires'] for a in sig), "host: a core plugin's vue/dist is no code", [str(fired)], fired))


def worktree(d):
    write(d, {'app/core/Updates/6.0.0.php': PHP_CLASS % '$x = 2;', 'classes/Foo.php': PHP_CLASS % "$y = $_GET['a'];"})
    rows = inv.inventory(d, 'HEAD', None)
    return rows, inv.risk_signals(d, 'HEAD', None, rows)


b, c = php('app/core/Updates/6.0.0.php', 'classes/Foo.php')
_, _, _, (rows, sig) = host(b, c, worktree)
results.append((area(sig, 'Upgrade cost')['files'] == ['app/core/Updates/6.0.0.php']
                and [(r['kind'], r['path']) for r in rows['inputs']] == [('superglobal', 'classes/Foo.php')],
                'host: working tree against a base', [str(rows['inputs']), str(area(sig, 'Upgrade cost'))], {}))
b, c = change_line('classes/Foo.php', '$x = 1;', "$y = $_SERVER['HTTP_X'];")
fired, sig, rows, _ = host(b, c)
results.append(([(r['kind'], r['path']) for r in rows['inputs']] == [('superglobal', 'classes/Foo.php')]
                and fired.get('User-provided data') and area(sig, 'User-provided data')['files'] == ['classes/Foo.php'],
                'host: host code superglobal is an input row with its repository path', [str(rows['inputs'])], fired))
b, c = change_line('app/vendor/foo/bar/Baz.php', '$x = 1;', "$y = $_SERVER['HTTP_X'];")
fired, sig, rows, _ = host(b, c)
results.append((rows['inputs'] == [], "host: core's vendor directory is excluded", [str(rows['inputs'])], fired))

twig = '{% block content %}\n<p>%s</p>\n{% endblock %}\n'
render = PHP_CLASS % "return $this->renderTemplate('@Foo/bar');"
b = {'app/plugins/Foo/templates/bar.twig': twig.replace('%s', 'a'), 'classes/Render.php': render}
fired, sig, rows, _ = host(b, {'app/plugins/Foo/templates/bar.twig': twig.replace('%s', 'b')})
beh = [(r['kind'], r['path'], r['text'], r['callers']) for r in rows['behaviour']]
results.append((beh == [('changed-template', 'app/plugins/Foo/templates/bar.twig', '@Foo/bar', ['classes/Render.php:6'])],
                'host: core template row with repository paths and host callers', [str(beh)], fired))
api = '<?php\nclass API extends \\Piwik\\Plugin\\API\n{\n    public function getX()\n    {\n        return %s;\n    }\n}\n'
b = {'app/plugins/Foo/API.php': api % '1', 'classes/Client.php': PHP_CLASS % "Request::processRequest('Foo.getX');"}
fired, sig, rows, _ = host(b, {'app/plugins/Foo/API.php': api % '2'})
beh = [(r['path'], r['text'], r['callers']) for r in rows['behaviour']]
results.append((beh == [('app/plugins/Foo/API.php', 'getX', ['classes/Client.php:6'])],
                'host: core API method lists callers by its HTTP API name', [str(beh)], fired))
vue = '<template>\n  <p>%s</p>\n</template>\n'
b = {'app/plugins/Foo/vue/src/Bar/Bar.vue': vue % 'a',
     'app/plugins/Foo/templates/x.twig': '<div vue-entry="Foo.Bar"></div>\n'}
fired, sig, rows, _ = host(b, {'app/plugins/Foo/vue/src/Bar/Bar.vue': vue % 'b'})
beh = [(r['kind'], r['path'], r['callers']) for r in rows['behaviour']]
results.append((beh == [('changed-component', 'app/plugins/Foo/vue/src/Bar/Bar.vue', ['app/plugins/Foo/templates/x.twig:1'])],
                'host: core Vue component mounted by name', [str(beh)], fired))
log_table = '<?php\nclass T extends LogTable\n{\n}\n'
b, c = php('app/plugins/Foo/Foo.php')
fired, sig, rows, _ = host({**b, 'app/plugins/Foo/LogTable/T.php': log_table}, c)
stored = [(r['path'], r['via']) for r in rows['stored']]
results.append((stored == [('app/plugins/Foo/LogTable/T.php', 'component-log-table')],
                "host: a core plugin's LogTable classes", [str(stored)], fired))

# --root app resolves from the host repository and gives the same output as --root .
b, c = change_line('app/core/Updates/6.0.0.php', '$x = 1;', "$y = $_GET['a'];")
fired, sig, rows, (dot, app_, planned_dot, planned_app) = host(
    {**b, 'classes/Foo.php': PHP_CLASS % '$x = 1;'}, {**c, 'classes/Foo.php': PHP_CLASS % "$y = $_SERVER['X'];"},
    lambda d: (cli(d, '--base', 'HEAD~1', '--head', 'HEAD'), cli(os.path.join(d, 'app'), '--base', 'HEAD~1', '--head', 'HEAD'),
               cli(d, '--planned', 'app/core/Archive.php', 'classes/X.php'),
               cli(os.path.join(d, 'app'), '--planned', 'core/Archive.php', '../classes/X.php')))
results.append((dot[0] == 0 and dot == app_ and json.loads(dot[1])['counts']['inputs'] == 2,
                'host: --root app equals --root .', [dot[1][:300], app_[1][:300]], fired))
results.append((planned_dot[0] == 0 and planned_dot == planned_app
                and area(json.loads(planned_dot[1])['risk_signals'], 'Archiving')['files'] == ['app/core/Archive.php'],
                'host: --planned paths are relative to --root as given', [planned_dot[1][:300], planned_app[1][:300]],
                {}))

# --root at a plugin directory of the host resolves from the host repository too, with or without plugin.json
b, c = php('app/core/Archive.php')
_, _, _, (core_plugin, core_plugin_diff, host_plugin) = host(
    {**b, 'app/plugins/CoreHome/CoreHome.php': '<?php\n', 'plugins/WordPress/plugin.json': '{"name": "WordPress"}'},
    c,
    lambda d: (cli(os.path.join(d, 'app', 'plugins', 'CoreHome'), '--planned', 'RecordBuilders/R.php',
                   '../../core/Archive.php'),
               cli(os.path.join(d, 'app', 'plugins', 'CoreHome'), '--base', 'HEAD~1', '--head', 'HEAD'),
               cli(os.path.join(d, 'plugins', 'WordPress'), '--planned', '../../app/core/Archive.php')))
results.append((core_plugin[0] == 0 and area(json.loads(core_plugin[1])['risk_signals'], 'Archiving')['files']
                == ['app/core/Archive.php', 'app/plugins/CoreHome/RecordBuilders/R.php'],
                'host: --root app/plugins/<Name> without plugin.json --planned gives host paths', [core_plugin[1][:300]],
                {}))
results.append((core_plugin_diff[0] == 0
                and area(json.loads(core_plugin_diff[1])['risk_signals'], 'Archiving')['files'] == ['app/core/Archive.php'],
                'host: --root app/plugins/<Name> without plugin.json fires signals of the whole host diff',
                [core_plugin_diff[1][-300:]], {}))
results.append((host_plugin[0] == 0 and area(json.loads(host_plugin[1])['risk_signals'], 'Archiving')['files']
                == ['app/core/Archive.php'],
                'host: --root plugins/<Name> --planned gives host paths', [host_plugin[1][:300]], {}))

# a plugin in its own repository in a host's core stays a plugin repository and reads no root-block areas: the
# vendored core's are upstream's, the host root's globs are host-relative


def nested_ext(d):
    ext = os.path.join(d, 'app', 'plugins', 'Ext')
    write(ext, {'plugin.json': '{"name": "Ext"}', 'Limits/Quota.php': '<?php\n'})
    git(ext, 'init', '-q')
    return cli(ext, '--planned', 'Limits/Quota.php')


_, _, _, nested_out = host({'AGENTS.md': PROFILE, 'RISKS.md': RISKS % ('Billing', '`**`'),
                            'app/AGENTS.md': PROFILE, 'app/RISKS.md': RISKS % ('Upstream', '`**`')},
                           {'classes/Foo.php': '<?php\n'}, nested_ext)
results.append((nested_out[0] == 0 and added(json.loads(nested_out[1])['risk_signals']) == {},
                "host: a nested plugin repository in the core reads no root-block areas", [nested_out[1][-300:]], {}))

# diff paths are relative to --root and limited to it: from an untracked plugin directory of the host, host changes
# are not the plugin's


def untracked_new(d):
    write(d, {'plugins/New/plugin.json': '{"name": "New"}', 'plugins/New/New.php': '<?php\n',
              'classes/Foo.php': PHP_CLASS % "$y = $_SERVER['X'];"})
    return cli(os.path.join(d, 'plugins', 'New'), '--base', 'HEAD')


_, _, _, new_out = host({'classes/Foo.php': PHP_CLASS % '$x = 1;'}, {'classes/Bar.php': '<?php\n'}, untracked_new)
results.append((new_out[0] == 0 and json.loads(new_out[1])['counts']['inputs'] == 0,
                "host: an untracked plugin directory's working-tree diff holds no host change", [new_out[1][:300]], {}))

# a symlinked --root app gives host paths too; files directly in a plugins/ directory belong to no plugin


def symlinked(d):
    with tempfile.TemporaryDirectory() as link_dir:
        link = os.path.join(link_dir, 'repo')
        os.symlink(d, link)
        return (cli(os.path.join(link, 'app'), '--planned', 'core/Archive.php', 'plugins/Login/Controller.php'),
                [inv.plugin_dir(d, p) for p in ('plugins/index.php', 'app/plugins/.htaccess', 'plugins/Foo/X.php',
                                                'app/plugins/Login/Controller.php')])


_, _, _, (linked, dirs) = host({'plugins/index.php': '<?php\n', 'app/plugins/.htaccess': 'deny\n'},
                               {'classes/Foo.php': '<?php\n'}, symlinked)
linked_files = area(json.loads(linked[1])['risk_signals'], 'Archiving')['files'] if linked[0] == 0 else None
results.append((linked_files == ['app/core/Archive.php'], 'host: symlinked --root app --planned gives host paths',
                [linked[1][:300]], {}))
results.append((dirs == [None, None, 'plugins/Foo/', 'app/plugins/Login/'],
                'host: plugin_dir ignores files directly in a plugins/ directory', [str(dirs)], {}))

# Added areas in a host: the host root's, globs relative to the host's top level; a core plugin's, relative to it;
# the vendored core's AGENTS.md is upstream's and not read
host_area = {'AGENTS.md': PROFILE, 'RISKS.md': RISKS % ('Billing', '`classes/Billing/**`, `app/core/Usage.php`'),
             'app/AGENTS.md': PROFILE, 'app/RISKS.md': RISKS % ('Upstream', '`**`'),
             'app/plugins/Foo/AGENTS.md': PROFILE, 'app/plugins/Foo/RISKS.md': RISKS % ('Quotas', '`Limits/**`')}
b, c = php('classes/Billing/Invoice.php', 'app/plugins/Foo/Limits/Quota.php')
fired, sig, _, _ = host({**host_area, **b}, c)
results.append((added(sig) == {'Billing': True, 'Quotas': True}
                and area(sig, 'Billing')['files'] == ['classes/Billing/Invoice.php']
                and area(sig, 'Quotas')['files'] == ['app/plugins/Foo/Limits/Quota.php']
                and area(sig, 'Quotas')['defined_in'] == 'app/plugins/Foo/RISKS.md',
                'host: host root and core plugin areas', [str(added(sig))], fired))
b, c = php('app/core/Usage.php', 'plugins/Foo/Limits/Quota.php', 'Limits/Quota.php')
fired, sig, _, _ = host({**host_area, **b}, c)
results.append((added(sig) == {'Billing': True} and area(sig, 'Billing')['files'] == ['app/core/Usage.php'],
                "host: root globs match repository paths; a core plugin's area stays in that plugin",
                [str(added(sig))], fired))

failed = [r for r in results if not r[0]]
for ok, name, why, fired in results:
    if not ok:
        print(f'FAIL {name}: {", ".join(why)}  fired={ {k: sorted(v) for k, v in fired.items()} }')
print(f'{len(results) - len(failed)}/{len(results)} passed')
sys.exit(1 if failed else 0)
