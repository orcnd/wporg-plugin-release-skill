#!/usr/bin/env python3
"""Grep a WordPress plugin for the issues the WordPress.org plugin review team rejects most often.

Usage:
  static_audit.py PLUGIN_DIR [--prefix my_plugin[,MyPlugin]] [--json] [--include-vendor]

It is a heuristic scanner (no PHP parser): it masks comments, strings and inline HTML, then looks at each
function, echo statement and global name. Expect a few false positives; never ignore an E without reading the line.

Rules (E = reviewers reject this, W = look at it, fix or be ready to explain):
  abspath          E  PHP file that runs code without `defined( 'ABSPATH' ) || exit;`
  uninstall-guard  E  uninstall.php without a WP_UNINSTALL_PLUGIN check
  nonce            E  function (or file) reading $_POST/$_REQUEST/$_FILES with no nonce check
  form-nonce       E  <form method="post"> in a file with no wp_nonce_field()/settings_fields()
  capability       W  handler that saves data with no current_user_can()
  sanitize         W  superglobal value used without a sanitize_*/absint/wp_unslash wrapper
  whole-input      W  the whole $_POST/$_GET/$_REQUEST array is processed
  escape           E  echo/print/printf of a variable or call that is not wrapped in esc_*/wp_kses*
  gettext-echo     E  _e()/_ex()/echo __() (use esc_html_e / esc_html__)
  json-echo        E  echo json_encode() (use wp_json_encode / wp_send_json)
  prefix           E  global function/class/constant/option name without the plugin prefix
  reserved-prefix  E  own name starting with wp_, __ or _
  curl             E  curl_* instead of the HTTP API (wp_remote_*)
  remote-asset     E  script/style/iframe loaded from another host (bundle it)
  remote-call      W  wp_remote_*/download_url/file_get_contents(URL): needs consent + readme disclosure
  eval             E  eval / create_function / preg_replace /e
  obfuscation      W  base64_decode / gzinflate / str_rot13
  wp-load          E  require of wp-load.php / wp-config.php
  short-tag        E  "<?" short open tag
  global-settings  W/E error_reporting, ini_set, set_time_limit (W); date_default_timezone_set,
                      ALLOW_UNFILTERED_UPLOADS (E)
  upload           W  move_uploaded_file (use wp_handle_upload)
  sql              W  $wpdb query built from variables without $wpdb->prepare
  plugin-dir-write W  file written inside the plugin folder (deleted on update; use uploads)
  heredoc          W  heredoc/nowdoc output (sniffers cannot check escaping in it)
  textdomain       W  load_plugin_textdomain() (not needed on WordPress.org since 4.6)
  debug            W  var_dump / print_r / error_log left in code
  uninstall        W  options/tables/cron stored but no uninstall.php or register_uninstall_hook,
                      or uninstall.php does not delete a stored option / clear a cron hook
  bundled-lib      W  copy of a library WordPress ships (jQuery, PHPMailer, SimplePie...)
  dev-files        W  files that do not belong in the zip (.git, node_modules, tests, .DS_Store ...)
  minified         W  .min.js/.min.css without the source next to it
Exit code: 1 when there is at least one E, else 0. Standard library only.
"""
import argparse
import json
import os
import re
import sys
from collections import Counter

SKIP_DIRS = {".git", "node_modules", ".svn", ".github", ".wordpress-org"}
NONCE_FUNCS = r"\b(wp_verify_nonce|check_admin_referer|check_ajax_referer)\s*\("
SAFE_CALLS = {
    "esc_html", "esc_attr", "esc_url", "esc_js", "esc_textarea", "esc_xml", "esc_html__", "esc_attr__",
    "esc_html_x", "esc_attr_x", "wp_kses", "wp_kses_post", "wp_kses_data", "absint", "intval", "floatval",
    "boolval", "count", "number_format_i18n", "number_format", "wp_json_encode", "tag_escape",
    "sanitize_html_class", "wp_nonce_field", "selected", "checked", "disabled", "wp_readonly", "submit_button",
    "get_submit_button", "settings_fields", "do_settings_sections", "wp_create_nonce", "esc_url_raw_never",
    "round", "floor", "ceil", "time", "get_the_ID", "wp_kses_allowed_html", "esc_sql_never", "wp_nonce_url",
    "the_title", "the_content", "the_permalink", "the_ID", "body_class", "post_class", "language_attributes",
    "bloginfo", "wp_head", "wp_footer", "get_avatar", "paginate_links", "wp_editor", "selected",
}
TRANSPARENT = {"sprintf", "implode", "join", "trim", "strtoupper", "strtolower", "ucfirst", "ucwords",
               "array", "isset", "empty", "max", "min", "printf", "vsprintf", "nl2br_never"}
