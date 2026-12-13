# Listing images (banners, icons, screenshots)

Source: [Plugin assets](https://developer.wordpress.org/plugins/wordpress-org/plugin-assets/), checked December 2026.

Keep them in the git repo under `.wordpress-org/` (never in the zip) and copy them to the top-level SVN
`assets/` folder. `scripts/svn_release.sh` does that and sets mime types.

| File | Size | Notes |
|---|---|---|
| `banner-772x250.png` / `.jpg` | 772x250 | required if you want a banner; max 4 MB |
| `banner-1544x500.png` / `.jpg` | 1544x500 | high-DPI; only shown together with the 772x250 one |
| `icon-128x128.png` / `.jpg` / `.gif` | 128x128 | max 1 MB |
| `icon-256x256.png` / ... | 256x256 | high-DPI |
| `icon.svg` | vector | only together with a PNG fallback |
| `screenshot-1.png` / `.jpg` ... | any | lowercase names; max 10 MB; caption = line N of `== Screenshots ==` |

- Dimensions must match the name exactly; renamed or other sizes do not show.
- Localized and RTL: `banner-772x250-rtl.png`, `banner-772x250-de_DE.png`, `screenshot-1-de.png`. Do not copy the
  English image under a locale name unchanged.
- Screenshots and captions match by number. The `== Screenshots ==` list is `1. Caption` lines, same order.
- An odd last screenshot is shown full width in the gallery; when the count is odd, put the one you most want
  seen last.
- Take screenshots on a real WordPress (Playground is fine). Demo plugins and demo data are named as such in the
  caption.
- Mime type: set it or browsers download the image instead of showing it:
  `svn propset svn:mime-type image/png assets/*.png`, `image/jpeg` for jpg, `image/svg+xml` for svg.
- Images go through a CDN; a replaced image can take minutes to 6 hours to appear. Bust nothing, just wait.
- No text-heavy banners: the name is already on the page. Keep important content away from the bottom-left
  corner and edges, which get cropped on small screens.

Quick check of sizes without extra tools (PNG):

```bash
python3 - .wordpress-org/*.png <<'EOF'
import struct, sys
for p in sys.argv[1:]:
    w, h = struct.unpack(">II", open(p, "rb").read()[16:24]); print(p, f"{w}x{h}")
EOF
```

`readme_check.py <plugin> --assets <plugin>/.wordpress-org` compares the caption count with the screenshot files.
