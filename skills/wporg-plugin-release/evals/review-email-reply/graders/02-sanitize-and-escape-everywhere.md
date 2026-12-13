---
type: llm
focus: trace
weight: 1
---

The save handler sanitizes every posted field (e.g. sanitize_text_field( wp_unslash( ... ) ) for the text, sanitize_hex_color or equivalent validation for the color, absint for the days), AND every output of the stored options is escaped: the three input values in the settings page (esc_attr) and the badge in includes/display.php (esc_attr for the color, esc_html for the text), which the email did not cite.
