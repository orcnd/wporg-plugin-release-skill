#!/usr/bin/env python3
"""Check a WordPress.org plugin readme.txt against the directory's rules and the main plugin file.

Usage:
  readme_check.py PLUGIN_DIR_OR_README [--plugin-file FILE] [--assets DIR] [--wp-version X.Y] [--online] [--json]

Checks (E = error, blocks submission or release; W = warning, fix unless you have a reason):
  E header line "=== Plugin Name ===" present
  E required fields: Contributors, Tags, Tested up to, Stable tag, License
  E short description present, at most 150 characters, no markup
  E at most 5 tags
  E "Tested up to" numbers only (6.7, not "WP 6.7"); with --wp-version/--online: not above the current release
  E "Stable tag" is a version (not trunk) and equals the main plugin file's Version header
  E readme License present and matches the plugin header License (both GPL compatible)
  E a "== Description ==" section exists
  W version constant (define ... VERSION) differs from the header Version
  W no changelog entry for the stable version
  W upgrade notice longer than 300 characters
  W readme larger than 10 KB
  W "Requires at least" / "Requires PHP" in readme differ from the plugin header
  W main plugin file name differs from the folder (slug) name; Text Domain differs from the slug
  W screenshot captions and screenshot-N files in --assets do not match
Exit code: 0 when there is no error, 1 otherwise, 2 on bad usage. Standard library only.
"""
import argparse
import json
import os
import re
import sys

REQUIRED = ["Contributors", "Tags", "Tested up to", "Stable tag", "License"]
GPL_OK = re.compile(r"gpl|gnu general public|mit|bsd|apache[- ]?2|mpl|lgpl|public domain|cc0|isc|artistic", re.I)
VERSION_RE = re.compile(r"^\d+(\.\d+)*$")


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def plugin_headers(text):
    """Parse the WordPress plugin header comment (first 8 KB, like get_file_data)."""
    head = text[:8192]
    out = {}
    for key in ["Plugin Name", "Version", "Requires at least", "Requires PHP", "License", "Text Domain",
                "Author", "Tested up to"]:
        m = re.search(r"^[ \t/*#@]*" + re.escape(key) + r":(.*)$", head, re.M | re.I)
        if m:
            out[key] = re.sub(r"\s*(?:\*/|\?>).*$", "", m.group(1)).strip()
    return out


def find_main_file(plugin_dir):
    hits = []
    for name in sorted(os.listdir(plugin_dir)):
        p = os.path.join(plugin_dir, name)
        if name.endswith(".php") and os.path.isfile(p):
            if "Plugin Name" in plugin_headers(read(p)):
                hits.append(p)
    if not hits:
        return None
    slug = os.path.basename(os.path.abspath(plugin_dir))
    for h in hits:
        if os.path.basename(h) == slug + ".php":
            return h
    return hits[0]


def parse_readme(text):
    lines = text.replace("\r\n", "\n").split("\n")
    r = {"name": None, "fields": {}, "short": None, "sections": {}, "order": []}
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    m = re.match(r"^===\s*(.+?)\s*===\s*$", lines[i]) if i < len(lines) else None
    if m:
        r["name"] = m.group(1)
        i += 1
    # header fields until the first blank line (after at least one field)
    while i < len(lines):
        line = lines[i]
        fm = re.match(r"^([A-Za-z][A-Za-z ]+?):\s*(.*)$", line)
        if fm and not line.startswith("=="):
            r["fields"][fm.group(1).strip().lower()] = fm.group(2).strip()
            i += 1
            continue
        if not line.strip() and r["fields"]:
            break
        if not line.strip():
            i += 1
            continue
        break
    # short description: first non-empty paragraph before the first section
    while i < len(lines) and not lines[i].strip():
        i += 1
    para = []
    while i < len(lines) and lines[i].strip() and not lines[i].startswith("=="):
        para.append(lines[i].strip())
        i += 1
    r["short"] = " ".join(para) if para else None
    current = None
    for line in lines[i:]:
        sm = re.match(r"^==\s*(.+?)\s*==\s*$", line)
        if sm:
            current = sm.group(1).strip().lower()
            r["sections"][current] = []
            r["order"].append(current)
        elif current is not None:
            r["sections"][current].append(line)
    return r


