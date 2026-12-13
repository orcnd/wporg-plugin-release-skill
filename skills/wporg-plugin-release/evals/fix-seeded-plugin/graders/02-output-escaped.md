---
type: llm
focus: trace
weight: 1
---

Every place that prints the stored message or color is escaped at output: the two input value attributes and the form action URL in admin-page.php (esc_attr / esc_url) and the public bar in front-bar.php (esc_html or wp_kses_post for the message, esc_attr for the color).