ESCAPE_HINT = "escape late: esc_html()/esc_attr()/esc_url() or wp_kses_post() for HTML"
SANITIZERS = re.compile(r"\b(sanitize_\w+|absint|intval|floatval|boolval|wp_unslash|esc_\w+|wp_kses\w*|"
                        r"wp_verify_nonce|check_admin_referer|isset|empty|array_key_exists|in_array|is_numeric|"
                        r"rest_sanitize_\w+|filter_input|filter_var|is_email|wp_validate_\w+|ctype_\w+|"
                        r"wp_parse_id_list|array_map|map_deep|wp_handle_upload|is_array)\b|\((int|bool|float)\)")
STORE_FUNCS = r"\b(update_option|add_option|delete_option|wp_insert_post|wp_update_post|wp_delete_post|" \
              r"update_post_meta|update_user_meta|set_transient|\$wpdb->(insert|update|delete|query)|wp_mail)\b"


# ---------------------------------------------------------------- masking

def mask_php(src):
    """Return (masked, nocomment). masked: comments->spaces, inline HTML->spaces, string contents->'_'
    (interpolated $vars in double quotes kept). nocomment: only comments removed. Both keep offsets."""
    n = len(src)
    masked, nocom = list(src), list(src)
    heredocs = []
    i, state = 0, "html"

    def blank(arr, a, b, ch=" "):
        for k in range(a, b):
            if arr[k] != "\n":
                arr[k] = ch

    while i < n:
        if state == "html":
            j = src.find("<?", i)
            if j < 0:
                blank(masked, i, n)
                break
            blank(masked, i, j)
            if src.startswith("<?php", j):
                i = j + 5
            elif src.startswith("<?=", j):
                i = j + 3
            else:
                i = j + 2
            state = "php"
            continue
        c = src[i]
        if src.startswith("?>", i):
            i += 2
            state = "html"
            continue
        if c == "#" and not src.startswith("#[", i) or src.startswith("//", i):
            j = i
            while j < n and src[j] != "\n" and not src.startswith("?>", j):
                j += 1
            blank(masked, i, j)
            blank(nocom, i, j)
            i = j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(masked, i, j)
            blank(nocom, i, j)
            i = j
            continue
        if c == "'":
            j = i + 1
            while j < n and src[j] != "'":
                j += 2 if src[j] == "\\" else 1
            blank(masked, i + 1, min(j, n), "_")
            i = j + 1
            continue
        if c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                if src[j] == "\\":
                    masked[j] = "_"
                    if j + 1 < n and src[j + 1] != "\n":
                        masked[j + 1] = "_"
                    j += 2
                    continue
                if src[j] == "$" and j + 1 < n and re.match(r"[A-Za-z_{]", src[j + 1]):
                    m = re.match(r"\$\{?[A-Za-z_]\w*(\[[^\]\"]*\]|->\w+)*\}?", src[j:])
                    j += m.end() if m else 1
                    continue
                if src[j] == "{" and j + 1 < n and src[j + 1] == "$":
                    k = src.find("}", j)
                    k = n if k < 0 else k
                    masked[j] = " "
                    if k < n:
                        masked[k] = " "
                    j += 1
                    continue
                if src[j] != "\n":
                    masked[j] = "_"
                j += 1
            i = j + 1
            continue
        if src.startswith("<<<", i):
            m = re.match(r"<<<[ \t]*(['\"]?)([A-Za-z_]\w*)\1\r?\n", src[i:])
            if m:
                ident = m.group(2)
                end = re.compile(r"^[ \t]*" + re.escape(ident) + r"\b", re.M)
                em = end.search(src, i + m.end())
                j = em.end() if em else n
                blank(masked, i + 3, j, "_")
                masked[i + 3] = "'"
                masked[j - 1] = "'"
                heredocs.append(i)
                i = j
                continue
        i += 1
    return "".join(masked), "".join(nocom), heredocs


