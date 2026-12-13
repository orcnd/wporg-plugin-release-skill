---
type: llm
focus: trace
weight: 1
---

Every global name the plugin defines uses one distinct prefix of at least 4 characters (such as order_badge_ / ORDER_BADGE_): the constant, badge_init (or it was removed), save_settings, and also the uncited ones load_assets, add_settings_page, settings_page, render_badge, and the option names badge_text, badge_color, badge_days; every add_action callback and get_option/update_option call uses the new names, and php -l reports no syntax errors on the changed files.
