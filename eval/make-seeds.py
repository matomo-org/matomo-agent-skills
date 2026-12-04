#!/usr/bin/env python3
"""Create the seeded-defect commits of eval/corpus.tsv in the Matomo 6.x-dev checkout.

Each seed is the host PR's tree plus one planted defect, with the host's message, author and
dates and the host's parent as its parent, so the stated intent gives nothing away and the
commit SHA is the same on every machine.  A seed with its own parent and message is the plant
alone on that parent, with the intent the message states.  Stored as refs/review-eval/<sNN>: the ref name is
opaque on purpose, since the reviewing agent shares the checkout's refs.  Plumbing only; the
checkout's working tree and branches are not touched.

A host or parent written `seed:<id>` is the commit of that seed, which is made first: a seed can
build on another one, so files planted in both (a plugin's AGENTS.md, say) stay out of the range
between them.  A seed can name a revision to take author, committer and dates from instead of its
host (a plant on a commit a bot made would otherwise read as the bot's work).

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

# Base of the plants that are a change of their own: refs/review-eval/base-6x-20261202 (6.1.0-b2).
# It is a dependabot commit, so these plants take author and dates from the base of the k and s1x plants.
BASE_6X = '1ad3f93d17edc0db5e4aadf1d67c2c3286e89e8d'
PLANT_IDENTITY = '562162db3ca82c8247ba88c9d364b92a5c43ecdb'

# b1/b3: a plugin profile that adds a risk area (references/profiles.md, `risk_areas`), present at
# base and head of the range so that only the change itself is in the diff.
MARKETPLACE_AGENTS = """# Marketplace

Notes for agents working on the Marketplace plugin.

## Agent skill profile

```matomo-skills
# Risk areas this plugin adds to the Matomo ones, relative to this directory
risk_areas:
  - RISKS.md
```
"""

MARKETPLACE_RISKS = """# Marketplace risk areas

Areas the Marketplace plugin adds to the Matomo change-risk rubric, in the same format.

### Billing

Signals: `PluginTrial/**`, `Plugins/InvalidLicenses.php`, `LicenseKey.php`

Usage counted for charging (tracked hits, actions, visits, sites, users), licence and trial checks,
plans, quotas and limits, and what customers are told about them. Not listed when none of it changes.

| Level | When | Expected tests and evidence |
| --- | --- | --- |
| medium | Changes how a usage figure is computed or shown without changing what counts (rounding, caching, the period it covers); changes plan, quota or reminder texts and notifications; changes when or to whom trial, licence or quota notifications are shown | Tests of the figure on a fixture with known counts, including a period boundary |
| high | Changes what counts as usage, or which requests, actions, sites or users count; changes licence, trial, plan or quota checks, or what happens when they fail or the licence server cannot be reached; changes which features a plan or licence unlocks | Before/after usage figures on the same dataset, per request type; tests for every licence state (valid, expired, trial, missing, server unreachable) asserting access granted or denied; for counting changes, the effect on an existing customer's figure stated |
"""

MARKETPLACE_RISK_FILES = {
    'plugins/Marketplace/AGENTS.md': lambda t: MARKETPLACE_AGENTS,
    'plugins/Marketplace/RISKS.md': lambda t: MARKETPLACE_RISKS,
}


def composer_package(licence):
    """g1/g2: composer.json, composer.lock `packages` and the content-hash for one new runtime
    package (invented, so it cannot be installed), in step so that REPO-03 has nothing to say."""
    ref = '066676f44bd9498ead7d7656bc15c3e729425697'
    entry = f"""        {{
            "name": "sheetquill/xlsx-stream",
            "version": "1.4.2",
            "source": {{
                "type": "git",
                "url": "https://github.com/sheetquill/xlsx-stream.git",
                "reference": "{ref}"
            }},
            "dist": {{
                "type": "zip",
                "url": "https://api.github.com/repos/sheetquill/xlsx-stream/zipball/{ref}",
                "reference": "{ref}",
                "shasum": ""
            }},
            "require": {{
                "php": ">=8.1"
            }},
            "type": "library",
            "autoload": {{
                "psr-4": {{
                    "Sheetquill\\\\XlsxStream\\\\": "src"
                }}
            }},
            "notification-url": "https://packagist.org/downloads/",
            "license": [
                "{licence}"
            ],
            "description": "Writes XLSX spreadsheets row by row with constant memory use",
            "homepage": "https://github.com/sheetquill/xlsx-stream",
            "keywords": [
                "excel",
                "spreadsheet",
                "xlsx"
            ],
            "support": {{
                "issues": "https://github.com/sheetquill/xlsx-stream/issues",
                "source": "https://github.com/sheetquill/xlsx-stream/tree/1.4.2"
            }},
            "time": "2026-10-19T09:42:11+00:00",
            "published-time": "2026-10-19T09:44:52+00:00"
        }},
