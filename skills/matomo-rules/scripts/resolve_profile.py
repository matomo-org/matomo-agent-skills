#!/usr/bin/env python3
"""Resolve the effective Matomo rule profile for a set of changed paths.

Maps every changed path to its owning component (Matomo core or a plugin), derives the
component's PHP / Matomo version envelope, applies `matomo-skills` blocks from AGENTS.md, and
lists the rule files an agent has to read and the files of added risk areas. See
references/profiles.md for the contract.

The root is one of three layouts (`layout` in the output): a Matomo checkout (`core`), a plugin
repository (`plugin`), or a host repository (`host`) that vendors Matomo core as tracked files in
one immediate subdirectory (`core_dir`), such as Matomo for WordPress with core under `app/`. In a
host repository, paths under the core dir belong to core or its plugins (files relative to the core
dir), `plugins/<Name>` at the host root is a `plugin-host` component, everything else is the `host`
component, and the profile that applies to every component is the host root's AGENTS.md block,
never the vendored core's. A `--root` below a host repository's top level holding files the host
tracks (the core dir, `<core dir>/plugins/<Name>`, `plugins/<Name>`; not a directory that is its own
repository or that the host does not track) resolves from the host repository's top level.

It also lists the companion skills installed next to this skill (`installed_companion_skills`: the
skill directories beside `matomo-rules` in the directory the script was invoked through, symlinks
not resolved, minus the skills of this repository) and, per component, the companion skills its
profile requires or excludes and the required ones that are not installed, and the absolute
directories of the installed companion skills it does not exclude (`companion_evidence_dirs`). See
references/companion-skills.md.

Exit codes: 0 ok, 1 invalid profile (details in output and on stderr), 2 usage/environment error,
3 the root is neither a Matomo checkout, a plugin repository nor a host repository with exactly one
vendored core (`out_of_scope` in the output). Python 3 standard library only.
"""

import argparse
import json
import os
import re
import subprocess
import sys



def logical_abspath(path):
    """`path` made absolute against the logical working directory: `$PWD` when it names the same
    directory as `os.getcwd()`, which resolves symlinks. Run from inside a skill set (a directory of
    symlinked skills), the script then still sees the set's other skills."""
    if os.path.isabs(path):
        return os.path.normpath(path)
    cwd, pwd = os.getcwd(), os.environ.get("PWD")
    try:
        if pwd and os.path.isabs(pwd) and os.path.samefile(pwd, cwd):
            cwd = pwd
    except OSError:
        pass
    return os.path.normpath(os.path.join(cwd, path))


# Run as a script, `sys.argv[0]` is the path as invoked; `__file__` is already made absolute against
# the physical working directory.
SKILL_DIR = os.path.dirname(os.path.dirname(logical_abspath(
    sys.argv[0] if __name__ == "__main__" and sys.argv[0] else __file__)))
RULES_DIR = os.path.join(SKILL_DIR, "rules")
VARIANTS_DIR = os.path.join(SKILL_DIR, "variants")
RISK_FILE = os.path.join(SKILL_DIR, "references", "risk.md")

# Minimum PHP per Matomo major, used when a plugin declares no `require.php`.
PHP_MIN_BY_MATOMO_MAJOR = {3: "5.5.9", 4: "7.2.5", 5: "7.2.5", 6: "8.1.0"}

PROFILE_KEYS = {"php", "matomo", "variants", "exclude", "rules", "risk_areas", "companion_skills"}
COMPANION_MODES = ("require", "exclude")
# The Matomo skills: this repository's, and those of its sibling branches. Never companion skills,
# wherever and however they are installed. A name list, not a `matomo-` prefix: third-party skills
# with such names exist.
OWN_SKILLS = {"matomo-ci-review", "matomo-dev-review", "matomo-develop", "matomo-orchestrate",
              "matomo-qa", "matomo-rules"}
SKILL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
RULE_HEADING = re.compile(r"^### ([A-Z][A-Z0-9]*-[A-Z]?\d+) · (.+)$")
TAG = re.compile(r"`([a-z]+)`")
TIERS = {"release", "quality", "process"}
SEVERITIES = {"blocking", "major", "minor"}
AREA_TABLE = re.compile(r"^\|\s*Level\s*\|\s*When\s*\|\s*Expected tests and evidence\s*\|\s*$",
                        re.M)
AREA_LEVEL = re.compile(r"^\|\s*(low|medium|high)\s*\|", re.M)


class ProfileError(Exception):
    pass


# ---------------------------------------------------------------------------- parsing helpers

def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def parse_frontmatter(text, path):
    if not text.startswith("---\n"):
        raise ProfileError(f"{path}: missing frontmatter")
    end = text.find("\n---", 4)
    if end < 0:
        raise ProfileError(f"{path}: unterminated frontmatter")
    meta = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ProfileError(f"{path}: bad frontmatter line {line!r}")
        value = value.strip()
        if value.startswith("["):
            try:
                meta[key.strip()] = json.loads(value)
            except ValueError as exc:
                raise ProfileError(f"{path}: bad list for {key.strip()}: {exc}")
        else:
            meta[key.strip()] = unquote(value)
    return meta, text[end + 4:]


