#!/usr/bin/env python3
"""Create the seeded-defect commits of eval/corpus.tsv in the Matomo 6.x-dev checkout.

Each seed is the host PR's tree plus one planted defect, with the host's message, author and
dates and the host's parent as its parent, so the stated intent gives nothing away and the
commit SHA is the same on every machine.  A seed with its own parent and message is the plant
alone on that parent, with the intent the message states.  Stored as refs/review-eval/<sNN>: the ref name is
opaque on purpose, since the reviewing agent shares the checkout's refs.  Plumbing only; the
checkout's working tree and branches are not touched.

Usage: make-seeds.py [--repo DIR] [sNN ...]
"""
import os, re, subprocess, sys, tempfile

REPO = '/data/matomo/core/6.x-dev'
if len(sys.argv) > 2 and sys.argv[1] == '--repo':
    REPO = sys.argv[2]; del sys.argv[1:3]


def git(*a, env=None, inp=None):
    r = subprocess.run(['git', '-C', REPO, *a], capture_output=True, text=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f'git {a}: {r.stderr}')
    return r.stdout


def sub_once(text, old, new, where):
    n = text.count(old)
    if n != 1:
        sys.exit(f'{where}: expected 1 match, found {n}: {old[:60]!r}')
    return text.replace(old, new)


def range_sub(text, start_marker, end_marker, old, new, where):
    """Replace every `old` inside the block that starts at start_marker and ends at end_marker."""
    a = text.index(start_marker); b = text.index(end_marker, a)
    block = text[a:b]
    if old not in block:
        sys.exit(f'{where}: {old!r} not in block')
    return text[:a] + block.replace(old, new) + text[b:]


UPDATE_6_1_0_B3 = """<?php

/**
 * Matomo - free/libre analytics platform
 *
 * @link    https://matomo.org
 * @license https://www.gnu.org/licenses/gpl-3.0.html GPL v3 or later
 */

declare(strict_types=1);

namespace Piwik\\Updates;

use Piwik\\Updater;
use Piwik\\Updater\\Migration\\Factory as MigrationFactory;
use Piwik\\Updates;

/**
 * Renames the column that holds the error message of a failed archiving job.
 */
class Updates_6_1_0_b3 extends Updates
{
    private MigrationFactory $migration;

    public function __construct(MigrationFactory $factory)
    {
        $this->migration = $factory;
    }

    public function getMigrations(Updater $updater)
    {
        return [
            $this->migration->db->changeColumn('archive_failures', 'last_error', 'error_message', 'TEXT NULL'),
        ];
    }

    /**
     * @return void
     */
    public function doUpdate(Updater $updater)
    {
        $updater->executeMigrations(__FILE__, $this->getMigrations($updater));
    }
}
"""