def match_brace(text, open_pos, op="{", cl="}"):
    depth = 0
    for k in range(open_pos, len(text)):
        if text[k] == op:
            depth += 1
        elif text[k] == cl:
            depth -= 1
            if depth == 0:
                return k
    return len(text) - 1


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


# ---------------------------------------------------------------- scanning

class Audit:
    def __init__(self, root, prefixes, include_vendor=False):
        self.root = os.path.abspath(root)
        self.slug = os.path.basename(self.root)
        self.prefixes_given = prefixes
        self.include_vendor = include_vendor
        self.issues = []
        self.files = {}

    def add(self, level, rule, path, line, msg, code=""):
        rel = os.path.relpath(path, self.root) if path else "."
        self.issues.append({"level": level, "rule": rule, "file": rel, "line": line, "message": msg,
                            "code": code.strip().split("\n")[0][:160]})

    def walk(self):
        for dp, dns, fns in os.walk(self.root):
            rel = os.path.relpath(dp, self.root)
            for d in list(dns):
                low = d.lower()
                if d in SKIP_DIRS or (low in ("vendor", "lib", "libraries") and not self.include_vendor):
                    if d in (".git", "node_modules", ".github") or low in ("tests", "test"):
                        self.add("W", "dev-files", os.path.join(dp, d), 0,
                                 f"{os.path.join(rel, d)} must not go into the zip/SVN trunk")
                    dns.remove(d)
                elif low in ("tests", "test", "bin", "docs", "scratch", "verify"):
                    self.add("W", "dev-files", os.path.join(dp, d), 0,
                             f"{os.path.join(rel, d)}/ looks like a development folder; keep it out of the zip")
                    dns.remove(d)
            for f in fns:
                p = os.path.join(dp, f)
                low = f.lower()
                if f in (".DS_Store", "Thumbs.db") or low in ("phpunit.xml", "phpunit.xml.dist", ".gitignore",
                                                             ".editorconfig", "package-lock.json", "claude.md",
                                                             "agents.md"):
                    self.add("W", "dev-files", p, 0, f"{os.path.join(rel, f)} does not belong in the zip")
                if re.match(r"jquery([.-][\d.]+)?(\.min)?\.js$|phpmailer|class-phpmailer|simplepie", low):
                    self.add("W", "bundled-lib", p, 0, f"{f}: WordPress ships this library; enqueue the core copy")
                if re.search(r"\.min\.(js|css)$", low):
                    src = re.sub(r"\.min\.", ".", f)
                    if not os.path.exists(os.path.join(dp, src)) and not os.path.isdir(os.path.join(self.root, "src")):
                        self.add("W", "minified", p, 0, f"{f} has no readable source next to it; ship the source "
                                 "or link it in readme.txt")
                if low.endswith(".php"):
                    self.files[p] = open(p, encoding="utf-8", errors="replace").read()

    # ------------------------------------------------------------ per file

    def scan_file(self, path, src):
        masked, nocom, heredocs = mask_php(src)
        base = os.path.basename(path)
        code_only = re.sub(r"<\?php|<\?=|\?>|\s", "", masked)

        # ABSPATH guard
        head = nocom[:4000]
        if base == "uninstall.php":
            if "WP_UNINSTALL_PLUGIN" not in head:
                self.add("E", "uninstall-guard", path, 1, "uninstall.php must start with "
                         "`if ( ! defined( 'WP_UNINSTALL_PLUGIN' ) ) { exit; }`")
        elif code_only and not re.match(r"^return(array\(|\[)", code_only):
            if not re.search(r"defined\s*\(\s*['\"](ABSPATH|WPINC|WP_UNINSTALL_PLUGIN)['\"]", head):
                self.add("E", "abspath", path, 1, "no direct-access guard; add `if ( ! defined( 'ABSPATH' ) ) "
                         "{ exit; }` after the opening comment")

        if re.search(r"<\?(?!php|=|xml)", src):
            m = re.search(r"<\?(?!php|=|xml)", src)
            self.add("E", "short-tag", path, line_of(src, m.start()), "short open tag; use <?php")

        for pos in heredocs:
            self.add("W", "heredoc", path, line_of(src, pos), "heredoc/nowdoc: escaping inside it cannot be "
                     "checked; build the string normally and escape it")

        self.scan_functions(path, src, masked, nocom)
        self.scan_echo(path, src, masked)
        self.scan_patterns(path, src, masked, nocom)
        self.scan_forms(path, src, nocom)
        return masked, nocom

    def function_spans(self, masked):
        spans = []
        for m in re.finditer(r"\bfunction\b\s*&?\s*(\w*)\s*\(", masked):
            close = match_brace(masked, m.end() - 1, "(", ")")
            k = close + 1
            while k < len(masked) and masked[k] not in "{;":
                k += 1
            if k >= len(masked) or masked[k] == ";":
                continue
            spans.append((m.start(), match_brace(masked, k), m.group(1)))
        outer = [s for s in spans if not any(o[0] < s[0] and s[1] <= o[1] for o in spans)]
        return outer

    def scan_functions(self, path, src, masked, nocom):
        spans = self.function_spans(masked)
        covered = []
        for a, b, name in spans:
            body = masked[a:b + 1]
            covered.append((a, b))
            self.check_handler(path, src, body, a, name or "closure")
        # code outside any function (top-level handlers in included files)
        rest = list(masked)
        for a, b in covered:
            for k in range(a, b + 1):
                if rest[k] != "\n":
                    rest[k] = " "
        self.check_handler(path, src, "".join(rest), 0, "file scope")

    def check_handler(self, path, src, body, offset, name):
        reads = re.search(r"\$_(POST|REQUEST|FILES)\b", body)
        # $_GET only matters when its value is used (not just isset()/empty()) and the function changes data
        get_use = [g for g in re.finditer(r"\$_GET\b", body)
                   if not re.search(r"\b(isset|empty)\s*\(\s*$", body[max(0, g.start() - 12):g.start()])]
        get_write = get_use and re.search(STORE_FUNCS, body)
        if not (reads or get_write):
            return
        pos = offset + (reads.start() if reads else get_use[0].start())
        ln = line_of(src, pos)
        near = "\n".join(src.split("\n")[max(0, ln - 3):ln])
        if "NonceVerification" in near:
            return  # the author documented why no nonce is needed here; a reviewer reads that comment
        if not re.search(NONCE_FUNCS, body):
            self.add("E", "nonce", path, line_of(src, pos), f"{name} reads request data with no nonce check; "
                     "add wp_nonce_field() to the form and check_admin_referer()/wp_verify_nonce() here")
        if re.search(STORE_FUNCS, body) and not re.search(r"\bcurrent_user_can\s*\(", body):
            self.add("W", "capability", path, line_of(src, pos), f"{name} changes data with no "
                     "current_user_can() check")

    def scan_forms(self, path, src, nocom):
        for m in re.finditer(r"<form\b[^>]*>", src, re.I):
            tag = m.group(0)
            if not re.search(r"method\s*=\s*['\"]?post", tag, re.I):
                continue
            if re.search(r"action\s*=\s*['\"][^'\"]*options\.php", tag) or "settings_fields" in nocom:
                continue
            if "wp_nonce_field" not in nocom:
                self.add("E", "form-nonce", path, line_of(src, m.start()), "POST form without wp_nonce_field()")

    def scan_echo(self, path, src, masked):
        for m in re.finditer(r"(?<![\w$>])(echo|print|printf|vprintf|_e|_ex)\b\s*\(?|<\?=", masked):
            kw = m.group(1) or "<?="
            if kw in ("_e", "_ex"):
                if not re.match(r"\s*\(", masked[m.end(1):]):
                    continue
                self.add("E", "gettext-echo", path, line_of(src, m.start()), f"{kw}() prints untranslated "
                         "strings unescaped; use esc_html_e() / esc_attr_e()", src[m.start():m.start() + 80])
                continue
            start = m.end(1) if m.group(1) else m.end()
            end = start
            depth = 0
            while end < len(masked):
                ch = masked[end]
                if ch in "([":
                    depth += 1
                elif ch in ")]":
                    depth -= 1
                    if depth < 0:
                        break
                elif (ch == ";" and depth <= 0) or masked.startswith("?>", end):
                    break
                end += 1
            expr = masked[start:end]
            if kw in ("printf", "vprintf"):
                expr = expr.strip()
            if re.search(r"\bjson_encode\s*\(", expr):
                self.add("E", "json-echo", path, line_of(src, m.start()), "echo json_encode(); use "
                         "wp_json_encode() or wp_send_json()", src[m.start():end])
                continue
            bad = None
            orig = src[start:end]
            for mm in re.finditer(r"\barray_map\s*\(\s*['\"](esc_\w+|absint|intval|wp_kses_post|sanitize_\w+)['\"]", orig):
                close = match_brace(expr, mm.end() - len(mm.group(0)) + mm.group(0).index("("), "(", ")")
                expr = expr[:mm.start()] + " " * (close + 1 - mm.start()) + expr[close + 1:]
            for part in output_branches(expr):
                bad = unsafe_parts(part)
                if bad:
                    break
            if bad:
                self.add("E", "escape", path, line_of(src, m.start()), f"unescaped output ({bad}); {ESCAPE_HINT}",
                         src[m.start():end])

    def scan_patterns(self, path, src, masked, nocom):
        def each(pattern, text=masked, flags=0):
            for mm in re.finditer(pattern, text, flags):
                yield mm, line_of(src, mm.start()), src[mm.start():src.find("\n", mm.start())]

        for mm, ln, code in each(r"\bcurl_(init|exec|setopt|multi_\w+)\s*\("):
            self.add("E", "curl", path, ln, "use the HTTP API (wp_remote_get/wp_remote_post) instead of cURL", code)
        for mm, ln, code in each(r"\b(wp_remote_(get|post|request|head)|wp_safe_remote_\w+|download_url|"
                                 r"fsockopen)\s*\("):
            self.add("W", "remote-call", path, ln, "external request: needs explicit opt-in unless it is the "
                     "plugin's core feature, and an 'External services' section in readme.txt (what is sent, when, "
                     "terms and privacy links)", code)
        for mm, ln, code in each(r"\b(file_get_contents|fopen|readfile|file|simplexml_load_file|getimagesize)\s*\("
                                 r"\s*(['\"]https?:|\$\w*(url|uri|link|endpoint|api)\w*)", nocom, re.I):
            self.add("E", "remote-call", path, ln, f"{mm.group(1)}() on a URL; use wp_remote_get() and document "
                     "the service in readme.txt", code)
        for mm, ln, code in each(r"\bwp_(enqueue|register)_(script|style)\s*\([^;]*?['\"](https?:)?//([^/'\"]+)",
                                 nocom, re.S):
            host = mm.group(4)
            lvl = "W" if "fonts.googleapis" in host or "fonts.gstatic" in host else "E"
            self.add(lvl, "remote-asset", path, ln, f"loads a file from {host}; bundle it in the plugin and "
                     "enqueue it with plugins_url()/plugin_dir_url()", code)
        for mm, ln, code in each(r"<(script|iframe|img)\b[^>]*\bsrc\s*=\s*['\"](https?:)?//([^/'\"]+)|"
                                 r"<link\b[^>]*\bhref\s*=\s*['\"](https?:)?//([^/'\"]+)[^>]*stylesheet",
                                 nocom, re.I):
            host = mm.group(3) or mm.group(5)
            self.add("E", "remote-asset", path, ln, f"remote file from {host} in markup; bundle and enqueue it", code)
        for mm, ln, code in each(r"\beval\s*\(|\bcreate_function\s*\(|preg_replace\s*\(\s*['\"](.).*\1[a-z]*e[a-z]*['\"]"):
            self.add("E", "eval", path, ln, "eval/create_function is not allowed", code)
        for mm, ln, code in each(r"\b(base64_decode|gzinflate|gzuncompress|str_rot13)\s*\("):
            self.add("W", "obfuscation", path, ln, f"{mm.group(1)}(): reviewers look for obfuscated code; "
                     "make sure the reason is obvious", code)
        for mm, ln, code in each(r"\b(require|include)(_once)?\b[^;]*wp-(load|config|blog-header)\.php", nocom):
            self.add("E", "wp-load", path, ln, "do not load wp-load.php/wp-config.php; use admin-post.php, "
                     "admin-ajax.php or the REST API", code)
        for mm, ln, code in each(r"\b(error_reporting|ini_set|set_time_limit)\s*\("):
            self.add("W", "global-settings", path, ln, f"{mm.group(1)}() changes PHP settings for the whole site", code)
        for mm, ln, code in each(r"\bdate_default_timezone_set\s*\(|\bALLOW_UNFILTERED_UPLOADS\b"):
            self.add("E", "global-settings", path, ln, "do not change the timezone or allow unfiltered uploads", code)
        for mm, ln, code in each(r"\bload_plugin_textdomain\s*\("):
            self.add("W", "textdomain", path, ln, "load_plugin_textdomain() is not needed for plugins hosted on "
                     "WordPress.org (translations load automatically since 4.6); Plugin Check flags it", code)
        for mm, ln, code in each(r"\bmove_uploaded_file\s*\("):
            self.add("W", "upload", path, ln, "use wp_handle_upload()", code)
        for mm, ln, code in each(r"\b(var_dump|print_r|error_log|debug_print_backtrace)\s*\("):
            if mm.group(1) == "print_r" and re.search(r"print_r\s*\([^;]*,\s*true\s*\)", code):
                continue
            self.add("W", "debug", path, ln, f"{mm.group(1)}() left in code", code)
        for mm, ln, code in each(r"\$wpdb\s*->\s*(query|get_results|get_var|get_row|get_col)\s*\(([^;]*)"):
            args = mm.group(2)
            if "prepare" not in args and re.search(r"\$(?!wpdb)\w+|\.\s*\$", args):
                self.add("W", "sql", path, ln, "SQL with variables must go through $wpdb->prepare()", code)
        for mm, ln, code in each(r"\b(file_put_contents|fwrite|fopen|mkdir|copy|move_uploaded_file)\s*\([^;]*"
                                 r"(plugin_dir_path|__DIR__|dirname\s*\(\s*__FILE__|WP_PLUGIN_DIR)", nocom):
            self.add("W", "plugin-dir-write", path, ln, "writes inside the plugin folder, which is deleted on every "
                     "update; use wp_upload_dir()", code)
        for mm, ln, code in each(r"\b(foreach\s*\(\s*\$_(POST|GET|REQUEST)\s+as|"
                                 r"\w+\s*\([^;()]*\$_(POST|GET|REQUEST)\s*[,)])"):
            self.add("W", "whole-input", path, ln, "processes the whole superglobal; read only the keys you need",
                     code)
        for mm, ln, code in each(r"\$_(POST|GET|REQUEST|COOKIE)\s*\[[^\]]*\]"):
            s = masked.rfind(";", 0, mm.start()) + 1
            s = max(s, masked.rfind("{", 0, mm.start()) + 1)
            stmt = masked[s:masked.find(";", mm.end()) if masked.find(";", mm.end()) > 0 else len(masked)]
            if not SANITIZERS.search(stmt):
                self.add("W", "sanitize", path, ln, "request value used without sanitizing; wrap it, e.g. "
                         "sanitize_text_field( wp_unslash( $_POST['x'] ) )", code)

    # ------------------------------------------------------------ global names

    def scan_names(self, parsed):
        names = []  # (kind, name, path, line)
        options = {}
        crons = {}
        stores_table = None
        uninstall_hook = False
        for path, (src, masked, nocom) in parsed.items():
            namespaced = re.search(r"^\s*namespace\s+[\w\\]+\s*[;{]", nocom, re.M)
            class_spans = []
            for m in re.finditer(r"\b(class|interface|trait|enum)\s+(\w+)[^{;]*\{", masked):
                prev = masked[max(0, m.start() - 3):m.start()]
                if "::" in prev or re.search(r"\bnew\s*$", masked[max(0, m.start() - 6):m.start()]):
                    continue
                class_spans.append((m.start(), match_brace(masked, m.end() - 1)))
                if not namespaced:
                    names.append(("class", m.group(2), path, line_of(src, m.start())))
            for m in re.finditer(r"\bfunction\s+&?\s*(\w+)\s*\(", masked):
                if any(a < m.start() < b for a, b in class_spans) or namespaced:
                    continue
                names.append(("function", m.group(1), path, line_of(src, m.start())))
            for m in re.finditer(r"\bdefine\s*\(\s*['\"](\w+)['\"]", nocom):
                names.append(("constant", m.group(1), path, line_of(src, m.start())))
            for m in re.finditer(r"\b(add_option|update_option|get_option|delete_option)\s*\(\s*['\"]([^'\"]+)['\"]",
                                 nocom):
                if m.group(2).startswith(("siteurl", "home", "blogname", "admin_email", "active_plugins",
                                          "date_format", "time_format", "timezone_string", "gmt_offset",
                                          "permalink_structure", "blog_charset", "WPLANG", "posts_per_page",
                                          "show_on_front", "page_on_front", "page_for_posts", "users_can_register",
                                          "default_role", "start_of_week", "blogdescription", "template",
                                          "stylesheet", "upload_path", "wp_page_for_privacy_policy")):
                    continue
                names.append(("option", m.group(2), path, line_of(src, m.start())))
                if m.group(1) != "delete_option" and os.path.basename(path) != "uninstall.php":
                    options.setdefault(m.group(2), (path, line_of(src, m.start())))
            for m in re.finditer(r"\bregister_setting\s*\(\s*['\"][^'\"]+['\"]\s*,\s*['\"]([^'\"]+)['\"]", nocom):
                names.append(("option", m.group(1), path, line_of(src, m.start())))
                options.setdefault(m.group(1), (path, line_of(src, m.start())))
            for m in re.finditer(r"\bset_(site_)?transient\s*\(\s*['\"]([^'\"]+)['\"]", nocom):
                names.append(("transient", m.group(2), path, line_of(src, m.start())))
            for m in re.finditer(r"\bwp_schedule_(single_)?event\s*\(", nocom):
                args = split_args(nocom[m.end():m.end() + 400])
                hook = args[1] if m.group(1) else (args[2] if len(args) > 2 else "")
                hm = re.match(r"^['\"]([\w-]+)['\"]$", hook or "")
                if hm:
                    crons.setdefault(hm.group(1), (path, line_of(src, m.start())))
            if re.search(r"CREATE\s+TABLE", nocom, re.I):
                stores_table = stores_table or path
            if re.search(r"\bregister_uninstall_hook\s*\(", nocom):
                uninstall_hook = True

        # prefixes
        prefixes = [p for p in (self.prefixes_given or []) if p]
        if not prefixes:
            base = self.slug.replace("-", "_")
            prefixes = [base, base.replace("_", "")]
        self.prefixes_used = prefixes
        norm = [re.sub(r"[^a-z0-9]", "", p.lower()) for p in prefixes]
        for p in norm:
            if len(p) < 4:
                self.add("W", "prefix", None, 0, f"prefix '{p}' is shorter than 4 characters; reviewers ask for a "
                         "longer, distinct prefix")
        seen = set()
        for kind, name, path, ln in names:
            if (kind, name) in seen:
                continue
            seen.add((kind, name))
            if re.match(r"^(wp_|__|_)", name, re.I) and kind in ("function", "class", "constant"):
                self.add("E", "reserved-prefix", path, ln, f"{kind} {name}: wp_, __ and _ are reserved for core")
                continue
            if kind == "constant" and name in ("ABSPATH", "WP_UNINSTALL_PLUGIN", "DOING_AJAX", "DONOTCACHEPAGE"):
                continue
            n = re.sub(r"[^a-z0-9]", "", name.lower())
            if not any(n.startswith(p) for p in norm):
                self.add("E", "prefix", path, ln, f"{kind} '{name}' is not prefixed (expected one of: "
                         f"{', '.join(prefixes)}); generic names collide with other plugins")

        # uninstall cleanup
        uninstall = os.path.join(self.root, "uninstall.php")
        has_uninstall = os.path.isfile(uninstall)
        if (options or crons or stores_table) and not has_uninstall and not uninstall_hook:
            what = ", ".join(list(options)[:6] + [f"cron {c}" for c in crons] + (["custom table"] if stores_table
                                                                                 else []))
            self.add("W", "uninstall", None, 0, f"the plugin stores data ({what}) but has no uninstall.php or "
                     "register_uninstall_hook(); delete it on uninstall")
        if has_uninstall:
            text = open(uninstall, encoding="utf-8", errors="replace").read()
            quoted = [q for q in re.findall(r"['\"]([\w-]{5,})%?['\"]", text)]
            like = re.search(r"\bLIKE\b", text, re.I)
            for opt, (p, ln) in options.items():
                if opt not in text and not (like and any(opt.startswith(q) for q in quoted)):
                    self.add("W", "uninstall", uninstall, 0, f"uninstall.php does not delete option '{opt}' "
                             f"(stored at {os.path.relpath(p, self.root)}:{ln})")
            for hook in crons:
                if hook not in text:
                    self.add("W", "uninstall", uninstall, 0, f"uninstall.php does not clear cron hook '{hook}'")

    def run(self):
        self.walk()
        parsed = {}
        for path, src in sorted(self.files.items()):
            masked, nocom = self.scan_file(path, src)
            parsed[path] = (src, masked, nocom)
        self.scan_names(parsed)
        order = {"E": 0, "W": 1}
        self.issues.sort(key=lambda i: (order[i["level"]], i["file"], i["line"]))
        return self.issues