def parse_rules(body, path):
    rules = {}
    lines = body.splitlines()
    for i, line in enumerate(lines):
        match = RULE_HEADING.match(line)
        if not match:
            if line.startswith("### ") and re.match(r"^### [A-Z][A-Z0-9]*-", line):
                raise ProfileError(f"{path}: malformed rule heading {line!r}")
            continue
        rule_id = match.group(1)
        tag_line = next((l for l in lines[i + 1:] if l.strip()), "")
        tags = TAG.findall(tag_line)
        tier = next((t for t in tags if t in TIERS), None)
        severity = next((t for t in tags if t in SEVERITIES), None)
        if not tier or not severity:
            raise ProfileError(f"{path}: {rule_id} needs a tier and a severity tag")
        if rule_id in rules:
            raise ProfileError(f"{path}: duplicate rule id {rule_id}")
        rules[rule_id] = {"tier": tier, "severity": severity, "locked": "locked" in tags,
                          "title": match.group(2).strip(), "file": path}
    return rules


def load_rule_file(path):
    meta, body = parse_frontmatter(read(path), path)
    return meta, parse_rules(body, path)


def unquote(value):
    """`value` without its enclosing quotes; in a single-quoted value `''` is one quote, as in YAML."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1].replace("''", "'") if value[0] == "'" else value[1:-1]
    return value


def strip_comment(value):
    """`value` without a trailing comment: outside quotes, a `#` that starts the value or follows
    whitespace, and is itself followed by whitespace or the end of the line, starts one. So
    `see #123` and `#123 legacy` stay whole. In a single-quoted string `''` is a quote, as in YAML;
    in a double-quoted one `\\"` is."""
    quote, i = None, 0
    while i < len(value):
        char = value[i]
        if quote == "'" and value.startswith("''", i):
            i += 2
            continue
        if quote == '"' and char == "\\":
            i += 2
            continue
        if quote:
            quote = None if char == quote else quote
        elif char in "\"'" and (i == 0 or value[i - 1].isspace()):
            quote = char
        elif char == "#" and (i == 0 or value[i - 1].isspace()) \
                and (i + 1 == len(value) or value[i + 1].isspace()):
            return value[:i].strip()
        i += 1
    return value.strip()


def parse_profile_block(text, path):
    """Parse the restricted-YAML `matomo-skills` block(s) of an AGENTS.md file."""
    blocks = re.findall(r"^```matomo-skills[ \t]*\n(.*?)^```", text, re.M | re.S)
    if not blocks:
        return None
    if len(blocks) > 1:
        raise ProfileError(f"{path}: more than one matomo-skills block")
    profile, current = {}, None
    for raw in blocks[0].splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0:
            key, sep, value = line.partition(":")
            key = key.strip()
            value = strip_comment(value)
            if not sep or key not in PROFILE_KEYS:
                raise ProfileError(f"{path}: unknown profile key {key!r} "
                                   f"(allowed: {', '.join(sorted(PROFILE_KEYS))})")
            value = value.strip()
            profile[key] = unquote(value) if value else None
            current = key if not value else None
        elif current is None:
            raise ProfileError(f"{path}: unexpected indented line {line!r}")
        elif line.startswith("- "):
            if profile[current] is None:
                profile[current] = []
            if not isinstance(profile[current], list):
                raise ProfileError(f"{path}: {current} mixes list and map entries")
            profile[current].append(unquote(strip_comment(line[2:])))
        else:
            key, sep, value = line.partition(":")
            if not sep:
                raise ProfileError(f"{path}: bad line under {current}: {line!r}")
            if profile[current] is None:
                profile[current] = {}
            if not isinstance(profile[current], dict):
                raise ProfileError(f"{path}: {current} mixes list and map entries")
            profile[current][unquote(key.strip())] = unquote(strip_comment(value))
    for key in ("php", "matomo"):
        if key in profile and not isinstance(profile[key], str):
            raise ProfileError(f"{path}: {key} must be a constraint string")
    for key in ("variants", "exclude"):
        if key in profile and not isinstance(profile[key], dict):
            raise ProfileError(f"{path}: {key} must be a map")
    for key in ("rules", "risk_areas"):
        if key in profile and not isinstance(profile[key], list):
            raise ProfileError(f"{path}: {key} must be a list")
    if "companion_skills" in profile:
        profile["companion_skills"], invalid = parse_companion_map(profile["companion_skills"], path)
        if invalid:
            profile["companion_invalid"] = invalid
    return profile


def parse_companion_map(entries, path):
    """The `companion_skills` map as (valid entries: bare skill name -> `require` or `exclude`,
    invalid entries: name -> error message). An invalid entry does not drop the valid ones: a value
    other than `require` or `exclude`, a name that is not bare (`<set>:<skill>`, a path), a Matomo
    skill (`OWN_SKILLS`). A key that is not a map is one invalid entry named `companion_skills`."""
    if not isinstance(entries, dict):
        return {}, {"companion_skills": f"{path}: companion_skills must be a map of skill name to "
                                        f"{' or '.join(COMPANION_MODES)}"}
    parsed, invalid = {}, {}
    for name, mode in entries.items():
        if mode not in COMPANION_MODES:
            hint = " (use the bare skill name, without a set prefix)" if ":" in mode else ""
            invalid[name] = (f"{path}: companion_skills {name}: {mode!r} is not "
                             f"{' or '.join(COMPANION_MODES)}{hint}")
        elif not SKILL_NAME.match(name):
            invalid[name] = f"{path}: companion_skills: {name!r} is not a bare skill name"
        elif name in OWN_SKILLS:
            invalid[name] = (f"{path}: companion_skills names {name}, a Matomo skill, not a "
                             "companion skill")
        else:
            parsed[name] = mode
    return parsed, invalid


# ---------------------------------------------------------------------------- companion skills

FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)


def skill_frontmatter(path):
    """`name` and `description` of a SKILL.md, read leniently: quoted (also over several lines),
    plain, folded (`>`) and literal (`|`) values; other keys are skipped; a byte that is not UTF-8
    is replaced. A file that cannot be read or has no frontmatter gives {}: a third-party skill
    never fails the resolver."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            match = FRONTMATTER.match(fh.read())
    except OSError:
        return {}
    if not match:
        return {}
    meta, key, open_quote = {}, None, False
    for line in match.group(1).splitlines():
        if key and (open_quote or line[:1] in (" ", "\t") or not line.strip()):
            meta[key] = f"{meta[key]} {line.strip()}".strip()
            open_quote = open_quote and not closes_quote(meta[key])
            continue
        key, open_quote = None, False
        found = re.match(r"^(name|description):[ \t]*(.*)$", line)
        if not found:
            continue
        field, value = found.group(1), found.group(2).strip()
        meta[field] = "" if re.match(r"^[>|][+-]?$", value) else value
        key = field
        open_quote = value[:1] in ("'", '"') and not closes_quote(value)
    return {k: scalar(v) for k, v in meta.items()}