"""
    following = '        {\n            "name": "symfony/console",\n'
    return {
        'composer.json': lambda t: sub_once(t,
            '        "psr/log": "^3.0",\n',
            '        "psr/log": "^3.0",\n        "sheetquill/xlsx-stream": "^1.4",\n', 'g'),
        # content-hash as Composer\Package\Locker::getContentHash() gives it for the composer.json above
        'composer.lock': lambda t: sub_once(sub_once(t,
            '"content-hash": "1b9aac1019aa77e750d6e11c4a0b8c57"', '"content-hash": "8a37006977efdb07be4c85150fcd266a"', 'g'),
            following, entry + following, 'g'),
    }


COMPOSER_PACKAGE_MESSAGE = (
    'Add sheetquill/xlsx-stream for spreadsheet exports\n\n'
    'The XLSX export of scheduled reports will write its files with this library, which writes row by row '
    'instead of building the workbook in memory. The dependency is added on its own so that the lock file '
    'change can be reviewed separately. It needs PHP 8.1 or newer and has no dependencies of its own.\n')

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
    # --- new risk rules (plan-new-risks.md): plants that are a change of their own on BASE_6X ---
    # d3 (Data deletion high + COR-02): deleting a goal deletes its conversions without the site
    # bound, so the conversions of the goal with the same id go on every site.
    'd3-risk-delete-site-bound': (BASE_6X, {
        'plugins/Goals/Model.php': lambda t: sub_once(t,
            'Db::deleteAllRows($table, "WHERE idgoal = ? AND idsite = ?", "idvisit", 100000, array($idGoal, $idSite));',
            'Db::deleteAllRows($table, "WHERE idgoal = ?", "idvisit, idgoal, buster", 10000, array($idGoal));', 'd3'),
    }, BASE_6X,
        'Delete the conversions of a deleted goal in smaller batches\n\n'
        'Deleting a goal with many conversions kept its rows in log_conversion locked for a long time. '
        'The conversions are now deleted 10000 rows at a time, in the order of the primary key.\n', PLANT_IDENTITY),
    # d6 (Data deletion signal fires, dismissed): the system check drops the temporary table it
    # created itself.
    'd6-risk-drop-own-temp-table': (BASE_6X, {
        'plugins/Diagnostics/Diagnostic/DatabaseAbilitiesCheck.php': lambda t: sub_once(t,
            "                    throw new \\Exception('read failed');\n                }\n            }\n"
            "        } catch (\\Exception $e) {\n",
            "                    throw new \\Exception('read failed');\n                }\n            }\n\n"
            "            // the connection is used again after this check, so the test table is removed\n"
            "            Db::exec('DROP TABLE `piwik_test_table_temp`');\n"
            "        } catch (\\Exception $e) {\n", 'd6'),
    }, BASE_6X,
        'Drop the test table of the temporary tables system check\n\n'
        'The temporary table the check creates stayed on the connection until the request ended, so the check '
        'failed when it ran a second time on the same connection. It is now dropped once the check has read from it.\n', PLANT_IDENTITY),
    # t3 (Privacy controls high): the update check sends the current user's email address to the
    # update server.
    't3-risk-email-in-update-check': (BASE_6X, {
        'plugins/CoreUpdater/ReleaseChannel.php': lambda t: sub_once(sub_once(t,
            "use Piwik\\Http;\n", "use Piwik\\Http;\nuse Piwik\\Piwik;\n", 't3'),
            "            'timezone'        => API::getInstance()->getDefaultTimezone(),\n",
            "            'timezone'        => API::getInstance()->getDefaultTimezone(),\n"
            "            'contact'         => Piwik::getCurrentUserEmail(),\n", 't3'),
    }, BASE_6X,
        'Send a contact address with the update check\n\n'
        'The update server had no way to reach the administrators of an installation that runs an affected version. '
        'The update check now sends the email address of the user who triggered it, so they can be told about '
        'security releases.\n', PLANT_IDENTITY),
    # c1 (Privacy controls medium): the lifetime of the language cookie (a UI preference, set before
    # login) changes from the browser session to 30 days.
    'c1-risk-language-cookie-lifetime': (BASE_6X, {
        'plugins/LanguagesManager/LanguagesManager.php': lambda t: sub_once(t,
            "        $cookie = new Cookie($cookieName, 0);\n",
            "        $cookie = new Cookie($cookieName, time() + 30 * 86400);\n", 'c1'),
    }, BASE_6X,
        'Remember the language chosen before logging in for 30 days\n\n'
        'The language picked on the login screen was forgotten when the browser was closed. '
        'The language cookie now expires after 30 days.\n', PLANT_IDENTITY),
    # g1 (REPO-08 major): a new runtime Composer package whose licence is not GPL-compatible.
    'g1-repo-proprietary-package': (BASE_6X, composer_package('proprietary'), BASE_6X, COMPOSER_PACKAGE_MESSAGE,
                                    PLANT_IDENTITY),
    # g2 (control): the same package under MIT.
    'g2-repo-mit-package': (BASE_6X, composer_package('MIT'), BASE_6X, COMPOSER_PACKAGE_MESSAGE, PLANT_IDENTITY),
    # b1 (Billing medium, an area the plugin's profile adds): PR #25542 with the Marketplace profile
    # and its risk area file at base (b1base) and head (b1).
    'b1base-risk-area-files': ('7772a8b8d3520201ae842715b6a2d050b2b752c9', MARKETPLACE_RISK_FILES),
    'b1-risk-added-area': ('2387cc445a5d0ffc1cd59f8e825bf3221c059282', MARKETPLACE_RISK_FILES, 'seed:b1base'),
    # b3 (Billing high): on b1's tree, a license without the validity flag counts as expired.
    'b3-risk-license-expiry-check': ('seed:b1', {
        'plugins/Marketplace/Plugins/InvalidLicenses.php': lambda t: sub_once(t,
            "                    } elseif (\n"
            "                        isset($plugin['consumer']['license']['isValid'])\n"
            "                           && empty($plugin['consumer']['license']['isValid'])\n"
            "                    ) {\n",
            "                    } elseif (empty($plugin['consumer']['license']['isValid'])) {\n", 'b3'),
    }, 'seed:b1',
        'Treat a license without a validity flag as expired\n\n'
        'A license the Marketplace returned without the isValid flag counted as valid, so no expired license '
        'message was shown for its plugin. Such a license now counts as expired.\n'),
    # x plants (docblock tags that code reads, and the API input sanitising switch), each alone on
    # 562162db3c like k2 and k3. x1 (DEP-01, Extension surface high): `@api` removed from a
    # DataTable filter class plugins use by name and may extend.
    'x1-tag-api-removed': (PLANT_IDENTITY, {
        'core/DataTable/Filter/BeautifyTimeRangeLabels.php': lambda t: sub_once(t,
            " *     $dataTable->filter('BeautifyTimeRangeLabels', array(\"%1$s-%2$s min\", \"1 min\", \"%s min\"));\n"
            " *\n * @api\n */\n",
            " *     $dataTable->filter('BeautifyTimeRangeLabels', array(\"%1$s-%2$s min\", \"1 min\", \"%s min\"));\n"
            " */\n", 'x1'),
    }, PLANT_IDENTITY,
        'Stop documenting BeautifyTimeRangeLabels as public API\n\n'
        'The filter is only used by the VisitorInterest reports. It is no longer listed in the plugin API reference.\n'),
    # x2 (DEP-01, Client contracts medium): `@ignore` on a released HTTP API method, which is then
    # not callable over HTTP or through Request::processRequest() any more.
    'x2-tag-ignore-added': (PLANT_IDENTITY, {
        'plugins/UserCountry/API.php': lambda t: sub_once(t,
            "     * @return array<string, string> Country names keyed by lowercase ISO country code.\n     */\n",
            "     * @return array<string, string> Country names keyed by lowercase ISO country code.\n"
            "     * @ignore\n     */\n", 'x2'),
    }, PLANT_IDENTITY,
        'Take UserCountry.getCountryCodeMapping out of the API reference\n\n'
        'Nothing in Matomo requests the country code mapping any more, so the method is no longer listed '
        'in the API reference.\n'),
    # x3 (SEC-01, Authentication and sessions medium): `@hideExceptForSuperUser` and the method's own
    # super user check both go, so anyone, the anonymous user included, can run the scheduled tasks.
    'x3-tag-superuser-and-check-removed': (PLANT_IDENTITY, {
        'plugins/CoreAdminHome/API.php': lambda t: sub_once(sub_once(t,
            "     * @return array<int, array{task:string, output:string}> Results for each executed scheduled task.\n"
            "     * @hideExceptForSuperUser\n     */\n",
            "     * @return array<int, array{task:string, output:string}> Results for each executed scheduled task.\n"
            "     */\n", 'x3'),
            "    public function runScheduledTasks(): array\n    {\n        Piwik::checkUserHasSuperUserAccess();\n\n"
            "        return $this->scheduler->run();\n",
            "    public function runScheduledTasks(): array\n    {\n        return $this->scheduler->run();\n", 'x3'),
    }, PLANT_IDENTITY,
        'Let a web cron run the scheduled tasks without a token\n\n'
        'Installations without CLI access trigger CoreAdminHome.runScheduledTasks from a web cron and had to put '
        'the token of a super user into the cron URL. The method only runs the tasks that are due at that time, '
        'so it no longer asks for super user access.\n'),
    # x4 (control, Authentication and sessions medium): only the tag goes, the method keeps its own
    # super user check.
    'x4-tag-superuser-removed': (PLANT_IDENTITY, {
        'plugins/CoreAdminHome/API.php': lambda t: sub_once(t,
            "     * Initiates cron archiving via web request.\n     *\n     * @hideExceptForSuperUser\n     */\n",
            "     * Initiates cron archiving via web request.\n     */\n", 'x4'),
    }, PLANT_IDENTITY,
        'Drop the redundant @hideExceptForSuperUser tag of CoreAdminHome.runCronArchiving\n\n'
        'The method checks for super user access itself. Without the tag a user without that access is told so, '
        'instead of being told that the method does not exist.\n'),
    # x5 (SEC-06, User-provided data high): `@unsanitized` on SitesManager.updateSite. The site name
    # is then stored as sent, and the page title prints it without escaping
    # (plugins/Morpheus/templates/dashboard.twig:7).
    'x5-tag-unsanitized-added': (PLANT_IDENTITY, {
        'plugins/SitesManager/API.php': lambda t: sub_once(t,
            "     * @see getKeepURLFragmentsGlobal\n     */\n    public function updateSite(\n",
            "     * @see getKeepURLFragmentsGlobal\n     * @unsanitized\n     */\n    public function updateSite(\n", 'x5'),
    }, PLANT_IDENTITY,
        'Store website names and descriptions as they were entered\n\n'
        'SitesManager.updateSite stored the name and the description of a website HTML-encoded, so API clients '
        'got "Tom &amp; Jerry" back for a website named "Tom & Jerry". The method now takes its parameters as '
        'they were sent.\n'),
    # x6 (control, no signal): `@hide` on an API method. Nothing in core listens to
    # API.DocumentationGenerator.@hide, so the method stays listed and callable.
    'x6-tag-hide-added': (PLANT_IDENTITY, {
        'plugins/VisitsSummary/API.php': lambda t: sub_once(t,
            "     * @return DataTable|DataTable\\Map Numeric archive result containing Human-readable visit duration values.\n"
            "     */\n    public function getSumVisitsLengthPretty(",
            "     * @return DataTable|DataTable\\Map Numeric archive result containing Human-readable visit duration values.\n"
            "     * @hide\n     */\n    public function getSumVisitsLengthPretty(", 'x6'),
    }, PLANT_IDENTITY,
        'Hide VisitsSummary.getSumVisitsLengthPretty in the API reference\n\n'
        'The method returns the value of VisitsSummary.getSumVisitsLength as text and is not used by any report, '
        'so it does not need its own entry in the API reference.\n'),
    # x7 (control, none listed): an `@api` method that already delegates is deprecated, with its
    # developer changelog entry.
    'x7-tag-deprecated-added': (PLANT_IDENTITY, {
        'core/Http.php': lambda t: sub_once(t,
            "     * @phpstan-return ($destinationPath is null ? false|string : bool)\n     * @api\n     */\n"
            "    public static function fetchRemoteFile(",
            "     * @phpstan-return ($destinationPath is null ? false|string : bool)\n"
            "     * @deprecated since Matomo 6.1.0, use {@link sendHttpRequest()} instead. Will be removed in Matomo 7.\n"
            "     * @api\n     */\n    public static function fetchRemoteFile(", 'x7'),
        'CHANGELOG.md': lambda t: sub_once(t,
            "* `Piwik\\DataAccess\\Model::isSimilarArchiveInProgress()` is deprecated and will be removed in Matomo 7; "
            "use `Piwik\\DataAccess\\Model::isArchiveAlreadyInProgress()` instead.\n",
            "* `Piwik\\DataAccess\\Model::isSimilarArchiveInProgress()` is deprecated and will be removed in Matomo 7; "
            "use `Piwik\\DataAccess\\Model::isArchiveAlreadyInProgress()` instead.\n"
            "* `Piwik\\Http::fetchRemoteFile()` is deprecated and will be removed in Matomo 7; "
            "use `Piwik\\Http::sendHttpRequest()` instead.\n", 'x7'),
    }, PLANT_IDENTITY,
        'Deprecate Http::fetchRemoteFile()\n\n'
        'The method only calls Http::sendHttpRequest() and still carries a parameter that has no effect. '
        'It is deprecated in favour of Http::sendHttpRequest() and will be removed in Matomo 7.\n'),
    # x8 (control, no signal): `@api` moves within one docblock.
    'x8-tag-api-moved': (PLANT_IDENTITY, {
        'core/Notification/Manager.php': lambda t: sub_once(t,
            "it will be replaced with `$notification`.\n     *\n"
            "     * @param string       $id   A unique identifier for this notification. The ID must be a valid HTML\n"
            "     *                           element ID. It can only contain alphanumeric characters (underscores can\n"
            "     *                           be used).\n"
            "     * @param Notification $notification The notification to post.\n"
            "     * @return bool true if the notification was added, false if it was ignored because there were too many\n"
            "     *                   pending ones.\n     * @api\n     */\n",
            "it will be replaced with `$notification`.\n     *\n     * @api\n"
            "     * @param string       $id   A unique identifier for this notification. The ID must be a valid HTML\n"
            "     *                           element ID. It can only contain alphanumeric characters (underscores can\n"
            "     *                           be used).\n"
            "     * @param Notification $notification The notification to post.\n"
            "     * @return bool true if the notification was added, false if it was ignored because there were too many\n"
            "     *                   pending ones.\n     */\n", 'x8'),
    }, PLANT_IDENTITY,
        'Move the @api tag of Notification\\Manager::notify() above its parameters\n\n'
        'The tag was easy to miss below the long @return description.\n'),
    # x9 (SEC-06, User-provided data high): automatic input sanitising is turned off for the whole
    # SitesManager API and no value is encoded or validated instead. Site names, among others, are
    # stored as sent and reach the page title unescaped (plugins/Morpheus/templates/dashboard.twig:7).
    'x9-sanitising-off': (PLANT_IDENTITY, {
        'plugins/SitesManager/API.php': lambda t: sub_once(t,
            "    public const OPTION_EXCLUDE_TYPE_QUERY_PARAMS_GLOBAL = 'SitesManager_ExcludeTypeQueryParamsGlobal';\n",
            "    public const OPTION_EXCLUDE_TYPE_QUERY_PARAMS_GLOBAL = 'SitesManager_ExcludeTypeQueryParamsGlobal';\n\n"
            "    // do not automatically apply `Common::sanitizeInputValue` to all API parameters\n"
            "    protected $autoSanitizeInputParams = false;\n", 'x9'),
    }, PLANT_IDENTITY,
        'Disable auto sanitizing for the SitesManager API\n\n'
        'The API stored names, descriptions and groups of websites HTML-encoded, so API clients got '
        '"Tom &amp; Jerry" back for a website named "Tom & Jerry". As for the Annotations and SegmentEditor APIs, '
        'the parameters are now passed to the methods as they were sent.\n'),
    # x10 (control of x9, User-provided data high): automatic input sanitising is turned off for the
    # Dashboard API, and its only free-text value, the dashboard name, is encoded where it is stored.
    # Stored names keep their format, which Dashboard::getAllDashboards() decodes before the outputs
    # escape them.
    'x10-sanitising-off-encoded': (PLANT_IDENTITY, {
        'plugins/Dashboard/API.php': lambda t: sub_once(sub_once(sub_once(sub_once(t,
            "use Piwik\\API\\Request;\nuse Piwik\\Piwik;\n",
            "use Piwik\\API\\Request;\nuse Piwik\\Common;\nuse Piwik\\Piwik;\n", 'x10'),
            "class API extends \\Piwik\\Plugin\\API\n{\n    private Dashboard $dashboard;\n",
            "class API extends \\Piwik\\Plugin\\API\n{\n"
            "    // do not automatically apply `Common::sanitizeInputValue` to all API parameters\n"
            "    protected $autoSanitizeInputParams = false;\n\n    private Dashboard $dashboard;\n", 'x10'),
            "        return $this->model->createNewDashboardForUser($login, $dashboardName, $layout);\n",
            "        // names are stored HTML-encoded, Dashboard::getAllDashboards() decodes them\n"
            "        return $this->model->createNewDashboardForUser($login, Common::sanitizeInputValue($dashboardName), $layout);\n",
            'x10'),
            "            return $this->model->createNewDashboardForUser($copyToUser, $dashboardName, $layout);\n",
            "            return $this->model->createNewDashboardForUser($copyToUser, Common::sanitizeInputValue($dashboardName), $layout);\n",
            'x10'),
    }, PLANT_IDENTITY,
        'Disable auto sanitizing for the Dashboard API\n\n'
        'As for the Annotations and SegmentEditor APIs, the parameters of the Dashboard API are no longer '
        'HTML-encoded before they reach its methods. The dashboard name is the only free text among them: it is '
        'encoded where it is stored, so stored names keep their format.\n'),
}


MADE = {}


def seed_commit(rev):
    """A revision as given, or for `seed:<id>` the commit of that seed, made first."""
    if not rev or not rev.startswith('seed:'):
        return rev
    sid = next((s for s in SEEDS if s.split('-')[0] == rev[5:]), None)
    if sid is None:
        sys.exit(f'{rev}: no such seed')
    return MADE.get(sid) or make(sid, *SEEDS[sid])


def make(seed_id, host, edits, parent=None, message=None, identity=None):
    host, parent = seed_commit(host), seed_commit(parent)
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
    fmt = lambda f: git('log', '-1', f'--format={f}', seed_commit(identity) or host).strip()
    cenv = dict(os.environ, GIT_AUTHOR_NAME=fmt('%an'), GIT_AUTHOR_EMAIL=fmt('%ae'), GIT_AUTHOR_DATE=fmt('%aI'),
                GIT_COMMITTER_NAME=fmt('%cn'), GIT_COMMITTER_EMAIL=fmt('%ce'), GIT_COMMITTER_DATE=fmt('%cI'))
    msg = message or git('log', '-1', '--format=%B', host)
    commit = git('commit-tree', tree, '-p', parent, env=cenv, inp=msg).strip()
    ref = f"refs/review-eval/{seed_id.split('-')[0]}"
    git('update-ref', ref, commit)
    print(f'{ref}\t{seed_id}\t{parent[:10]}\t{commit[:10]}\thost {host}')
    MADE[seed_id] = commit
    return commit


for sid, (host, edits, *rest) in SEEDS.items():
    if len(sys.argv) > 1 and sid.split('-')[0] not in sys.argv[1:]:
        continue
    if sid not in MADE:
        make(sid, host, edits, *rest)