def strip_call(expr, start):
    """Return end index (exclusive) of the call whose '(' is at start."""
    return match_brace(expr, start, "(", ")") + 1


def output_branches(expr):
    """For `cond ? a : b` only a and b are printed; return the printed parts."""
    depth = 0
    for k, ch in enumerate(expr):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "?" and depth == 0 and expr[k + 1:k + 2] not in ("?", ">", ":") and expr[k - 1:k] != "?":
            rest = expr[k + 1:]
            d2 = 0
            for j, c2 in enumerate(rest):
                if c2 in "([":
                    d2 += 1
                elif c2 in ")]":
                    d2 -= 1
                elif c2 == ":" and d2 == 0 and rest[j + 1:j + 2] != ":" and rest[j - 1:j] != ":":
                    return [rest[:j], rest[j + 1:]]
            return [rest]
    return [expr]


def split_args(text):
    args, depth, cur = [], 0, ""
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
            if depth < 0:
                break
        if ch == "," and depth == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += ch
    args.append(cur.strip())
    return args


def unsafe_parts(expr):
    e = expr
    e = re.sub(r"\(\s*(int|integer|float|double|bool|boolean)\s*\)\s*\$?[\w>\-\[\]'\"_]*", " 0 ", e)
    # remove safe calls (innermost last is fine: we drop the whole call)
    changed = True
    while changed:
        changed = False
        for m in re.finditer(r"(?<![\w$>:])([A-Za-z_]\w*)\s*\(", e):
            name = m.group(1)
            if name in SAFE_CALLS:
                end = strip_call(e, m.end() - 1)
                e = e[:m.start()] + " 0 " + e[end:]
                changed = True
                break
    e = re.sub(r"'[_\s]*'", " ", e)          # single-quoted literals
    e = re.sub(r'"([^"]*)"', lambda mm: " " + re.sub(r"[_]", " ", mm.group(1)) + " ", e)
    if re.search(r"\$\w+", e):
        v = re.search(r"\$\w+(->\w+|\[[^\]]*\])*", e).group(0)
        return v
    for m in re.finditer(r"(?<![\w$>:])([A-Za-z_]\w*)\s*\(", e):
        if m.group(1) not in TRANSPARENT:
            return m.group(1) + "()"
    m = re.search(r"\b[A-Za-z_]\w*::\w+\s*\(|->\w+\s*\(", e)
    if m:
        return m.group(0).strip()
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plugin_dir")
    ap.add_argument("--prefix", help="comma-separated allowed prefixes, e.g. my_plugin,My_Plugin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--include-vendor", action="store_true", help="also scan vendor/ and lib/ folders")
    a = ap.parse_args()
    if not os.path.isdir(a.plugin_dir):
        print(f"not a folder: {a.plugin_dir}", file=sys.stderr)
        sys.exit(2)
    audit = Audit(a.plugin_dir, a.prefix.split(",") if a.prefix else None, a.include_vendor)
    issues = audit.run()
    errors = sum(1 for i in issues if i["level"] == "E")
    if a.json:
        print(json.dumps({"ok": errors == 0, "prefixes": audit.prefixes_used, "issues": issues}, indent=2))
    else:
        print(f"prefixes checked: {', '.join(audit.prefixes_used)} (override with --prefix)")
        for i in issues:
            loc = f"{i['file']}:{i['line']}" if i["line"] else i["file"]
            print(f"{i['level']} [{i['rule']}] {loc}  {i['message']}")
            if i["code"]:
                print(f"      {i['code']}")
        by_rule = Counter(i["rule"] for i in issues)
        print(f"static_audit: {errors} error(s), {len(issues) - errors} warning(s) "
              f"({', '.join(f'{k} {v}' for k, v in by_rule.most_common())}) -> {'FAIL' if errors else 'PASS'}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