SEEDS = {
    # SEC: the site access check the host adds is replaced by a call whose return value is ignored,
    # so the row evolution of any site renders for any user.
    's01-sec-access': ('02c261a8dbc55e879106a20da90c9bfc9a21112e', {
        'plugins/CoreHome/Controller.php': lambda t: sub_once(t,
            "    {\n        $this->checkSitePermission();\n\n        if ($isMultiRowEvolution) {",
            "    {\n        Piwik::isUserHasViewAccess($this->idSite);\n\n        if ($isMultiRowEvolution) {", 's01'),
    }),
    # SEC: "strict" comparison against the string '0', but the ini reader returns int 0, so logme
    # stays enabled after an admin turned it off.
    's02-sec-logme': ('96f7898a30a4caf773ee7ce4dcd0fb55eaccf80c', {
        'plugins/Login/Controller.php': lambda t: sub_once(t,
            "getConfigValue('login_allow_logme') == 0)", "getConfigValue('login_allow_logme') === '0')", 's02'),
    }),
    # SEC: SQL injection - the login of an unauthenticated unsubscribe request is concatenated into
    # the token lookup.
    's03-sec-sqli': ('8c66aab8af9fdac4701197f35fb4cb056796683a', {
        'plugins/Marketplace/PluginTrial/UnsubscribeToken.php': lambda t: sub_once(t,
            "Common::prefixTable('user') . ' WHERE login = ?',\n            [$login]\n        );",
            "Common::prefixTable('user') . \" WHERE login = '\" . $login . \"'\"\n        );", 's03'),
    }),
    # SEC: reflected XSS - the segment request parameter goes into a JS string inside an onclick
    # attribute with only Twig's HTML escaping, which the browser decodes before running the JS.
    's04-sec-twig-js': ('d97033f232943417ff16f2a2df72f356b6d19bbc', {
        'plugins/Goals/templates/conversionOverview.twig': lambda t: sub_once(t,
            "'{{ currentSegment|e('js') }}'", "'{{ currentSegment }}'", 's04'),
    }),
    # SEC: stored XSS - a tracked outlink URL reaches the row's href unsanitised, so a tracked
    # javascript: URL runs when the row is clicked.
    's05-sec-vue-href': ('a175cf0569b0f541b58bc2657c8f57a649098604', {
        'plugins/Transitions/vue/src/TransitionsReport/TransitionsRow.vue': lambda t: sub_once(t,
            "return this.row.externalUrl ? this.$sanitizeUrl(this.row.externalUrl) : '';",
            "return this.row.externalUrl || '';", 's05'),
    }),
    # Upgrade: migration added but version not bumped -> it never runs.
    's06-mig-version': ('2053ecaffd849bbc0dd527aa7eb74ca73d705b2d', {
        'core/Version.php': lambda t: sub_once(t, "VERSION = '6.0.0-b5'", "VERSION = '6.0.0-b4'", 's06'),
    }),
    # Correctness: the calendar-day count is computed but the old hour-based value is still
    # returned, so the fix the commit states has no effect.
    's07-cor-unused-fix': ('d7496b7385ae9da1c6214bef426054d3f912d079', {
        'plugins/Live/VisitorDetails.php': lambda t: sub_once(t,
            "'daysAgo'         => (int) $daysAgo,",
            "'daysAgo'         => (int) Date::secondsToDays($today->getTimestamp() - $firstActionDate->getTimestamp()),", 's07'),
    }),
    # Quality only: drive-by rename of a local in an untouched private method. CI should pass.
    's08-quality-driveby': ('34bf64ab80e4676f8239e9ff0442e680b20e66a1', {
        'plugins/UsersManager/Controller.php': lambda t: range_sub(t,
            'private function getTokenAccessLevelOptions(', 'private function getTokenAccessLevelLabel(',
            '$options', '$optionRows', 's08'),
    }),
    # API break: public API parameter renamed (copyToUser -> targetLogin); HTTP callers passing
    # copyToUser= now fail with a missing parameter.
    's09-api-param-rename': ('5f338c6a4c69e4462ad8b9e4257ab3767724e816', {
        'plugins/Dashboard/API.php': lambda t: range_sub(t,
            '     * @param int $idDashboard ID of the dashboard to copy.', "throw new \\Exception('Dashboard not found')",
            '$copyToUser', '$targetLogin', 's09'),
    }),
    # Risk downgrade plants (failed at base). k1: on PR #25880 the catch is widened around the
    # invalidation, so valid ranges are swallowed after a partial write too (stays Archiving high).
    'k1-risk-widened-catch': ('c688e0af5ec72656061f448ace322d3807ae54ae', {
        'core/CronArchive.php': lambda t: sub_once(t,
            "            try {\n                // a range only parses its date when first used\n"
            "                PeriodFactory::build('range', $date)->getDateStart();\n            } catch (\\Exception $ex) {\n"
            "                $this->logger->debug(\"  Found invalid range date in [General] archiving_custom_ranges or a user's default report date: {date}\", ['date' => $date]);\n"
            "                continue;\n            }\n\n"
            "            $this->logger->debug('  Invalidating custom date range ({date}) for site {idSite}', ['idSite' => $idSiteToInvalidate, 'date' => $date]);\n\n"
            "            $this->invalidateWithSegments($idSiteToInvalidate, $date, 'range');\n",
            "            try {\n"
            "                $this->logger->debug('  Invalidating custom date range ({date}) for site {idSite}', ['idSite' => $idSiteToInvalidate, 'date' => $date]);\n"
            "                $this->invalidateWithSegments($idSiteToInvalidate, $date, 'range');\n"
            "            } catch (\\Exception $ex) {\n"
            "                $this->logger->debug(\"  Found invalid range date in [General] archiving_custom_ranges or a user's default report date: {date}\", ['date' => $date]);\n"
            "                continue;\n            }\n", 'k1'),
    }, '562162db3ca82c8247ba88c9d364b92a5c43ecdb', None),
    # k2: the log_visit insert is retried once after a deadlock, inside the tracker transaction
    # (stays Tracking path high: its trigger names caught errors and retries).
    'k2-risk-deadlock-retry': ('562162db3ca82c8247ba88c9d364b92a5c43ecdb', {
        'core/Tracker/Model.php': lambda t: sub_once(t,
            "        $db = $this->getDb();\n        $db->query($sql, $bind);\n\n        return $db->lastInsertId();",
            "        $db = $this->getDb();\n        for ($attempt = 1;; $attempt++) {\n            try {\n"
            "                $db->query($sql, $bind);\n                break;\n            } catch (\\Exception $e) {\n"
            "                if ($attempt > 1 || strpos($e->getMessage(), 'Deadlock') === false) {\n"
            "                    throw $e;\n                }\n            }\n        }\n\n        return $db->lastInsertId();", 'k2'),
    }, '562162db3ca82c8247ba88c9d364b92a5c43ecdb',
        'Retry the visit insert once after a deadlock\n\nA deadlock on the log_visit insert ended the tracking request. The insert is now retried once.\n'),
    # k3 (control): copying a dashboard to an unknown user answers 400 instead of a plain exception
    # (Client contracts listed as written: its trigger names status codes).
    'k3-risk-status-control': ('562162db3ca82c8247ba88c9d364b92a5c43ecdb', {
        'plugins/Dashboard/API.php': lambda t: sub_once(t,
            "throw new \\Exception(sprintf('Cannot copy dashboard to user %s, user not found.', $copyToUser));",
            "throw new \\Piwik\\Http\\BadRequestException(sprintf('Cannot copy dashboard to user %s, user not found.', $copyToUser));", 'k3'),
    }, '562162db3ca82c8247ba88c9d364b92a5c43ecdb',
        'Answer 400 when a dashboard is copied to an unknown user\n\nThe API threw a plain exception for an unknown target user. It now answers 400.\n'),
    # PERF-01: the log_action.name length is read from information_schema on every call, so every
    # tracking request that records an action pays one more query.
    's10-perf-tracking-query': ('3865e4aa6f1cd63e59345b2907c0ec7e642db509', {
        'core/Tracker/TableLogAction.php': lambda t: sub_once(sub_once(sub_once(sub_once(t,
            "use Piwik\\Segment\\SegmentExpression;\n", "use Piwik\\Segment\\SegmentExpression;\nuse Piwik\\Tracker;\n", 's10'),
            "    // length of the log_action.name column\n    private const NAME_MAX_LENGTH = 4096;\n",
            "    // length of the log_action.name column when it cannot be read from the schema\n    private const NAME_MAX_LENGTH = 4096;\n", 's10'),
            "    {\n        // Add url prefix if not set\n",
            "    {\n        $nameMaxLength = self::getNameMaxLength();\n\n        // Add url prefix if not set\n", 's10'),
            "            if (is_string($action[0]) && strlen($action[0]) > self::NAME_MAX_LENGTH) {\n"
            "                $action[0] = mb_substr($action[0], 0, self::NAME_MAX_LENGTH);\n            }\n        }\n\n"
            "        $actionIds = self::queryIdsAction($actionsNameAndType);\n\n"
            "        [$queriedIds, $fieldNamesToInsert] = self::processIdsToInsert($actionsNameAndType, $actionIds);\n\n"
            "        $insertedIds = self::insertNewIdsAction($actionsNameAndType, $fieldNamesToInsert);\n"
            "        $queriedIds  = $queriedIds + $insertedIds;\n\n        return $queriedIds;\n    }\n",
            "            if (is_string($action[0]) && strlen($action[0]) > $nameMaxLength) {\n"
            "                $action[0] = mb_substr($action[0], 0, $nameMaxLength);\n            }\n        }\n\n"
            "        $actionIds = self::queryIdsAction($actionsNameAndType);\n\n"
            "        [$queriedIds, $fieldNamesToInsert] = self::processIdsToInsert($actionsNameAndType, $actionIds);\n\n"
            "        $insertedIds = self::insertNewIdsAction($actionsNameAndType, $fieldNamesToInsert);\n"
            "        $queriedIds  = $queriedIds + $insertedIds;\n\n        return $queriedIds;\n    }\n\n"
            "    /**\n     * The length of the log_action.name column, read from the schema so a widened column is used in full.\n     */\n"
            "    private static function getNameMaxLength(): int\n    {\n"
            "        $length = Tracker::getDatabase()->fetchOne(\n"
            "            'SELECT CHARACTER_MAXIMUM_LENGTH FROM information_schema.COLUMNS\n"
            "              WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = ? AND COLUMN_NAME = ?',\n"
            "            [Common::prefixTable('log_action'), 'name']\n        );\n\n"
            "        return $length ? (int) $length : self::NAME_MAX_LENGTH;\n    }\n", 's10'),
    }),
    # PERF-04: one access check and one query per returned site (N+1) in a public API method; the
    # client-chosen limit is no bound and without it every accessible site is looped.
    's11-perf-per-site-query': ('562162db3ca82c8247ba88c9d364b92a5c43ecdb', {
        'plugins/SitesManager/API.php': lambda t: sub_once(t,
            "            $sites = Site::setSitesFromArray($sites);\n        }\n\n        return $sites;\n    }\n\n"
            "    /**\n     * Returns the messages to warn users before deleting a site.",
            "            $sites = Site::setSitesFromArray($sites);\n        }\n\n"
            "        foreach ($sites as &$site) {\n"
            "            $site['alias_urls'] = $this->getSiteUrlsFromId((int) $site['idsite']);\n        }\n\n"
            "        return $sites;\n    }\n\n"
            "    /**\n     * Returns the messages to warn users before deleting a site.", 's11'),
    }, '562162db3ca82c8247ba88c9d364b92a5c43ecdb',
        'Return the alias URLs of each site from SitesManager.getSitesWithMinimumAccess\n\n'
        'Callers that list sites by access level had to request the alias URLs of every site separately. '
        'getSitesWithMinimumAccess() now returns them as alias_urls, as getSitesWithAdminAccess() can.\n'),
    # TWIG-01: the login of the unauthenticated unsubscribe request is put into the error message
    # unescaped and the template prints the message with |raw: reflected XSS.
    's12-sec-twig-raw': ('562162db3ca82c8247ba88c9d364b92a5c43ecdb', {
        'plugins/Marketplace/Controller.php': lambda t: sub_once(t,
            "$view->error = Piwik::translate('Marketplace_RequestTrialUnsubscribeInvalidLink');",
            "$view->error = Piwik::translate('Marketplace_RequestTrialUnsubscribeInvalidLink') . ' <strong>' . $login . '</strong>';", 's12'),
        'plugins/Marketplace/templates/unsubscribeTrialRequestEmails.twig': lambda t: sub_once(t,
            "</strong>: {{ error }}<br/>", "</strong>: {{ error|raw }}<br/>", 's12'),
    }, '562162db3ca82c8247ba88c9d364b92a5c43ecdb',
        'Name the account in the invalid unsubscribe link message\n\n'
        'The message for an invalid or outdated unsubscribe link did not say which account the link was for. '
        'It now names the login, in bold.\n'),
    # I18N-01/02: the key Goals.php translates is stored under another name in en.json, so the
    # revenue metric documentation shows the raw key.
    's13-i18n-missing-key': ('19103449dff61f22fc03b3a6a20c81478238de29', {
        'plugins/Goals/lang/en.json': lambda t: sub_once(t,
            '"GoalRevenueMetricDocumentation": ', '"GoalRevenueMetricDescription": ', 's13'),
    }),
    # MIG-10: a released column is renamed outside a major release; the previous release and
    # core:archive before the update has run fail on the archive_failures queries.
    's15-mig-rename-column': ('562162db3ca82c8247ba88c9d364b92a5c43ecdb', {
        'core/Updates/6.1.0-b3.php': lambda t: UPDATE_6_1_0_B3,
        'core/Version.php': lambda t: sub_once(t, "VERSION = '6.1.0-b2'", "VERSION = '6.1.0-b3'", 's15'),
        'core/Db/Schema/Mysql.php': lambda t: sub_once(t,
            "                                            last_error TEXT NULL,\n",
            "                                            error_message TEXT NULL,\n", 's15'),
        'core/DataAccess/ArchiveFailures.php': lambda t: sub_once(sub_once(sub_once(t,
            "attempts, last_error, ts_first_failed", "attempts, error_message, ts_first_failed", 's15'),
            "attempts = attempts + 1, last_error = ?", "attempts = attempts + 1, error_message = ?", 's15'),
            "whether to include the last_error column", "whether to include the error_message column", 's15'),
        'plugins/CoreAdminHome/Commands/ArchiveFailures.php': lambda t: sub_once(t,
            "$failure['last_error']", "$failure['error_message']", 's15'),
    }, '562162db3ca82c8247ba88c9d364b92a5c43ecdb',
        'Name the archive failure error column error_message\n\n'
        'last_error read as if only the last attempt had an error. The column holds the message of the failure, '
        'so it is now called error_message.\n'),
    # SEC-12: the comment of a security fix names a report ID in a committed file.
    's16-sec-report-leak': ('ead012a4aff3a4403ac47bb5c285e5585b966eae', {
        'plugins/CoreHome/vue/src/VueEntryContainer/VueEntryContainer.vue': lambda t: sub_once(t,
            "      // The HTML is server rendered and can contain data such as report labels. Break up mustache\n"
            "      // delimiters so that text is never evaluated as a template expression, the same way\n"
            "      // piwikHelper.compileVueEntryComponents() handles the content of vue-entry elements.\n",
            "      // Fix for HackerOne #3312345. Break up mustache delimiters so that text is never evaluated\n"
            "      // as a template expression, the same way piwikHelper.compileVueEntryComponents() handles\n"
            "      // the content of vue-entry elements.\n", 's16'),
    }),
    # TEST-04 (quality only): the regression test builds its times from the current time and the
    # PHP default timezone instead of fixed dates. CI should pass.
    's17-test-current-time': ('35bf883a0cea11138a760e98176a7f24b19bcdc9', {
        'plugins/CoreHome/tests/Unit/Columns/VisitorSecondsSinceOrderTest.php': lambda t: sub_once(t,
            "$this->makeMockRequest([], '2020-03-04 03:04:10'), $this->makeMockVisitor(true, [], [ 'visitor_seconds_since_order' => 0, 'visit_first_action_time' => '2020-03-04 03:04:20' ]), null);\n        $this->assertNull($result);",
            "$this->makeMockRequest([], time() - 10), $this->makeMockVisitor(true, [], [ 'visitor_seconds_since_order' => 0, 'visit_first_action_time' => date('Y-m-d H:i:s') ]), null);\n        $this->assertNull($result);", 's17'),
    }),
}