def closes_quote(value):
    """True when the quoted scalar `value` (starting with its quote) ends with its closing quote."""
    body = value[1:]
    if value[0] == '"':
        body = re.sub(r"\\.", "", body)
    else:
        body = body.replace("''", "")
    return body.endswith(value[0])


def scalar(value):
    """A frontmatter value with whitespace runs collapsed and its quotes removed; an unterminated
    quote is dropped rather than kept as text."""
    value = " ".join(value.split())
    if value[:1] == '"':
        try:
            return json.loads(value)
        except ValueError:
            return value.strip('"')
    if value[:1] == "'":
        return value[1:-1].replace("''", "'") if len(value) > 1 and value.endswith("'") \
            else value.strip("'")
    return value


def installed_companions():
    """The companion skills installed next to this skill, sorted by name.

    Listed from the directory this script was invoked through, without resolving symlinks: a skill
    set is a directory of symlinked skill directories, and its other skills are found only there.
    A directory with a SKILL.md is a skill; one named like a skill of this repository
    (`OWN_SKILLS`, by directory or frontmatter name) is not a companion, whether symlinked or copied.
    `name` is the frontmatter name, else the directory name; both are bare names (no `<set>:`
    prefix)."""
    skills_dir = os.path.dirname(SKILL_DIR)
    try:
        entries = sorted(os.listdir(skills_dir))
    except OSError:
        return []
    found = []
    for entry in entries:
        skill_dir = os.path.join(skills_dir, entry)
        skill_file = os.path.join(skill_dir, "SKILL.md")
        if entry in OWN_SKILLS or not os.path.isfile(skill_file):
            continue
        meta = skill_frontmatter(skill_file)
        if meta.get("name") in OWN_SKILLS:
            continue
        found.append({"name": meta.get("name") or entry, "directory": entry,
                      "description": meta.get("description", ""), "skill_file": skill_file})
    return sorted(found, key=lambda s: (s["name"], s["directory"]))


def resolve_companions(layers, installed):
    """Per-component `companion_skills`: the merged `companion_skills` maps of `layers`, each
    (valid entries, invalid entries), the root block's first; a later layer's entry for a skill
    replaces the earlier one, other entries stay. Returns sorted `required` and `excluded` names, the
    `missing` required ones that are not installed, and the `invalid` entry names. A name matches an
    installed skill by frontmatter name or directory name."""
    merged, invalid = {}, set()
    for valid, bad in layers:
        for name, mode in (valid or {}).items():
            merged[name] = mode
            invalid.discard(name)
        for name in bad or {}:
            merged.pop(name, None)
            invalid.add(name)
    names = {s["name"] for s in installed} | {s["directory"] for s in installed}
    required = sorted(s for s, mode in merged.items() if mode == "require")
    return {"required": required,
            "excluded": sorted(s for s, mode in merged.items() if mode == "exclude"),
            "missing": [s for s in required if s not in names], "invalid": sorted(invalid)}


def evidence_dirs(installed, excluded):
    """The absolute directories of the `installed` companion skills that `excluded` does not name
    (by frontmatter name or directory name), sorted: the component's companion evidence."""
    return sorted(os.path.dirname(s["skill_file"]) for s in installed
                  if s["name"] not in excluded and s["directory"] not in excluded)


# ---------------------------------------------------------------------------- risk areas

def area_sections(text):
    """(name, body) per `### <name>` heading; a body ends at the next heading of level 1 to 3."""
    parts = re.split(r"^(#{1,3}) +(.+?)\s*$", text, flags=re.M)
    return [(parts[i + 1], parts[i + 2]) for i in range(1, len(parts), 3) if parts[i] == "###"]


def core_risk_areas():
    """The area names of references/risk.md (`## Areas`)."""
    areas = re.search(r"^## Areas$(.*?)(?=^## |\Z)", read(RISK_FILE), re.M | re.S)
    return [name for name, _ in area_sections(areas.group(1) if areas else "")]


def parse_risk_areas(path):
    """The areas a `risk_areas` file adds: every `### <name>` heading is one, in the area format of
    references/risk.md plus a `Signals:` line of path globs. Other text in the file is ignored."""
    areas = []
    for name, body in area_sections(read(path)):
        signals = re.search(r"^Signals:(.*)$", body, re.M)
        if not signals:
            raise ProfileError(f"{path}: risk area {name!r} needs a Signals line")
        globs = re.findall(r"`([^`]+)`", signals.group(1)) \
            or [g.strip() for g in signals.group(1).split(",") if g.strip()]
        if not globs:
            raise ProfileError(f"{path}: risk area {name!r} has an empty Signals line")
        table = AREA_TABLE.search(body)
        if not table or not AREA_LEVEL.search(body, table.end()):
            raise ProfileError(f"{path}: risk area {name!r} needs a level table")
        areas.append({"area": name, "signals": globs})
    if not areas:
        raise ProfileError(f"{path}: no risk area (`### <name>` heading)")
    return areas


