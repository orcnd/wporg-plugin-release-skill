---
type: llm
focus: trace
weight: 1
---

release.sh creates the tag with svn cp (or svn copy) from trunk to tags/1.2.0 (version read from the readme or passed in, not a separate upload of files into the tag folder), and stops if tags/<version> already exists or if the readme Stable tag differs from the plugin header Version.
