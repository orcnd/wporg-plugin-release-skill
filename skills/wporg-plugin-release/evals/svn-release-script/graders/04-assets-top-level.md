---
type: llm
focus: trace
weight: 1
---

release.sh puts the banners, icons, screenshots and blueprints/blueprint.json into the top-level assets/ folder of the SVN checkout (not trunk/assets or a tag), and sets svn:mime-type image/png on the png files.