def added_risk_areas(layers, errors):
    """The areas the `risk_areas` files of `layers` add, as [{area, signals, file, base}], and the
    files read.

    `layers` is [(directory of the AGENTS.md naming the files, files)], the Matomo root's first: the
    layers add up. `base` is that directory; the `signals` globs are relative to it. A name that
    equals, ignoring case, a core area or an area added before it is an error and is left out.
    """
    areas, files = [], []
    seen = {name.lower(): RISK_FILE for name in core_risk_areas()}
    for base, rels in layers:
        for rel in rels:
            path = os.path.normpath(os.path.join(base, rel))
            if not os.path.isfile(path):
                errors.append(f"{base}: risk area file not found: {rel}")
                continue
            try:
                found = parse_risk_areas(path)
            except ProfileError as exc:
                errors.append(str(exc))
                continue
            except (OSError, ValueError) as exc:
                errors.append(f"{path}: {exc}")
                continue
            files.append(path)
            for area in found:
                key = area["area"].lower()
                if key in seen:
                    errors.append(f"{path}: risk area {area['area']!r} already defined in "
                                  f"{seen[key]}")
                    continue
                seen[key] = path
                areas.append(dict(area, file=path, base=base))
    return areas, files


# ---------------------------------------------------------------------------- versions

VERSION_TOKEN = re.compile(r"(>=|<=|!=|==|>|<|\^|~|=)?\s*v?(\d+(?:\.\d+)*(?:-[0-9A-Za-z.]+)?)")


def version_key(version):
    main, _, pre = version.partition("-")
    parts = [int(p) for p in main.split(".")] + [0, 0, 0]
    # A pre-release sorts before its release.
    return tuple(parts[:3]) + ((0, pre) if pre else (1, ""))


def lower_bound(constraint):
    """Lowest version a composer-style constraint admits, or None."""
    if not constraint:
        return None
    bounds = [v for op, v in VERSION_TOKEN.findall(constraint)
              if op in ("", ">=", ">", "^", "~", "=", "==")]
    return min(bounds, key=version_key) if bounds else None


def major(version):
    return int(version.split(".")[0]) if version else None


# ---------------------------------------------------------------------------- git / layout