def subsections(lines):
    """Split '= 1.2.0 =' blocks inside a section."""
    out, cur = [], None
    for line in lines:
        m = re.match(r"^=\s*(.+?)\s*=\s*$", line)
        if m:
            cur = [m.group(1), []]
            out.append(cur)
        elif cur is not None:
            cur[1].append(line)
    return [(k, "\n".join(v).strip()) for k, v in out]


def license_key(text):
    """'GPLv2 or later' and 'GPL-2.0-or-later' are the same licence; compare family, major version, or-later."""
    t = text.lower()
    fam = next((x for x in ("agpl", "lgpl", "gpl", "mit", "bsd", "apache", "mpl") if x in t), t.strip())
    major = re.search(r"(\d)", t)
    later = "later" in t or "+" in t
    return fam, major.group(1) if major else "", later


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:2]) or (0,)


def current_wp_version():
    import urllib.request
    url = "https://api.wordpress.org/core/version-check/1.7/"
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read().decode())
    return data["offers"][0]["current"]


def check(target, plugin_file=None, assets=None, wp_version=None, online=False):
    issues = []

    def add(level, code, msg):
        issues.append({"level": level, "code": code, "message": msg})

    if os.path.isdir(target):
        plugin_dir = target
        readme = os.path.join(target, "readme.txt")
    else:
        readme = target
        plugin_dir = os.path.dirname(os.path.abspath(target))
    if not os.path.isfile(readme):
        add("E", "no-readme", f"{readme} not found (readme.md is not read by WordPress.org; it needs readme.txt)")
        return issues, {}
    text = read(readme)
    r = parse_readme(text)
    f = r["fields"]
    info = {"readme": readme, "name": r["name"], "fields": f, "short_description": r["short"]}

    if not r["name"]:
        add("E", "header", 'first line must be "=== Plugin Name ==="')
    for key in REQUIRED:
        if not f.get(key.lower()):
            add("E", "field-missing", f'header field "{key}:" missing or empty')

    short = r["short"]
    if not short:
        add("E", "short-desc", "short description (one paragraph right after the header fields) is missing")
    else:
        info["short_description_length"] = len(short)
        if len(short) > 150:
            add("E", "short-desc", f"short description is {len(short)} characters; the limit is 150 and the rest is cut off")
        if re.search(r"<[a-z/]|\*\*|\[[^\]]+\]\(|`", short, re.I):
            add("E", "short-desc", "short description must be plain text (no HTML or markdown)")

    tags = [t.strip() for t in f.get("tags", "").split(",") if t.strip()]
    if len(tags) > 5:
        add("E", "tags", f"{len(tags)} tags; at most 5 are allowed (guideline 12)")

    tested = f.get("tested up to", "")
    if tested:
        if not VERSION_RE.match(tested):
            add("E", "tested-up-to", f'"Tested up to: {tested}" must be numbers only, e.g. 6.7')
        else:
            if online and not wp_version:
                try:
                    wp_version = current_wp_version()
                except Exception as exc:  # network is optional
                    add("W", "tested-up-to", f"could not fetch the current WordPress version: {exc}")
            if wp_version:
                info["current_wp_version"] = wp_version
                if vtuple(tested) > vtuple(wp_version):
                    add("E", "tested-up-to", f"Tested up to {tested} is above the current release {wp_version}")
                elif vtuple(tested) < vtuple(wp_version):
                    add("W", "tested-up-to", f"Tested up to {tested} is older than the current release {wp_version}; "
                        "test on it and raise the value (reviewers ask for the current version)")

    stable = f.get("stable tag", "")
    if stable:
        if stable.lower() == "trunk":
            add("E", "stable-tag", "Stable tag: trunk is not allowed for new plugins; use a version and tags/<version>")
        elif not VERSION_RE.match(stable):
            add("E", "stable-tag", f'Stable tag "{stable}" must be numbers and periods, e.g. 1.2.0')

    lic = f.get("license", "")
    if lic and not GPL_OK.search(lic):
        add("E", "license", f'License "{lic}" does not look GPL compatible')

    if "description" not in r["sections"]:
        add("E", "section", 'missing "== Description ==" section')
    for want in ("installation", "changelog"):
        if want not in r["sections"]:
            add("W", "section", f'no "== {want.title()} ==" section')

    if stable and "changelog" in r["sections"]:
        keys = [k for k, _ in subsections(r["sections"]["changelog"])]
        if not any(re.match(r"^v?" + re.escape(stable) + r"\b", k) for k in keys):
            add("W", "changelog", f"no changelog entry for {stable}")

    if "upgrade notice" in r["sections"]:
        for k, body in subsections(r["sections"]["upgrade notice"]):
            if len(body) > 300:
                add("W", "upgrade-notice", f"upgrade notice for {k} is {len(body)} characters; keep it under 300")

    size = len(text.encode("utf-8"))
    if size > 10 * 1024:
        add("W", "size", f"readme.txt is {size} bytes; over 10 KB may cause errors, move old changelog to changelog.txt")

    # main plugin file
    main = plugin_file or find_main_file(plugin_dir)
    if not main or not os.path.isfile(main):
        add("E", "main-file", f"no PHP file with a 'Plugin Name:' header found in {plugin_dir} (use --plugin-file)")
    else:
        src = read(main)
        h = plugin_headers(src)
        info["main_file"] = main
        info["plugin_headers"] = h
        version = h.get("Version")
        if not version:
            add("E", "version", f"{os.path.basename(main)} has no 'Version:' header")
        elif stable and stable != version:
            add("E", "stable-tag", f"Stable tag {stable} differs from Version {version} in {os.path.basename(main)}; "
                "bump them together")
        if version:
            for cm in re.finditer(r"define\(\s*['\"]([A-Z0-9_]*VERSION)['\"]\s*,\s*['\"]([^'\"]+)['\"]", src):
                if cm.group(2) != version:
                    add("W", "version-constant", f"{cm.group(1)} is {cm.group(2)} but the header Version is {version}")
        hl = h.get("License", "")
        if lic and hl and license_key(lic) != license_key(hl):
            add("E", "license", f'readme License "{lic}" differs from the plugin header License "{hl}"')
        if not hl:
            add("W", "license", "plugin header has no License: line")
        for key in ("Requires at least", "Requires PHP"):
            rv, pv = f.get(key.lower()), h.get(key)
            if rv and pv and rv != pv:
                add("W", "requires", f'readme "{key}: {rv}" differs from plugin header "{pv}" (the header wins)')
        slug = os.path.basename(os.path.abspath(plugin_dir))
        if os.path.basename(main) != slug + ".php":
            add("W", "slug", f"main file is {os.path.basename(main)}; reviewers expect {slug}.php for slug {slug}")
        td = h.get("Text Domain")
        if td and td != slug:
            add("W", "text-domain", f"Text Domain {td} differs from the slug {slug}")

    if assets and os.path.isdir(assets):
        captions = []
        if "screenshots" in r["sections"]:
            captions = [l for l in r["sections"]["screenshots"] if re.match(r"^\s*\d+\.\s", l)]
        shots = sorted(n for n in os.listdir(assets) if re.match(r"^screenshot-\d+\.(png|jpe?g|gif|webp)$", n))
        bad = [n for n in os.listdir(assets) if re.match(r"(?i)^screenshot", n) and n not in shots
               and not re.match(r"^screenshot-\d+-[a-z_]+\.", n)]
        for n in bad:
            add("W", "screenshots", f"{n}: screenshot files must be lowercase screenshot-N.png/jpg")
        if len(captions) != len(shots):
            add("W", "screenshots", f"{len(captions)} captions under == Screenshots == but {len(shots)} screenshot files")

    return issues, info


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target", help="plugin folder or path to readme.txt")
    ap.add_argument("--plugin-file")
    ap.add_argument("--assets", help="folder with banner/icon/screenshot files (e.g. .wordpress-org)")
    ap.add_argument("--wp-version", help="current WordPress release, e.g. 6.9")
    ap.add_argument("--online", action="store_true", help="fetch the current WordPress release from api.wordpress.org")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.target):
        print(f"not found: {a.target}", file=sys.stderr)
        sys.exit(2)
    issues, info = check(a.target, a.plugin_file, a.assets, a.wp_version, a.online)
    errors = [i for i in issues if i["level"] == "E"]
    if a.json:
        print(json.dumps({"ok": not errors, "issues": issues, "info": info}, indent=2))
    else:
        for i in issues:
            print(f"{i['level']} [{i['code']}] {i['message']}")
        n_w = len(issues) - len(errors)
        print(f"readme_check: {len(errors)} error(s), {n_w} warning(s) -> {'PASS' if not errors else 'FAIL'}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
