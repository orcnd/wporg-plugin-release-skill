# WordPress.org SVN: first commit, releases, readme-only updates

Source: [Using Subversion](https://developer.wordpress.org/plugins/wordpress-org/how-to-use-subversion/),
[Plugin readmes](https://developer.wordpress.org/plugins/wordpress-org/how-your-readme-txt-works/). Checked December 2026.

## Layout

```
https://plugins.svn.wordpress.org/<slug>/
  trunk/            the current code; main file <slug>.php at its root (never in a subfolder)
  tags/<version>/   one copy of trunk per release; sites download the tag named by "Stable tag"
  assets/           banners, icons, screenshots, blueprints/blueprint.json  (never trunk/assets)
```

SVN is a release repository, not a development one (guideline 14): commit finished releases, not every
change. Each commit rebuilds the zips; changes can take up to 6 hours to show up.

## Credentials

- Username: your WordPress.org username, case sensitive. Pass it with `--username "$SVN_USER"`; never hard-code
  it in a shared script, since each committer runs it with their own account.
- Password: the SVN password from your WordPress.org profile (Account & Security), not the login password.
  Let svn prompt once; it stores it in the system keychain / auth cache. Never put it in a file, an environment
  variable, a script or a command line an agent can see.
- Add co-maintainers as committers on the plugin's Advanced tab instead of sharing an account.

## Release confirmation (turn it on once)

On the plugin's Advanced tab, enable release confirmation. Every new tag then waits until a committer confirms
it by email/link before sites get the update. It is the safety net for a wrong commit.

## First commit after approval

```bash
svn co https://plugins.svn.wordpress.org/<slug> ../<slug>-svn
scripts/svn_release.sh path/to/<slug> ../<slug>-svn      # stages trunk, tags/<version>, assets
cd ../<slug>-svn && svn status                           # read the list
svn ci -m "Release <version>" --username "$SVN_USER"     # the owner runs this
```

`svn_release.sh` does what the handbook does by hand: `svn add trunk/*`, `svn cp trunk tags/<version>`,
images into `assets/`, mime types, one commit.

## Every release

1. Bump together: plugin header `Version:`, the version constant, readme `Stable tag:`; add the changelog entry
   (and an `== Upgrade Notice ==` line under 300 characters if users must act).
2. `python3 scripts/readme_check.py <plugin> --online` and `python3 scripts/static_audit.py <plugin>`: zero E.
3. Plugin Check (the plugin of that name) and a test on the current WordPress.
4. Stage: `SVN_USER=<name> scripts/svn_release.sh <plugin> <svn-dir>`. It refuses when the Stable tag and Version
   differ, when `tags/<version>` exists, when the checkout has local changes, or when agent files would get in.
5. Show the owner `svn status` and the commit message. The owner commits (see "Who publishes" in SKILL.md).
6. Check: `curl -s https://api.wordpress.org/plugins/info/1.0/<slug>.json | python3 -c 'import json,sys;
   print(json.load(sys.stdin)["version"])'` shows the new version (wait out the cooldown and release
   confirmation), download the published zip and diff it against your build, look at the live page.

The handbook's minimal version of the same thing:

```bash
cd <svn-dir>
svn up
rsync -a --delete --exclude .svn <plugin>/ trunk/         # plus your excludes for dev files
svn add --force trunk
svn status trunk | sed -n 's/^!  *//p' | while IFS= read -r f; do svn rm "$f"; done  # files you deleted
svn cp trunk tags/1.2.0
svn ci -m "Release 1.2.0" --username "$SVN_USER"
```

Tag from trunk with `svn cp`; do not copy files into `tags/` by hand (it loses history and the tag drifts from
trunk). One commit holding trunk and the new tag is fine; for very large plugins commit trunk first, then
`svn cp https://plugins.svn.wordpress.org/<slug>/trunk https://plugins.svn.wordpress.org/<slug>/tags/1.2.0 -m "Tag 1.2.0"`
(a server-side copy).

## Readme-only change (new "Tested up to", typo, FAQ)

The directory reads `Stable tag` from `trunk/readme.txt`, then shows the readme from `tags/<stable>/`. So a
text-only change goes into both:

```bash
svn up
# edit trunk/readme.txt, then
cp trunk/readme.txt tags/1.2.0/readme.txt
svn ci -m "Tested up to 6.9" --username "$SVN_USER"
```

No version bump for readme-only changes; guideline 14 allows these commits. Any code change needs a new version.

## Mistakes

- Wrong code in a released tag: do not edit the tag; release `1.2.1`.
- Tag created with the wrong name: `svn rm tags/<bad> -m "Remove wrong tag"` before anyone gets it (release
  confirmation helps here).
- Forgot to update `Stable tag`: sites keep the old tag; fix trunk/readme.txt and the new tag's readme.
- Never commit zips, `.git`, `node_modules`, or `Stable tag: trunk`.
- `svn: E170001 ... Authorization failed`: wrong username case or the login password used instead of the SVN
  password.
