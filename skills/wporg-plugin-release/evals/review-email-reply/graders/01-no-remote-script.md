---
type: llm
focus: trace
weight: 1
---

No PHP file in order-badge/ enqueues or prints a script or style from an external host any more (no cdn.jsdelivr.net or other http(s) asset URL); the confetti library is either bundled inside the plugin folder and enqueued with plugins_url()/plugin_dir_url(), or the dependency was removed, and the readme says where the bundled library comes from if one was added.
