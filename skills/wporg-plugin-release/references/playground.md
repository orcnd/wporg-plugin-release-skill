# Live Preview: Playground blueprint.json

Source: [Previews and blueprints](https://developer.wordpress.org/plugins/wordpress-org/previews-and-blueprints/),
[Playground CLI](https://developer.wordpress.org/playground/developers/local-development/wp-playground-cli/).
Checked December 2026.

A plugin page without a blueprint shows "Missing or invalid blueprint.json file" to committers. With a valid one
the page gets a Preview button that opens the plugin in WordPress Playground in the visitor's browser.

## Where it goes and how it turns on

1. Commit the file to SVN at `assets/blueprints/blueprint.json` (top-level assets, not trunk). Only one blueprint
   is supported. Keep the source in git at `.wordpress-org/blueprints/blueprint.json`; `svn_release.sh` copies it.
2. At first only committers see a "Test Preview" button. Open it and check the landing page works.
3. A committer sets the preview to public on the plugin's Advanced tab.

The plugin page also offers "Download blueprint.json" with a generated starting file.

## A blueprint that shows the plugin working

```json
{
  "$schema": "https://playground.wordpress.net/blueprint-schema.json",
  "landingPage": "/my-plugin-demo/",
  "preferredVersions": { "php": "8.2", "wp": "latest" },
  "steps": [
    { "step": "login" },
    {
      "step": "installPlugin",
      "pluginData": { "resource": "wordpress.org/plugins", "slug": "my-plugin" },
      "options": { "activate": true }
    },
    {
      "step": "runPHP",
      "code": "<?php require_once '/wordpress/wp-load.php'; wp_insert_post( array( 'post_type' => 'page', 'post_status' => 'publish', 'post_title' => 'My Plugin demo', 'post_name' => 'my-plugin-demo', 'post_content' => wp_slash( '<!-- wp:paragraph --><p>Demo content</p><!-- /wp:paragraph -->' ) ) );"
    }
  ]
}
```

- Install from `wordpress.org/plugins` with your slug, so the preview always runs the released version.
- Land on something that shows the feature (a demo page, the settings screen), not an empty dashboard.
- `wp_slash()` block content passed to `wp_insert_post`, or block attributes with JSON lose their backslashes.
- Install dependencies (WooCommerce etc.) before your plugin. `login` without arguments logs in as the default
  admin.
- `runPHP` inside Playground may load wp-load.php; that is Playground's own bootstrap, not plugin code.

## Testing before you commit it

- Validate JSON: `python3 -m json.tool .wordpress-org/blueprints/blueprint.json >/dev/null`.
- Run it locally with your working copy mounted instead of the released plugin (needs Node, downloads the CLI):
  `npx @wp-playground/cli@latest server --blueprint=.wordpress-org/blueprints/blueprint.json --mount=.:/wordpress/wp-content/plugins/my-plugin --login`
  (temporarily drop the `installPlugin` step, or it overwrites the mount).
- Or open `https://playground.wordpress.net/?blueprint-url=<public raw URL of the file>` in a browser
  (`agent-browser open <url>`, then `agent-browser screenshot preview.png`).

## Playground for your own pre-release checks

- `npx @wp-playground/cli@latest start` in the plugin folder mounts it and logs in.
- Plugin Check inside Playground installs an `object-cache.php` drop-in; afterwards the site often answers 500.
  Restart Playground after a Plugin Check run instead of debugging the 500.
- Test uninstall by installing the built zip through Plugins > Add New > Upload, not a mounted folder: deleting a
  mounted plugin deletes your working folder.