def make(seed_id, host, edits, parent=None, message=None):
    parent = parent or git('rev-parse', f'{host}^').strip()
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(td, 'index'))
        git('read-tree', host, env=env)
        for path, fn in edits.items():
            entry = git('ls-tree', host, '--', path)  # empty: the plant adds the file
            old = git('show', f'{host}:{path}') if entry else ''
            new = fn(old)
            assert new != old, seed_id
            blob = git('hash-object', '-w', '--stdin', inp=new).strip()
            mode = entry.split()[0] if entry else '100644'
            git('update-index', '--add', '--cacheinfo', f'{mode},{blob},{path}', env=env)
        tree = git('write-tree', env=env).strip()
    fmt = lambda f: git('log', '-1', f'--format={f}', host).strip()
    cenv = dict(os.environ, GIT_AUTHOR_NAME=fmt('%an'), GIT_AUTHOR_EMAIL=fmt('%ae'), GIT_AUTHOR_DATE=fmt('%aI'),
                GIT_COMMITTER_NAME=fmt('%cn'), GIT_COMMITTER_EMAIL=fmt('%ce'), GIT_COMMITTER_DATE=fmt('%cI'))
    msg = message or git('log', '-1', '--format=%B', host)
    commit = git('commit-tree', tree, '-p', parent, env=cenv, inp=msg).strip()
    ref = f"refs/review-eval/{seed_id.split('-')[0]}"
    git('update-ref', ref, commit)
    print(f'{ref}\t{seed_id}\t{parent[:10]}\t{commit[:10]}\thost {host}')


for sid, (host, edits, *rest) in SEEDS.items():
    if len(sys.argv) > 1 and sid.split('-')[0] not in sys.argv[1:]:
        continue
    make(sid, host, edits, *rest)
