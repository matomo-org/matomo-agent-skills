---
name: matomo-api-development-rules
description: Apply Matomo plugin API guardrails for API.php method design, request-facing parameter contracts, return-value consistency, caller-error exceptions, and API-layer delegation. Use this skill when reviewing or authoring changes in plugins/*/API.php, exceptions thrown by plugins/*/Controller.php actions, or closely related Matomo API flows.
---

# Matomo API Development Rules

## Overview

Use this skill for Matomo plugin API design and implementation rules in `plugins/*/API.php`, and for the exceptions that API methods and controller actions throw for caller errors.
Use `matomo-security-rules` for access control, request trust boundaries, and token/security checks.
Use `matomo-documentation` for detailed PHPDoc requirements.
Use `matomo-plugin-architecture` for broader plugin structure, event registration, and cross-plugin boundary rules outside the API-layer contract itself.

## Trigger Conditions

Use this skill when the task involves one or more of:

1. New or changed methods in `plugins/*/API.php`.
2. API method signature changes.
3. API request parameter normalization or validation.
4. API return-type or return-shape changes.
5. Logic moved into or out of API classes.
6. Exceptions thrown for caller errors in `plugins/*/API.php` methods or `plugins/*/Controller.php` actions.

## Rules

1. API layer responsibility:
- API methods should expose request-facing operations and delegate business logic to models, archivers, or supporting services.
- Do not put controller concerns, view rendering, or archiving implementation directly in API methods.

2. Public parameter contracts:
- Public API method parameters should reflect the request-facing contract, not incidental internal flexibility.
- When a parameter accepts a constrained set of values, validate or normalize that set explicitly.

3. Boolean request parameters:
- Do not rely on loose PHP truthiness for request booleans such as `"0"`, `"1"`, `"true"`, or `"false"`.
- Prefer native `bool` type hints when the API proxy handles the request parameter directly, or `Request::fromRequest()->getBoolParameter()` when reading request values explicitly.

4. Enum-like request parameters:
- Validate fixed-value parameters such as period or mode inputs against the accepted set instead of forwarding unchecked strings.

5. Return consistency:
- If a method can return `null`, the implementation and documentation should consistently reflect that.
- Do not introduce new `false` sentinels for “not found” or “no result” when `null` is the clearer contract.

6. DataTable return clarity:
- Methods returning report data should consistently return the expected DataTable type family instead of switching shapes implicitly without documentation.

7. Type normalization near boundaries:
- Normalize database-derived numeric identifiers before relying on strict comparisons or returning them as part of API output.
- Keep this focused on API correctness, not general internal type cleanup.

8. `@ignore` and non-exposed helpers:
- `@ignore` on a public `API.php` method prevents API-proxy exposure.
- Treat public `API.php` methods marked `@ignore` as exceptional and avoid introducing them without a clear reason.
- If a helper is not meant to be part of the public API surface, prefer plugin or helper classes unless keeping it in `API.php` matches an established Matomo pattern.

9. Documentation and security handoff:
- This skill owns the request-facing API contract itself.
- Use `matomo-documentation` only for how that contract is expressed in PHPDoc.
- If `autoSanitizeInputParams` or `@unsanitized` affects how API inputs are handled, review that trust-boundary behavior with `matomo-security-rules`.

