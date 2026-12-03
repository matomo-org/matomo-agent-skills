---
set: repo
title: Repository hygiene
applies: ["**"]
---

# Repository hygiene

Mechanical checks that apply to every change. They are cheap: run them in every review.

### REPO-01 · No conflict markers or merge leftovers
`release` `blocking`

Check: `git diff <range> | grep -nE '^\+(<<<<<<<|=======|>>>>>>>)( |$)'` (a lone `=======` can be a Markdown heading underline)
Check: `git diff --name-only --diff-filter=A <range> | grep -E '\.(orig|rej)$'`

### REPO-02 · No debug leftovers or local paths
`release` `major`

Added lines contain no `var_dump`, `print_r`, `die(`, `console.log`, `debugger`, `error_log` debugging,
or absolute local paths (`/home/`, `/Users/`, `C:\`). Credentials are `SEC-09`.

Check: `git diff <range> -- . ':!**/vue/dist/**' ':!*.min.js' | grep -nE '^\+.*(var_dump|print_r\(|die\(|error_log\(|console\.log|debugger;|/home/|/Users/)'`

### REPO-03 · Dependency manifests move together
`release` `blocking`

A `composer.json` or `package.json` dependency change updates the matching lock file in the same
change, and vice versa. New dependencies are justified and compatible with `php_min`.

Check: `git diff --name-only <range> | grep -E '(composer|package)(-lock)?\.(json|lock)$'`

### REPO-04 · Submodule pointer moves are intended
`release` `major`

Every moved submodule (bundled plugins, `misc/log-analytics`, icons) belongs to the change's
purpose. Unrelated pointer bumps ship other teams' unreleased work. A move whose submodule commits
only update tests or expected files for the change is intended; when those commits cannot be read,
a description or commit message saying so is enough.

Check: `git diff --raw <range> | awk '$1 ~ /160000/ || $2 ~ /160000/'`; for each moved path,
`git log --format=%B <range> | grep -n -i -e submodule -e '<name>'` (`<name>` = the path's last
segment), and its commits when present: `git -C <path> log --oneline <old>..<new>`

### REPO-05 · Generated artefacts are rebuilt
`release` `blocking`

Sources and their committed build output change together: `vue/dist` (`VUE-02`), CoreVue polyfills,
`js/piwik.min.js` plus the root `piwik.js` / `matomo.js` after `js/piwik.js` changes,
`plugins/<Plugin>/tracker.min.js` after that plugin's `tracker.js` changes, generated `Intl` data.

### REPO-06 · No accidental file changes
`quality` `minor`

No mode-only changes, line-ending churn, editor files or unrelated formatting.

Check: `git diff --summary <range> | grep 'mode change'`

### REPO-07 · No unowned TODOs or commented-out code
`quality` `minor`

Added lines carry no `TODO`, `FIXME` or `XXX` without an issue link, and no commented-out code.

Check: `git diff <range> -- . ':!**/vue/dist/**' ':!*.min.js' | grep -nE '^\+.*\b(TODO|FIXME|XXX)\b'`

### REPO-08 · Third-party code that ships has a compatible licence
`release` `major`

New or updated third-party code that ships (Composer `packages`, non-dev npm packages, code under
`libs/`, fonts) carries a licence compatible with the component's own (`plugin.json` `license`;
core: GPL-3.0-or-later), stated in the package metadata or, for files, in `LEGALNOTICE`. A licence
that changes in an update counts as new.

Check: `git diff <range> -- composer.lock | grep -nE -A2 '^@@|^\+ {12}"name"|^[+ ] {12}"license"'`
with `git show <head>:composer.lock | grep -n '"packages-dev"'` (hunks below that line are dev)
Check: `git diff <range> -- ':(glob)**/package-lock.json' ':(exclude,glob)**/tests/**' | grep -nE '^\+ {4}"node_modules/|^\+ {6}"(license|dev)"'`
Check: `git diff --name-status --diff-filter=AM <range> -- 'libs/' '*.woff' '*.woff2' '*.ttf' '*.otf' LEGALNOTICE`
