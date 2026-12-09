---
set: security
title: Security and privacy
applies: ["**"]
---

# Security and privacy

Cross-cutting invariants. Framework sinks have their concrete rule in their own set (`TWIG-01`,
`VUE-01`); report a sink violation once, under the framework rule. Every rule here is `locked`.

### SEC-01 · Public API methods enforce access
`release` `blocking` `locked`

Every externally callable public method in `API.php` (no `@ignore`) calls an appropriate
`Piwik::checkUserHas*Access()` / `Piwik::checkUserHasCapability()` before reading protected data or
mutating state. When a method accepts several sites, the check covers every site it touches. No
docblock tag is an access check: a method keeps its own check under `@hideExceptForSuperUser`, and
removing `@ignore` makes it externally callable.

Check: `rg 'public function |checkUserHas' plugins/<Plugin>/API.php`

Check: `git diff <range> -- '*API.php' | grep -nE '^-\s*/?\*+\s*@(ignore|hideExceptForSuperUser)\b'`

### SEC-02 · Access level matches the operation
`release` `blocking` `locked`

Reads use view access; create, update, delete and settings changes use write or admin access; super
user checks only for genuinely global operations. A gate on one parameter does not authorise a
second parameter that selects which state gets written.

### SEC-03 · State-changing controller actions are CSRF-protected
`release` `blocking` `locked`

Controller actions that change state validate the token (`$this->checkTokenInUrl()` or
`Nonce::checkNonce()`), and the UI request that triggers them sends it through Matomo's supported
client flow (`AjaxHelper`, form nonce field). State changes are never reachable by a plain GET link
without a token. The rule is met when the token is checked before any state changes; how a token is
discarded or renewed after a failed check is house style, not this rule.

Check: `rg "checkTokenInUrl|Nonce::(getNonce|checkNonce)" plugins/<Plugin>/Controller.php`

### SEC-04 · SQL binds values and whitelists identifiers
`release` `blocking` `locked`

Dynamic values are bound parameters. Request-, database- or user-derived values are never
concatenated into SQL. Identifiers that cannot be bound (column, direction, table suffix) are
checked against a fixed whitelist. Table names go through `Common::prefixTable()`.

Check: `git diff <range> -- '*.php' | grep -nE '^\+.*(SELECT|INSERT|UPDATE|DELETE|WHERE|ORDER BY).*(\.\s*\$|\{\$)'`

### SEC-05 · No raw superglobals
`release` `major` `locked`

Request handling does not read `$_GET`, `$_POST`, `$_REQUEST` or `$_COOKIE` directly: use
`Request::fromRequest()`, or `Request::fromGet()` / `Request::fromPost()` when a value must come only
from that method (a state change accepted only via POST). Cookies go through `Piwik\Cookie`; the
current URL and host through `Url::getCurrentUrl()` / `Url::getCurrentHost()`; the client IP through
`IP::getIpFromHeader()` rather than `$_SERVER`.

Check: `git diff <range> -- '*.php' ':!**/tests/**' | grep -nE '^\+.*\$_(GET|POST|REQUEST|COOKIE)|^\+.*\$_SERVER\[.(HTTP_|REMOTE_ADDR|REQUEST_URI|QUERY_STRING)'`

### SEC-06 · Typed input is still untrusted at the sink
`release` `blocking` `locked`

A typed getter does not make a value safe for HTML, SQL fragments, redirects, file paths, shell
arguments, URLs fetched server-side, or `unserialize`. Validate and encode for the destination sink.
Turning off `autoSanitizeInputParams` for an API class or adding `@unsanitized` to a method makes
every affected parameter raw: each one is validated or encoded at its sink in the same change.
Values outside the accepted set are rejected with an error, never silently folded into a default; any
error that stops the value from being used (an exception, an error response) counts as rejection (its
class is `PHP-09`). This applies to request, tracking, API and console input; config and option values
are `PHP-08`'s and may fall back to their documented default.

Check: `git diff <range> -- '*API.php' | grep -nE '^\+.*autoSanitizeInputParams\s*=\s*false|^\+\s*/?\*+\s*@unsanitized\b'`

### SEC-07 · Untrusted content never reaches a raw HTML sink
`release` `blocking` `locked`

No request-, database- or user-controlled content is output as raw HTML without a proven safety
guarantee. Concrete sinks: Twig `|raw` → `TWIG-01`; Vue `v-html` → `VUE-01`; jQuery `.html()` and
`innerHTML` in legacy JS follow the same principle.

### SEC-08 · Server-side requests, files, shell, deserialisation
`release` `blocking` `locked`

URLs fetched server-side from user input are validated against scheme and host rules (SSRF). File
paths built from input are constrained to their intended directory (no traversal). Shell arguments
are escaped (`escapeshellarg`) or avoided. Untrusted data is never passed to native `unserialize`;
use `Common::safe_unserialize()` or JSON.

### SEC-09 · Secrets stay secret
`release` `major` `locked`

`token_auth`, passwords, API keys and comparable secrets are not logged, echoed, put into exception
messages, diagnostics or URLs, except where an established Matomo flow requires it. Parameters that
carry secrets use `#[\SensitiveParameter]` (attribute on its own line, one parameter per line).

### SEC-10 · Client-controlled work is bounded
`release` `blocking` `locked`

Any processing whose cost grows with a client-controlled value (string length, array size, number of
ids, date range, recursion depth) has a size bound enforced before the work runs. Clamping a value
that is then used as an identity (primary key, join column) is not a bound: it merges distinct
inputs.

The rule is about amplification: work per element that costs far more than reading the element
(a query, remote call, file or archive operation per id, per date or per segment part), cost that
grows faster than the input (nested loops, recursion, regex backtracking), or a value that sets the
size of the work without being part of the request (a limit, a count, a date range). A single
linear pass over a value the request already carries — escaping, hashing, copying, splitting it
once — is bounded by the server's request size limit and is not a finding.

### SEC-11 · Privacy settings and data subject rights hold
`release` `blocking` `locked`

New tracking, storage or export of personal data respects opt-out, consent, IP anonymisation and
the other `PrivacyManager` settings. A new table or column that holds visitor data is reached by
GDPR erasure and export, by log-data retention (raw data deletion) and by deleted-site cleanup, and
each row it deletes belongs to one subject. Nothing re-identifies visitors unexpectedly.

### SEC-12 · Private vulnerability reports stay private
`process` `blocking` `locked`

A fix for a privately reported vulnerability keeps reporter names, report IDs, private links, the
report's exact payload and any description of the attack out of every committed file (snapshots and
screenshots included), commit message and the pull request text. Its tests use hostile values written
for them. A description of the attack is prose, comments and test names included, that tells how to
exploit the code before the change: the steps, or the path from an entry point to an effect ("a
crafted parameter runs as script when an admin opens the report"). Naming the kind of weakness and the
enforced behaviour ("rejects `javascript:` URLs", "escapes the label in the tooltip") is not one, nor
is test code. A review without the report does not guess where a value came from: in any change it
reports only a description of the attack, and a name, ID, link or value that the change's own text
ties to a vulnerability report. A test value by itself is never a finding. Checked while developing and in the developer review,
before anything is pushed: once a pull request exists, its text and commits are public, so the CI
review does not check it.