10. Caller-error exceptions in API methods and controller actions:
- For an error the caller caused, throw an exception that implements `Piwik\Http\HttpCodeException`, and pass its 4xx code to the parent constructor, as `BadRequestException` does. Any other exception is a plain exception here, including `\Exception`, `\InvalidArgumentException`, `InvalidRequestParameterException` and `Piwik\Validators\Exception`.
- Uncaught in a controller action: a plain exception gives HTTP 500 and an error log. A 4xx `HttpCodeException` gives its own status code and only a debug log (`ExceptionHandler::dieWithHtmlErrorPage()`).
- In an API request: both return `{"result":"error"}`. A plain exception is logged as an error. A 4xx `HttpCodeException` is logged at debug level (`API\Request::process()`) and, on a root API request, sets the status code (`ResponseBuilder::getResponseException()`).
- Caught by the action itself and rendered with `ResponseBuilder::getResponseException()`: no status code and no log either way, so this rule does not apply.
- Invalid or missing input: `Piwik\Http\BadRequestException` (400).
- Unknown item, such as a goal or report: `Piwik\Exception\ThingNotFoundException` (404), thrown after the access check. When the caller must not learn whether the item exists, follow `matomo-security-rules` instead.
- Unknown website: `Piwik\Exception\UnexpectedWebsiteFoundException` (400), which `new Site($idSite)` already throws. Like the 404, it comes after the access check.
- Missing access: the access checks of `matomo-security-rules`, which throw `Piwik\NoAccessException` (401). In a controller action, the `Login` plugin handles it and usually shows the login page.
- A refusal the code makes itself, outside those access checks, such as a disabled feature: `Piwik\Exception\NoPrivilegesException`. Pass 403 when the action is forbidden for this user. Its default 401 is for a user who must confirm their identity again. It does not lead to the login page, and it does not replace an access check.
- An error page that then redirects, in a controller action only: `Piwik\Exception\RedirectException` (400 by default).
- When no core exception fits, add a small exception class that implements `HttpCodeException` instead of falling back to a plain exception. Do not copy one that core already has. Give it the 4xx code that fits, not always 400, as `plugins/Goals/Recommendations/ScanAlreadyRunningException.php` does with 429.
- Keep a plain exception for server-side failures the caller cannot fix.
- The rule covers every caller-error exception that a touched API method or action lets reach the caller, including those thrown by the plugin classes it delegates to (rule 1).
- Exceptions raised by core code are not findings. A missing or invalid parameter of an API method's signature already gives a 400 (`API\Proxy`). In a controller action, a missing parameter read with a `Request` getter of rule 3 still gives a 500.
- A `throw` is existing when the base branch already throws it for the same case, even from another line or class.
- Convert an existing `throw` in an API method only when that is the purpose of the change, and add a CHANGELOG entry: on a root API request the status goes from 200 to 4xx, which API clients and custom `AjaxHelper` error callbacks can see.
- Review severity: report a plain exception that the diff adds for a caller error, and that is not existing, as `Low / Polish`, not blocking. Do not report existing throws, or ones the action catches itself.

## Command Selection

### API Surface

- Find public API methods:
  - `rg 'public function ' plugins/<Plugin>/API.php`

### Boundary and Delegation Checks

- Find request normalization:
  - `rg 'Request::fromRequest|Common::getRequestVar|filter_var' plugins/<Plugin>/API.php`
- Find the plain exceptions most often thrown in API methods or controller actions (classes they delegate to are not searched):
  - `rg -n --max-depth 1 'throw new \\?(Exception|InvalidArgumentException|InvalidRequestParameterException|ValidatorException)\(' plugins/<Plugin> -g 'API.php' -g 'Controller.php'`
- Find low-level DB or view usage inside API classes:
  - `rg 'Db::|fetch[A-Z][A-Za-z]+|query\(|exec\(|new View' plugins/<Plugin>/API.php`

## Routing Logic

1. If a diff changes `plugins/*/API.php`, apply this skill.
2. If a diff changes API method signatures or request parameter normalization outside `API.php`, apply this skill if the behavior feeds public API methods.
3. If a diff changes public API docs, pair this skill with `matomo-documentation`.
4. If a diff changes access checks or token handling in API code, pair this skill with `matomo-security-rules`.
5. If a diff adds or changes a `throw` in a `plugins/*/Controller.php` action, apply rule 10 of this skill.

## Examples

- "Review a new `plugins/MyPlugin/API.php` method"
  - Verify the method exposes a clear request-facing contract and delegates non-API work.
- "Review a new boolean API parameter"
  - Verify the code avoids loose truthiness and uses native `bool` handling or `getBoolParameter()` as appropriate.
- "Review an API method that may not find a record"
  - Verify the return contract is consistent and does not introduce a new `false` sentinel.
- "Review an API method or controller action that rejects invalid input"
  - Verify it throws `BadRequestException` or another `HttpCodeException` with a 4xx code, not a plain exception.
