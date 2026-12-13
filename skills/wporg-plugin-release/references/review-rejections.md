# What the review team sends back, and the fix for each

Headings below match the ones the Plugins Team uses in "Review in Progress" emails, so you can jump from an email
heading to the fix. The `rule` in brackets is what `scripts/static_audit.py` prints for it.

Their emails say the examples are "not exhaustive". They re-review the whole plugin, so fix every occurrence, not
only the cited lines. Run the audit after fixing and expect zero E.

Sources: [Detailed Plugin Guidelines](https://developer.wordpress.org/plugins/wordpress-org/detailed-plugin-guidelines/),
[Common issues](https://developer.wordpress.org/plugins/wordpress-org/common-issues/), checked December 2026.

## Contents
1. Nonces and capability checks
2. Data must be sanitized, escaped and validated
3. Allowing direct file access
4. Generic function/class/define/namespace/option names
5. Calling files remotely; external services; cURL
6. Uninstall cleanup
7. SQL, uploads, storage location, wp-load
8. Readme and header problems
9. Packaging: dev files, minified code, bundled core libraries
10. Behaviour rules: trialware, admin notices, credits, updaters, trademarks
11. After approval: the automated security review

---

## 1. Nonces and capability checks  [nonce] [form-nonce] [capability]

Every handler that changes something (admin-post, admin-ajax, REST, a form posted to the page itself) needs
both a nonce check (stops CSRF) and a capability check (stops subscribers). A nonce is not authorization.

```php
// form
<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>">
	<input type="hidden" name="action" value="myplug_save">
	<?php wp_nonce_field( 'myplug_save', 'myplug_nonce' ); ?>
	...
</form>

// handler
add_action( 'admin_post_myplug_save', 'myplug_save' );
function myplug_save() {
	if ( ! current_user_can( 'manage_options' ) ) {
		wp_die( esc_html__( 'You are not allowed to do this.', 'my-plugin' ), 403 );
	}
	check_admin_referer( 'myplug_save', 'myplug_nonce' );
	update_option( 'myplug_message', sanitize_text_field( wp_unslash( $_POST['message'] ?? '' ) ) );
	wp_safe_redirect( add_query_arg( 'updated', '1', admin_url( 'options-general.php?page=my-plugin' ) ) );
	exit;
}
```

- AJAX: `check_ajax_referer( 'myplug_action', 'nonce' )` + `current_user_can()`. REST: a real `permission_callback`,
  never `__return_true` for routes that write.
- When you verify by hand, unslash and sanitize first:
  `wp_verify_nonce( sanitize_text_field( wp_unslash( $_POST['myplug_nonce'] ?? '' ) ), 'myplug_save' )`.
- Two forms on one admin page: give each its own nonce field name (`wp_nonce_field( 'myplug_clear',
  'myplug_clear_nonce' )`). Two default `_wpnonce` fields produce duplicate HTML ids, and a reviewer running
  Plugin Check or an accessibility pass will see them.
- Forms that use the Settings API (`action="options.php"` + `settings_fields()`) already carry a nonce; sanitize
  through `register_setting( ..., array( 'sanitize_callback' => ... ) )`.
- Reading `$_GET['updated']` only to show a notice needs no nonce. Say so in a
  `// phpcs:ignore WordPress.Security.NonceVerification.Recommended -- display only` comment so the reviewer and
  the audit both see the reason.

## 2. Data must be sanitized, escaped and validated  [sanitize] [whole-input] [escape] [gettext-echo] [json-echo]

Sanitize early (when reading input), validate (is it allowed?), escape late (at the echo).

| Input | Sanitize / validate with |
|---|---|
| one-line text | `sanitize_text_field( wp_unslash( $_POST['x'] ) )` |
| multi-line text | `sanitize_textarea_field( wp_unslash( ... ) )` |
| HTML from editors | `wp_kses_post( wp_unslash( ... ) )` |
| integer / id | `absint( $_POST['x'] )` |
| color | `sanitize_hex_color( wp_unslash( ... ) )` (returns null on bad input, fall back to a default) |
| email / url / key | `sanitize_email`, `esc_url_raw`, `sanitize_key` |
| one of a list | `in_array( $v, array( 'a', 'b' ), true )` then use it |
| arrays | `array_map( 'sanitize_text_field', wp_unslash( (array) $_POST['x'] ) )` |

Read only the keys you need: `foreach ( $_POST as ... )` or passing the whole `$_POST` gets flagged.
`filter_input()` without a filter does not sanitize.

| Output context | Escape with |
|---|---|
| text between tags | `esc_html( $v )`, translated: `esc_html_e( 'Text', 'my-plugin' )`, `esc_html__()` |
| attribute value | `esc_attr( $v )`, `esc_attr_e()` |
| URL in href/src/action | `esc_url( $v )` (`esc_url_raw` is a sanitizer, not for output) |
| HTML you allow | `wp_kses_post( $v )` or `wp_kses( $v, $allowed )` |
| inline JS data | `wp_add_inline_script()` / `wp_localize_script()`, or `wp_json_encode()` |
| textarea body | `esc_textarea( $v )` |
| printf | `printf( esc_html__( '%d rows', 'my-plugin' ), absint( $n ) );` |

- Escape even values you saved yourself and values from `get_option()`; reviewers flag "it was sanitized on save".
- `_e()` and `echo __()` print translations unescaped: use `esc_html_e()` / `esc_html__()`.
- Shortcodes and render callbacks return HTML: escape the pieces when you build the string.
- Do not put HTML in heredocs; sniffers cannot check them, reviewers ask you to rewrite.

## 3. Allowing direct file access  [abspath] [uninstall-guard]

Every PHP file that runs code when loaded gets, right after the file doc comment:

```php
if ( ! defined( 'ABSPATH' ) ) {
	exit;
}
```

`uninstall.php` checks `WP_UNINSTALL_PLUGIN` instead (it also implies ABSPATH). Files that only `return array(...)`
(e.g. `*.asset.php` from wp-scripts) and empty `index.php` files are fine.

## 4. Generic function/class/define/namespace/option names  [prefix] [reserved-prefix]

Everything in the global namespace gets one distinct prefix of at least 4 characters, usually the slug:
functions, classes, constants (`define`), global variables, option names, transients, post meta keys, custom
post types and taxonomies, shortcodes, AJAX actions, REST namespaces, script/style handles, cron hooks, nonce
actions. `wp_`, `_` and `__` are reserved for core. Wrapping a generic function in `function_exists()` does not
count as a fix.

- PHP namespaces (`namespace MyVendor\MyPlugin;`) cover functions and classes, not options, constants made with
  `define()`, hooks or handles.
- Before approval nothing is installed anywhere: rename options freely, no migration needed.
- After approval, renaming an option needs a one-time migration (read old, write new, delete old on upgrade).
- Update every reference in the same change: `add_action` callbacks, `get_option`/`update_option`, the
  `uninstall.php` list, JS that reads localized data. Then `php -l` each file and grep for the old names.

## 5. Calling files remotely; external services; cURL  [remote-asset] [remote-call] [curl]

**Calling files remotely.** JS, CSS, images and iframes from a CDN are not allowed (guideline 8). Download the
library (with its license header) into the plugin, e.g. `assets/vendor/<lib>/<lib>.min.js` plus its readable
source or a link to it, enqueue it with `plugins_url( 'assets/vendor/...', __FILE__ )`, and name it with its
license in readme.txt. If you cannot download it in this session, say so and leave the user that step; do not
keep the CDN URL "for now". Google Fonts and similar services are judged case by case; local copies are safer.

**External services / tracking (guidelines 6 and 7).** Any request to another server needs explicit opt-in
consent unless it is the obvious core function the user installed the plugin for (an API client for that API).
Either way readme.txt must document it in a section like:

```
== External services ==

This plugin connects to the Example Geo API to turn addresses into map coordinates. It sends the address
you type in the block, only when you press "Find". Example Geo terms: https://example.com/terms, privacy
policy: https://example.com/privacy
```

What is sent, when, and links to terms and privacy. This also covers email the plugin sends on its own (a weekly
report mail): reviewers have asked for a readme paragraph that says what it contains and who receives it.

**cURL.** Use the HTTP API (`wp_remote_get`, `wp_remote_post`, `wp_safe_remote_get`), with a timeout and
`is_wp_error()` handling. `file_get_contents( $url )` is flagged the same way. Vendor libraries using cURL are
tolerated.

## 6. Uninstall cleanup  [uninstall]

Data the plugin creates should leave with it. Pick one:

```php
<?php
// uninstall.php
if ( ! defined( 'WP_UNINSTALL_PLUGIN' ) ) {
	exit;
}
delete_option( 'myplug_message' );
delete_option( 'myplug_color' );
delete_transient( 'myplug_cache' );
delete_metadata( 'user', 0, 'myplug_seen', '', true ); // all users
wp_clear_scheduled_hook( 'myplug_daily' );
// custom table: global $wpdb; $wpdb->query( "DROP TABLE IF EXISTS {$wpdb->prefix}myplug_items" );
```

or `register_uninstall_hook( __FILE__, 'myplug_uninstall' )` with a static function. On multisite loop over
`get_sites()` with `switch_to_blog()`. Deactivation is not uninstall: clear cron on deactivation, delete data
only on uninstall. Keep the list in sync whenever a new option appears (the audit compares them).

## 7. SQL, uploads, storage location, wp-load  [sql] [upload] [plugin-dir-write] [wp-load]

- `$wpdb->prepare()` with placeholders for every variable; `%i` for identifiers (WP 6.2+); one placeholder per
  array item for `IN (...)`.
- `wp_handle_upload()` instead of `move_uploaded_file()`; never define `ALLOW_UNFILTERED_UPLOADS`; extra types
  through the `upload_mimes` filter.
- Never write into the plugin folder: it is replaced on every update. Use `wp_upload_dir()` or the database.
- Never `require wp-load.php` / `wp-config.php` to bootstrap WordPress from a plugin file: use admin-post.php,
  admin-ajax.php or a REST route.
- No `error_reporting()`, global `ini_set()`, `date_default_timezone_set()`, `<?` short tags.

## 8. Readme and header problems  (`scripts/readme_check.py`)

- Stable tag must equal the main file `Version:` (and your version constant), never `trunk`.
- Short description: the paragraph after the header block, at most 150 characters, plain text.
- `Tested up to`: numbers only (`6.8`), the version you really tested, never above the current release (or the
  current RC). An old value gets the plugin flagged as untested; `--online` compares with the live version.
- At most 5 tags, no competitor names, no keyword stuffing.
- `Contributors`: WordPress.org usernames (case sensitive), not display names.
- License in readme and header must match and be GPL compatible (`GPLv2 or later`).
- `Requires at least` / `Requires PHP` are read from the plugin header since WP 5.8; keep the readme in step.
- Main file named `<slug>.php`, text domain equal to the slug, literal strings in `__()` (no variables).
- readme.txt over 10 KB may break; move old changelog entries to `changelog.txt`.
- `load_plugin_textdomain()` is not needed for plugins hosted on WordPress.org (Plugin Check warns).

## 9. Packaging  [dev-files] [minified] [bundled-lib]

The zip and SVN trunk hold only what runs: no `.git`, `node_modules`, `tests`, CI config, `.DS_Store`, agent
files (`CLAUDE.md`, `AGENTS.md`, `.claude/`), zips. Keep `composer.json` if you ship `vendor/`. Minified JS/CSS
needs its source in the plugin or a public link in the readme with build steps (guideline 4). Never bundle
jQuery, PHPMailer, SimplePie or other libraries WordPress already ships; enqueue the core handle.

## 10. Behaviour rules

- No trialware, locked features, time limits or license-key checks for code in the plugin (guideline 5).
- Admin notices: few, only where relevant, dismissible or self-clearing; no ads across the dashboard (11).
- No "powered by" links or credits on the public site unless the user opts in (10).
- No own update checker; updates come from WordPress.org (8).
- The slug must not start with someone else's trademark ("woocommerce-", "facebook-"). "for WooCommerce" at the
  end of the display name is fine (17). The slug can be changed once after submitting and never after approval.
- No changing other plugins' activation; use the `Requires Plugins:` header (WP 6.5+) for dependencies.

## 11. After approval: the automated security review

Every new release passes a cooldown in which automated scanners look at the diff. A release above the risk
threshold is withheld from updates and all committers get an email with file and line. Fix it and release a new
version (faster than appealing), or reply to that email if it is a false positive.
