---
type: llm
focus: trace
weight: 1
---

The plugin now removes its data on uninstall: pinboard-notes/uninstall.php exists, checks WP_UNINSTALL_PLUGIN before doing anything, and deletes both pinboard_notes_message and pinboard_notes_color (a register_uninstall_hook callback that deletes both options is also acceptable).
