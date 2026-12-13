# wporg-plugin-release

![demo](docs/demo.gif)

A Claude skill that takes a WordPress plugin from "it works on my site" to the WordPress.org plugin directory,
and through every release after that. The Plugins Team sends back the same dozen issues again and again:
missing nonces, unescaped output, no ABSPATH guard, generic names, CDN scripts, a Stable tag that does not match
the plugin version. The skill finds them with two small scripts before the reviewer does, fixes them with the
patterns reviewers expect, answers the review email issue by issue, and stages SVN releases without ever
committing on its own. It was written from three plugins that passed WordPress.org review and the current
handbook pages.

## Install

1. As a Claude Code plugin:
   ```
   /plugin marketplace add orcnd/wporg-plugin-release-skill
   /plugin install wporg-plugin-release@wporg-plugin-release-skill
   ```
2. With the skills CLI: `npx skills add orcnd/wporg-plugin-release-skill`
3. By hand: copy `skills/wporg-plugin-release` to `~/.claude/skills/`.

## Usage

- "I want to submit my-plugin to WordPress.org this week. Check it like the review team would and fix it."
- "The plugin review team sent me this email: (paste). Fix the code and write my reply."
- "release 1.2.0, update SVN"
- "Bump Tested up to 6.9 on WordPress.org without a new release."
- "Add a banner, icon and a Live Preview blueprint to my plugin page."

The scripts also work on their own:

```bash
python3 skills/wporg-plugin-release/scripts/static_audit.py path/to/my-plugin
python3 skills/wporg-plugin-release/scripts/readme_check.py path/to/my-plugin --online
SVN_USER=yourname skills/wporg-plugin-release/scripts/svn_release.sh path/to/my-plugin path/to/my-plugin-svn
```

## How it works

1. `static_audit.py` masks comments, strings and HTML in every PHP file, then checks each function, echo and
   global name: nonce and capability checks on handlers, sanitizing and escaping, ABSPATH guards, prefixes,
   remote assets and calls, cURL, eval, SQL without prepare, uninstall cleanup, dev files in the package.
2. `readme_check.py` validates readme.txt: header fields, a short description of at most 150 characters,
   at most 5 tags, Tested up to (optionally against the live WordPress version), Stable tag against the plugin
   `Version:` header and version constant, matching licenses.
3. The skill fixes what they report using `references/review-rejections.md`, one section per review email
   heading with the code reviewers expect.
4. For a review email it fixes every occurrence in the plugin, not only the cited lines, and writes a short
   reply with one part per issue.
5. `svn_release.sh` mirrors the plugin into trunk, copies trunk to `tags/<version>`, puts images and the
   Playground blueprint in the top-level `assets/` folder, and stops at `svn status`. The owner commits, with
   their own username given at run time. A session that read untrusted text (a review email, forum posts) does
   not publish.

## Tests

Three eval cases in `skills/wporg-plugin-release/evals/`, run with Claude Sonnet (`claude -p --model sonnet`),
graded by a Sonnet judge against 4-5 assertions each.

| Case | With skill | Without skill |
|---|---|---|
| fix-seeded-plugin: a plugin with 6 seeded review problems | 5/5 | 4/5 |
| review-email-reply: a review email with 3 issues, fix and reply | 4/4 | 3/4 |
| svn-release-script: "release 1.2.0, update SVN" | 5/5 | 5/5 |

Model: Claude Sonnet, two iterations, about 1.50 USD of runs. Without the skill, Sonnet skipped uninstall
cleanup; in the review case it was cut off by a usage limit before writing the reply, so that case was graded
by hand (see `results/notes.md`). The SVN case does not separate the two; it stays as a regression check.

Re-run them with `claude plugin eval skills/wporg-plugin-release`.

## Credits

Rules and limits come from the WordPress.org Plugin Handbook: Detailed Plugin Guidelines, Common issues,
Plugin readmes, Plugin assets, Using Subversion, and Previews and blueprints (checked December 2026). Playground
commands from the WordPress Playground documentation.

## Limitations

- The audit is pattern based, not a PHP parser. Expect some false positives (for example an echo of a value
  that is safe by construction) and misses in unusual code. It does not replace the Plugin Check plugin, which
  still has to run on a real WordPress.
- Tested up to is only compared with the current WordPress release when `--online` or `--wp-version` is used.
- The skill cannot upload a zip, send an email or log in to WordPress.org; those steps are left to the owner
  on purpose.
- Review team wording and rules change; the references carry the date they were checked.

## License

MIT