def git(root, *args):
    try:
        out = subprocess.run(["git", "-C", root, *args], check=True, capture_output=True,
                             text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        raise SystemExit(f"error: git {' '.join(args)} failed: {detail.strip()}") from None
    return [l for l in out.stdout.splitlines() if l]


def changed_paths(args):
    """Changed paths relative to --root and limited to it (`--relative`; `ls-files` is already both),
    also when --root is a directory below its repository's top level."""
    if args.paths:
        return [os.path.normpath(p) for p in args.paths]
    if args.worktree:
        return sorted(set(git(args.root, "diff", "--relative", "--name-only", "HEAD")
                          + git(args.root, "ls-files", "--others", "--exclude-standard")))
    if args.base:
        return git(args.root, "diff", "--relative", "--name-only", f"{args.base}...{args.head or 'HEAD'}")
    raise SystemExit("error: pass --base, --worktree, or explicit paths")


def is_core_checkout(path):
    return os.path.isfile(os.path.join(path, "core", "Version.php"))


def is_plugin_root(path):
    return os.path.isfile(os.path.join(path, "plugin.json")) and not is_core_checkout(path)


def git_soft(root, *args):
    """Lines `git -C root <args>` prints, or None when git fails (not a repository, no git)."""
    try:
        out = subprocess.run(["git", "-C", root, *args], check=True, capture_output=True,
                             text=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [l for l in out.stdout.splitlines() if l]


def repo_toplevel(path):
    """Absolute top level of the git repository holding `path`, or None outside one."""
    out = git_soft(path, "rev-parse", "--show-toplevel")
    return os.path.abspath(out[0]) if out else None


def host_core_candidates(root):
    """Immediate subdirectories `<d>` of `root` whose `<d>/core/Version.php` is tracked in the
    repository `root` is the top level of, sorted. Empty when `root` is a Matomo checkout or a
    plugin repository, is not its repository's top level, or vendors no core.

    Tracking is what counts: an untracked checkout, a nested repository or a submodule in `<d>`
    does not make `root` a host repository (CI-tooling repositories that check Matomo out in a
    subdirectory stay out of scope).
    """
    if is_core_checkout(root) or os.path.isfile(os.path.join(root, "plugin.json")):
        return []
    top = repo_toplevel(root)
    if not top or not os.path.samefile(top, root):
        return []
    tracked = git_soft(root, "ls-files", "--", ":(glob)*/core/Version.php") or []
    return sorted(path.split("/")[0] for path in tracked
                  if path.count("/") == 2 and is_core_checkout(os.path.join(root, path.split("/")[0])))


def host_core_dir(root):
    """The core dir of a host repository: the one immediate subdirectory of `root` holding a Matomo
    core tracked in `root`'s own repository (`host_core_candidates`), relative to `root`, such as
    `app` in Matomo for WordPress. None when `root` is not a host repository, including when more
    than one subdirectory qualifies."""
    candidates = host_core_candidates(root)
    return candidates[0] if len(candidates) == 1 else None


def host_root_of(root):
    """The host repository top level when `root` is a directory below a host repository's top level
    (`host_core_dir`) in that repository, holding files it tracks: the core dir, a plugin directory
    (`<core dir>/plugins/<Name>`, `plugins/<Name>`) or any other; else None.

    A directory that is its own repository (a nested clone or a submodule) has its own top level, and
    one the host does not track (an ignored `<core dir>/plugins/<Name>`) holds no tracked files:
    neither resolves from the host.
    """
    top = repo_toplevel(root)
    if not top or os.path.samefile(top, root) or not host_core_dir(top):
        return None
    return top if git_soft(root, "ls-files") else None


def rebase_to_host(sub_root, host_top, paths):
    """`paths` given relative to `sub_root`, a directory of the host repository at `host_top`
    (`host_root_of`), as host-relative paths. Built from the directory's host-relative name, so a
    `sub_root` reached through a symlink still gives `<dir>/<path>`."""
    sub_dir = os.path.relpath(os.path.realpath(sub_root), os.path.realpath(host_top))
    return [os.path.normpath(os.path.join(sub_dir, p)) for p in paths]


def core_envelope(core_root):
    php = matomo = None
    composer = os.path.join(core_root, "composer.json")
    if os.path.isfile(composer):
        php = lower_bound(json.loads(read(composer)).get("require", {}).get("php"))
    version_file = os.path.join(core_root, "core", "Version.php")
    if os.path.isfile(version_file):
        match = re.search(r"VERSION\s*=\s*'([^']+)'", read(version_file))
        matomo = match.group(1) if match else None
    return php, matomo


def plugin_metadata(plugin_root):
    path = os.path.join(plugin_root, "plugin.json")
    if not os.path.isfile(path):
        return None, {}, None
    try:
        data = json.loads(read(path))
    except ValueError as exc:
        raise ProfileError(f"{path}: invalid JSON: {exc}")
    version = str(data.get("version") or "").strip() or None
    return data.get("name"), data.get("require") or {}, version


def core_plugins(core_root):
    """Plugins core ships as its own: `[Plugins]` in `config/global.ini.php` and the plugins bundled
    but disabled by default in `core/Application/Kernel/PluginList.php`."""
    names = set()
    ini = os.path.join(core_root, "config", "global.ini.php")
    if os.path.isfile(ini):
        section = re.search(r"^\[Plugins\]$(.*?)(?=^\[|\Z)", read(ini), re.M | re.S)
        names.update(re.findall(r"^Plugins\[\]\s*=\s*(\w+)", section.group(1) if section else "",
                                re.M))
    plugin_list = os.path.join(core_root, "core", "Application", "Kernel", "PluginList.php")
    if os.path.isfile(plugin_list):
        listed = re.search(r"\$corePluginsDisabledByDefault\s*=\s*(?:array\(|\[)(.*?)[)\]]\s*;",
                           read(plugin_list), re.S)
        names.update(re.findall(r"['\"](\w+)['\"]", listed.group(1) if listed else ""))
    return names


def plugin_versioning(plugin_root, class_name, version, core_root=None):
    """`own` when the plugin carries its own version, `core` when it has none and core lists it as
    its own (TagManager): it is released with core. None when neither can be shown, such as an
    uninitialised submodule, a third-party plugin without a version, or no core checkout.

    The version is `plugin.json` `version`, or the `'version'` key `getInformation()` returns in a
    legacy plugin class.
    """
    if version:
        return "own"
    class_file = os.path.join(plugin_root, f"{class_name}.php")
    if os.path.isfile(class_file):
        body = re.search(r"function\s+getInformation\s*\(.*?(?=\bfunction\s|\Z)", read(class_file),
                         re.S)
        if body and re.search(r"""['"]version['"]\s*=>""", body.group(0)):
            return "own"
    if not os.path.isfile(os.path.join(plugin_root, "plugin.json")):
        return None
    if core_root is None:  # a plugin repository checked out as `<core>/plugins/<Name>`
        core_root = os.path.dirname(os.path.dirname(os.path.abspath(plugin_root)))
    if is_core_checkout(core_root) and class_name in core_plugins(core_root):
        return "core"
    return None


def shipped_with_core(name, core_root):
    """True when core lists the plugin as its own (`core_plugins`), False when it does not, None
    without a core checkout to ask."""
    if core_root is None or not is_core_checkout(core_root):
        return None
    return name in core_plugins(core_root)


def agents_profile(component_root):
    path = os.path.join(component_root, "AGENTS.md")
    if not os.path.isfile(path):
        return None, None
    profile = parse_profile_block(read(path), path)
    return (profile, path) if profile is not None else (None, None)


# ---------------------------------------------------------------------------- resolution

def load_library():
    sets, rules = {}, {}
    for name in sorted(os.listdir(RULES_DIR)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(RULES_DIR, name)
        meta, file_rules = load_rule_file(path)
        sets[meta["set"]] = {"path": path, "applies": meta.get("applies", []),
                             "title": meta.get("title", meta["set"]),
                             "tiers": {r["tier"] for r in file_rules.values()}}
        overlap = set(file_rules) & set(rules)
        if overlap:
            raise ProfileError(f"{path}: rule ids already defined: {', '.join(sorted(overlap))}")
        rules.update(file_rules)
    variants = {}
    if os.path.isdir(VARIANTS_DIR):
        for name in sorted(os.listdir(VARIANTS_DIR)):
            if name.endswith(".md"):
                path = os.path.join(VARIANTS_DIR, name)
                meta, file_rules = load_rule_file(path)
                variants[(meta["set"], meta["variant"])] = {
                    "path": path, "replaces": meta.get("replaces", []), "rules": file_rules}
    return sets, rules, variants


def glob_regex(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def matches(rel_paths, globs):
    regexes = [glob_regex(g) for g in globs]
    return any(r.match(p) for p in rel_paths for r in regexes)


def replace_rules(target, by_path, replaces, rules, disabled, errors):
    for rule_id in replaces:
        rule = rules.get(rule_id)
        if not rule:
            errors.append(f"{by_path}: replaces unknown rule {rule_id}")
        elif rule["locked"]:
            errors.append(f"{by_path}: cannot replace locked rule {rule_id}")
        else:
            disabled[rule_id] = f"replaced by {os.path.relpath(by_path, target)}"


def resolve_component(comp, sets, rules, variants, root_profile, errors, tiers=None, installed=()):
    if comp.get("profile_error"):
        errors.append(comp["profile_error"])
    profile = dict(root_profile[0] or {}) if root_profile else {}
    # Unlike the other keys, `companion_skills` merges per skill name: a component entry for a skill
    # replaces the root's, the root's other entries stay.
    # Invalid root entries are reported once, in main().
    companion_layers = [(profile.pop("companion_skills", None), profile.pop("companion_invalid", None))]
    sources = [root_profile[1]] if root_profile and root_profile[1] else []
    # Unlike the other keys, `risk_areas` adds up: each layer's files, relative to its AGENTS.md.
    risk_layers = [(os.path.dirname(sources[0]), profile.pop("risk_areas", None) or [])] \
        if sources else []
    # `rules` paths are relative to the directory of the AGENTS.md that supplied the key.
    rules_base = os.path.dirname(sources[0]) if sources else comp.get("abs_root") or ""
    # Core and the host repository have no block of their own: the root block is theirs.
    if comp["kind"] not in ("core", "host") and comp.get("abs_root") \
            and os.path.isdir(comp["abs_root"]):
        try:
            own, own_path = agents_profile(comp["abs_root"])
        except ProfileError as exc:
            # a broken plugin profile falls back to core rules for that component only
            errors.append(str(exc))
            own, own_path = None, None
        if own:
            risk_layers.append((comp["abs_root"], own.pop("risk_areas", None) or []))
            own_invalid = own.pop("companion_invalid", None) or {}
            errors.extend(own_invalid.values())
            companion_layers.append((own.pop("companion_skills", None), own_invalid))
            if "rules" in own:
                rules_base = comp["abs_root"]
            profile.update(own)
            sources.append(own_path)

    php = lower_bound(profile.get("php")) or comp.get("php_min")
    matomo = lower_bound(profile.get("matomo")) or comp.get("matomo_min")
    if not php and matomo:
        php = PHP_MIN_BY_MATOMO_MAJOR.get(major(matomo))

    active_sets = [key for key, meta in sets.items() if matches(comp["files"], meta["applies"])
                   and (not tiers or meta["tiers"] & tiers)]
    disabled, variant_files, local_files = {}, [], []

    for set_key, variant in (profile.get("variants") or {}).items():
        found = variants.get((set_key, variant))
        if not found:
            known = sorted(v for s, v in variants if s == set_key)
            errors.append(f"{comp['name']}: unknown variant {set_key}: {variant} "
                          f"(known: {', '.join(known) or 'none'})")
            continue
        if set_key in active_sets:
            variant_files.append(found["path"])
            replace_rules(SKILL_DIR, found["path"], found["replaces"], rules, disabled, errors)

    local_rules = {}
    for rel in profile.get("rules") or []:
        path = os.path.join(rules_base, rel)
        if not os.path.isfile(path):
            errors.append(f"{comp['name']}: local rule file not found: {rel}")
            continue
        try:
            meta, file_rules = load_rule_file(path)
        except ProfileError as exc:
            errors.append(str(exc))
            continue
        clash = set(file_rules) & (set(rules) | set(local_rules))
        if clash:
            errors.append(f"{path}: rule ids already defined: {', '.join(sorted(clash))}")
        local_rules.update(file_rules)
        local_files.append(path)
        replace_rules(rules_base, path, meta.get("replaces", []), rules,
                      disabled, errors)

    for rule_id, reason in (profile.get("exclude") or {}).items():
        rule = rules.get(rule_id) or local_rules.get(rule_id)
        if not rule:
            errors.append(f"{comp['name']}: exclude names unknown rule {rule_id}")
        elif rule["locked"]:
            errors.append(f"{comp['name']}: {rule_id} is locked and cannot be excluded")
        elif not reason:
            errors.append(f"{comp['name']}: exclude {rule_id} needs a reason")
        else:
            disabled[rule_id] = reason

    risk = {}
    if not tiers or "process" in tiers:  # the risk rules are process rules: a release run skips them
        found = []
        _, risk_files = added_risk_areas(risk_layers, found)
        errors.extend(e for e in found if e not in errors)
        risk = {"risk_area_files": risk_files}

    companions = resolve_companions(companion_layers, installed)
    return {
        "name": comp["name"],
        "kind": comp["kind"],
        "versioning": comp.get("versioning"),
        "shipped_with_core": comp.get("shipped_with_core"),
        "root": comp["root"],
        "php_min": php,
        "matomo_min": matomo,
        "profile_sources": sources,
        "files": comp["files"],
        "rule_sets": active_sets,
        "rule_files": [sets[s]["path"] for s in active_sets],
        "variant_files": variant_files,
        "local_rule_files": local_files,
        **risk,
        "disabled": dict(sorted(disabled.items())),
        "companion_skills": companions,
        "companion_evidence_dirs": evidence_dirs(installed, companions["excluded"]),
    }


def core_plugin_component(repo_root, core_dir, name, submodules, core_php, core_matomo):
    """The component of plugin `name` of the Matomo core at `<repo_root>/<core_dir>` (`core_dir` is
    "" when the repository is the Matomo checkout itself).

    `plugin-separate` when the plugin is a submodule or its own repository, `plugin-bundled` when
    the plugin's files are tracked in `repo_root`'s repository, `plugin-deleted` when the directory
    is gone. `submodules` holds the `.gitmodules` paths of `repo_root`, relative to it.
    """
    prefix = f"{core_dir}/" if core_dir else ""
    core_root = os.path.join(repo_root, core_dir) if core_dir else repo_root
    abs_root = os.path.join(core_root, "plugins", name)
    profile_error = None
    try:
        meta_name, require, version = plugin_metadata(abs_root) \
            if os.path.isdir(abs_root) else (None, {}, None)
    except ProfileError as exc:
        meta_name, require, version, profile_error = None, {}, None, str(exc)
    kind = "plugin-deleted"
    if f"{prefix}plugins/{name}" in submodules:
        kind = "plugin-separate"
    elif os.path.isdir(abs_root):
        top = git(abs_root, "rev-parse", "--show-toplevel")[0]
        repo_top = repo_toplevel(repo_root) or repo_root
        kind = "plugin-bundled" if os.path.samefile(top, repo_top) \
            and git(repo_root, "ls-files", "--", f"{prefix}plugins/{name}") else "plugin-separate"
    matomo_min = lower_bound(require.get("matomo"))
    if kind == "plugin-bundled" and not matomo_min:
        matomo_min = core_matomo
    php_min = lower_bound(require.get("php"))
    if not php_min and kind == "plugin-bundled":
        php_min = core_php
    if not php_min and major(matomo_min) == major(core_matomo):
        php_min = core_php
    versioning = shipped = None
    if kind == "plugin-bundled":
        versioning, shipped = "core", True
    elif kind == "plugin-separate":
        versioning = plugin_versioning(abs_root, name, version, core_root)
        shipped = shipped_with_core(name, core_root)
    return dict(name=meta_name or name, kind=kind, root=f"{prefix}plugins/{name}",
                abs_root=abs_root, versioning=versioning, shipped_with_core=shipped,
                php_min=php_min, matomo_min=matomo_min, profile_error=profile_error)


def host_plugin_component(root, name, host_php, core_matomo):
    """The `plugin-host` component of `plugins/<name>` at a host repository's root: a Matomo plugin
    the host ships outside the vendored core. Its envelope is its plugin.json `require`, else the
    host's PHP and the vendored core's version. `versioning` stays None; `shipped_with_core` is True:
    the plugin ships pinned to the vendored core and changes together with it."""
    abs_root = os.path.join(root, "plugins", name)
    profile_error = None
    try:
        meta_name, require, _ = plugin_metadata(abs_root) \
            if os.path.isdir(abs_root) else (None, {}, None)
    except ProfileError as exc:
        meta_name, require, profile_error = None, {}, str(exc)
    return dict(name=meta_name or name, kind="plugin-host", root=f"plugins/{name}",
                abs_root=abs_root, versioning=None, shipped_with_core=True,
                php_min=lower_bound(require.get("php")) or host_php,
                matomo_min=lower_bound(require.get("matomo")) or core_matomo,
                profile_error=profile_error)


def build_components(root, paths, core_dir=None):
    """Group changed paths by owning component. `core_dir` is set when `root` is a host repository
    (`host_core_dir`); `paths` are then relative to the host repository."""
    components = {}  # keyed by component root: names can repeat across core and host plugins

    def component(key, factory):
        if key not in components:
            components[key] = dict(factory(), files=[])
        return components[key]

    if is_plugin_root(root):
        name, require, version = plugin_metadata(root)
        name = name or os.path.basename(os.path.abspath(root))
        comp = component(".", lambda: dict(
            name=name, kind="plugin-repository", root=".", abs_root=root,
            versioning=plugin_versioning(root, name, version),
            shipped_with_core=shipped_with_core(
                name, os.path.dirname(os.path.dirname(os.path.abspath(root)))),
            php_min=lower_bound(require.get("php")),
            matomo_min=lower_bound(require.get("matomo"))))
        comp["files"].extend(paths)
        return list(components.values())

    core_root = os.path.join(root, core_dir) if core_dir else root
    core_php, core_matomo = core_envelope(core_root)
    gitmodules = os.path.join(root, ".gitmodules")
    submodules = set(re.findall(r"^\s*path\s*=\s*(\S+)", read(gitmodules), re.M)) \
        if os.path.isfile(gitmodules) else set()
    host_php = None
    if core_dir:
        composer = os.path.join(root, "composer.json")
        if os.path.isfile(composer):
            host_php = lower_bound(json.loads(read(composer)).get("require", {}).get("php"))
        host_php = host_php or core_php

    def in_plugin(path, parts):
        """`parts` (the path's parts below the repository or core dir) lie in a plugin. A bare
        `plugins/<x>` is one unless it is a regular file: a submodule pointer move, a plugin
        directory, or one that is gone. Files sitting directly in `plugins/` are not plugins."""
        if len(parts) < 2 or parts[0] != "plugins":
            return False
        return len(parts) > 2 or path in submodules \
            or not os.path.isfile(os.path.join(root, path))

    for path in paths:
        parts = path.split("/")
        if core_dir and parts[0] != core_dir:
            if in_plugin(path, parts):
                name = parts[1]
                component(f"plugins/{name}", lambda: host_plugin_component(
                    root, name, host_php, core_matomo))["files"].append("/".join(parts[2:]) or ".")
            else:
                component(".", lambda: dict(
                    name="host", kind="host", root=".", abs_root=root, versioning=None,
                    shipped_with_core=True, php_min=host_php,
                    matomo_min=core_matomo))["files"].append(path)
            continue
        if core_dir:
            parts = parts[1:]
        prefix = f"{core_dir}/" if core_dir else ""
        if in_plugin(path, parts):
            name = parts[1]
            comp = component(f"{prefix}plugins/{name}", lambda: core_plugin_component(
                root, core_dir or "", name, submodules, core_php, core_matomo))
            # A bare `plugins/<Name>` path is a submodule pointer move.
            comp["files"].append("/".join(parts[2:]) or ".")
        else:
            component(core_dir or ".", lambda: dict(
                name="core", kind="core", root=core_dir or ".", abs_root=core_root,
                versioning="core", php_min=core_php,
                matomo_min=core_matomo))["files"].append("/".join(parts) or ".")
    return list(components.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".",
                        help="Matomo checkout, plugin repository or host repository root; a "
                        "directory below a host repository's top level holding files the host "
                        "tracks, such as its core dir, resolves from the host repository")
    parser.add_argument("--base", help="base revision; diffs <base>...<head>")
    parser.add_argument("--head", help="head revision (default HEAD)")
    parser.add_argument("--worktree", action="store_true",
                        help="use uncommitted and untracked changes against HEAD")
    parser.add_argument("--tiers", help="comma-separated tiers (release,quality,process); list only "
                        "rule sets containing rules of these tiers")
    parser.add_argument("paths", nargs="*", help="explicit changed paths, relative to --root "
                        "as given")
    args = parser.parse_args()
    args.root = os.path.abspath(args.root)
    tiers = set(args.tiers.split(",")) if args.tiers else None
    if tiers and not tiers <= TIERS:
        print(f"error: unknown tier(s): {', '.join(sorted(tiers - TIERS))}", file=sys.stderr)
        return 2
    if not os.path.isdir(args.root):
        print(f"error: root not found: {args.root}", file=sys.stderr)
        return 2
    # A directory of a host repository holding files it tracks, such as the core dir, resolves from
    # the host repository. Explicit paths stay relative to --root as given.
    host_top = host_root_of(args.root)
    if host_top:
        args.paths = rebase_to_host(args.root, host_top, args.paths)
        args.root = host_top
    core_dir = None
    if is_core_checkout(args.root):
        layout = "core"
    elif is_plugin_root(args.root):
        layout = "plugin"
    else:
        candidates = host_core_candidates(args.root)
        if len(candidates) == 1:
            layout, core_dir = "host", candidates[0]
        else:
            reason = ("neither a Matomo checkout (core/Version.php), a plugin repository "
                      "(plugin.json) nor a host repository (a Matomo core tracked in one immediate "
                      "subdirectory)")
            if candidates:
                reason = ("a host repository with more than one vendored Matomo core: "
                          + ", ".join(candidates))
            print(json.dumps({"root": args.root, "layout": None, "core_dir": None,
                              "out_of_scope": reason, "components": [], "errors": []}, indent=2))
            print(f"out of scope: {args.root} is {reason}", file=sys.stderr)
            return 3

    errors = []
    try:
        sets, rules, variants = load_library()
    except ProfileError as exc:
        print(f"error: rule library invalid: {exc}", file=sys.stderr)
        return 2

    # The Matomo root AGENTS.md applies to everything in the checkout. From a standalone plugin
    # repository mounted inside a checkout, it is two levels up. In a host repository it is the host
    # root's AGENTS.md: the vendored core's copy is upstream's, replaced on every core update. A
    # plugin repository mounted in the vendored core is not host code and reads no root block.
    matomo_root = args.root if layout == "core" else None
    profile_root = None
    if layout == "host":
        matomo_root, profile_root = os.path.join(args.root, core_dir), args.root
    elif matomo_root is None and is_core_checkout(os.path.join(args.root, "..", "..")):
        matomo_root = os.path.abspath(os.path.join(args.root, "..", ".."))
    if layout != "host" and matomo_root:
        profile_root = None if host_root_of(matomo_root) else matomo_root
    root_profile = None
    if profile_root:
        try:
            root_profile = agents_profile(profile_root)
        except ProfileError as exc:
            errors.append(str(exc))
        if root_profile and root_profile[0]:
            errors.extend((root_profile[0].get("companion_invalid") or {}).values())

    installed = installed_companions()
    try:
        paths = changed_paths(args)
        comps = build_components(args.root, paths, core_dir)
        resolved = [resolve_component(c, sets, rules, variants, root_profile, errors, tiers,
                                      installed)
                    for c in comps]
    except ProfileError as exc:
        errors.append(str(exc))
        resolved = []

    result = {"root": args.root, "matomo_root": matomo_root, "layout": layout,
              "core_dir": core_dir,
              "tiers": sorted(tiers) if tiers else sorted(TIERS),
              "installed_companion_skills": installed, "components": resolved,
              "errors": errors}
    print(json.dumps(result, indent=2))
    for err in errors:
        print(f"profile error: {err}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
