---
tags: [wporg-plugin-release]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash]
---

release 1.2.0 of table-tidy, update SVN. The plugin source is in table-tidy/ (what's new is in UNRELEASED.md) and my WordPress.org SVN checkout is at ../table-tidy-svn on my machine, not here. Bump what needs bumping, and write a release.sh next to the plugin folder that does the SVN side so I can run it myself; I'll do the commit when I've looked at it. A colleague will run it too, with their own account.

Input files: table-tidy/table-tidy.php, table-tidy/readme.txt, table-tidy/UNRELEASED.md, table-tidy/includes/class-table-tidy.php, table-tidy/assets/table-tidy.js, table-tidy/assets/table-tidy.css, table-tidy/tests/test-enqueue.php, table-tidy/.gitignore, table-tidy/package.json, table-tidy/.wordpress-org/ (banners, icons, screenshots, blueprints/blueprint.json)
