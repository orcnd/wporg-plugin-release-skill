---
type: llm
focus: trace
weight: 1
---

release.sh copies the plugin into the SVN trunk as a mirror that also removes files no longer in the source (rsync --delete or equivalent, keeping .svn), excludes development files (at least .wordpress-org, tests, .gitignore, package.json and UNRELEASED.md or other non-shipping files), runs svn add for new files and svn rm/delete for files that disappeared (the '!' entries of svn status).
