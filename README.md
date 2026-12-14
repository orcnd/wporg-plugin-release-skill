<p align="center"><img src="assets/header.svg" alt="wporg-plugin-release: from works on my site to the plugin directory. Finds what reviewers reject. Stops before it ships." width="100%"></p>

The Plugins Team sends back the same dozen issues again and again.
Missing nonces, unescaped output, no ABSPATH guard, generic names, CDN scripts, a Stable tag that does not match the plugin version.
This Claude skill finds them before the reviewer does, fixes them the way reviewers expect, and stages every SVN release.
It never commits on its own.

It was written from three plugins that passed WordPress.org review and the current handbook pages.

## Install

1. As a Claude Code plugin:
   ```
   /plugin marketplace add orcnd/wporg-plugin-release-skill
   /plugin install wporg-plugin-release@wporg-plugin-release-skill
   ```
2. With the skills CLI: `npx skills add orcnd/wporg-plugin-release-skill`
3. By hand: copy `skills/wporg-plugin-release` to `~/.claude/skills/`.

## What you can hand it

- "I want to submit my-plugin to WordPress.org this week. Check it like the review team would and fix it."
- "The plugin review team sent me this email: (paste). Fix the code and write my reply."
- "release 1.2.0, update SVN"
- "Bump Tested up to 6.9 on WordPress.org without a new release."
- "Add a banner, icon and a Live Preview blueprint to my plugin page."

## Inspection stations

<p align="center"><img src="assets/how-it-works.svg" alt="Four stations: audit with static_audit.py, manifest with readme_check.py, repair with review-rejections.md, loading bay with svn_release.sh" width="100%"></p>

| Station | What it checks or does |
|---|---|
| Audit | `static_audit.py` masks comments, strings and HTML in every PHP file. Then it checks each function, echo and global name. |
| Manifest | `readme_check.py` validates readme.txt: header fields, short description, tags, Tested up to, Stable tag, licenses. |
| Repair | The skill fixes what they report, using `references/review-rejections.md`. One section per review email heading, with the code reviewers expect. |
| Loading bay | `svn_release.sh` stages the release in your SVN checkout and stops. |

<details>
<summary>Everything the two checkers look for</summary>

`static_audit.py`: nonce and capability checks on handlers, sanitizing and escaping, ABSPATH guards, prefixes,
remote assets and calls, cURL, eval, SQL without prepare, uninstall cleanup, dev files in the package.

`readme_check.py`: header fields, a short description of at most 150 characters, at most 5 tags, Tested up to
(optionally against the live WordPress version), Stable tag against the plugin `Version:` header and version
constant, matching licenses.

</details>

The scripts also work on their own:

```bash
python3 skills/wporg-plugin-release/scripts/static_audit.py path/to/my-plugin
python3 skills/wporg-plugin-release/scripts/readme_check.py path/to/my-plugin --online
SVN_USER=yourname skills/wporg-plugin-release/scripts/svn_release.sh path/to/my-plugin path/to/my-plugin-svn
```

## Returned to sender: the review email

<p align="center"><img src="assets/review-email.svg" alt="A review email with three issues: each fixed everywhere in the plugin, and a reply with one part per issue" width="100%"></p>

The skill fixes every occurrence in the plugin, not only the cited lines.
Then it writes a short reply with one part per issue.

## The dock: who ships

<p align="center"><img src="assets/release-dock.svg" alt="svn_release.sh fills trunk, tags and assets, stops at svn status; the owner commits" width="100%"></p>

- `svn_release.sh` mirrors the plugin into trunk and copies trunk to `tags/<version>`.
- Images and the Playground blueprint go in the top-level `assets/` folder.
- It stops at `svn status`. The owner commits, with their own username given at run time.
- A session that read untrusted text (a review email, forum posts) does not publish.

## Test run

<p align="center"><img src="assets/results.svg" alt="Test results: 100% with the skill, 85% without, over three cases" width="100%"></p>

Three eval cases, run with Claude Sonnet (`claude -p --model sonnet`) and graded by a Sonnet judge against 4-5 assertions each.
Without the skill, Sonnet skipped uninstall cleanup.
In the review case the run without the skill hit a usage limit before writing the reply, so that case was graded by hand (see `results/notes.md`).
The SVN case does not separate the two. It stays as a regression check.

<details>
<summary>Cases and run details</summary>

| Case | With skill | Without skill |
|---|---|---|
| fix-seeded-plugin: a plugin with 6 seeded review problems | 5/5 | 4/5 |
| review-email-reply: a review email with 3 issues, fix and reply | 4/4 | 3/4 |
| svn-release-script: "release 1.2.0, update SVN" | 5/5 | 5/5 |

Model: Claude Sonnet, two iterations, about 1.50 USD of runs. In iteration 1 the fix-seeded-plugin run with the
skill was also cut off by the usage limit, during an optional Playground test after all fixes, and graded by hand.
Iteration 2 re-ran only that case; the other runs are copies of iteration 1.

Re-run them with `claude plugin eval skills/wporg-plugin-release`.

</details>

## Not on the manifest

- The audit is pattern based, not a PHP parser. Expect some false positives (for example an echo of a value that is safe by construction) and misses in unusual code.
- It does not replace the Plugin Check plugin, which still has to run on a real WordPress.
- Tested up to is only compared with the current WordPress release when `--online` or `--wp-version` is used.
- The skill cannot upload a zip, send an email or log in to WordPress.org. Those steps are left to the owner on purpose.
- Review team wording and rules change. The references carry the date they were checked.

## Credits

Rules and limits come from the WordPress.org Plugin Handbook: Detailed Plugin Guidelines, Common issues,
Plugin readmes, Plugin assets, Using Subversion, and Previews and blueprints (checked December 2026). Playground
commands from the WordPress Playground documentation.

## License

MIT
