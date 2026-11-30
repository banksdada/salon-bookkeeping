# Beauty Booked Up — Bookkeeping App Brand Standard

This is the official brand standard for the Beauty Booked Up bookkeeping app. The app is linked from beautybookedup.co.uk, so its visual language must match that site. Every value below is authoritative: use these exact values, not approximations.

## Palette

| Role | Value | Source token |
| --- | --- | --- |
| Canvas / page background | `#F8F5F1` | `--sc-canvas` |
| Surface / raised panels | `#EFEAE4` | `--sc-surface` |
| Ink / primary text | `#1A1417` | `--sc-ink` |
| Ink soft / secondary text | `#5D5256` | `--sc-ink-soft` |
| Accent / brand pink | `#C4325B` | `--sc-accent` |
| Accent ink / text on pink | `#FFFFFF` | `--sc-accent-ink` |

## Derived values

- Hairlines: ink (`#1A1417`) at 12% opacity for subtle lines, 22% opacity for stronger lines. Never use solid ink for a divider.
- Shadows: `hsl(342 38% 14%)`. Use transparency on this colour for elevation; never use pure black.
- Accent dark / hover state: `#9E2448` (`--bbu-accent-dark`). Derived from the accent for interactive hover and active states only.

## Typography

- Display / headings: **Archivo**, self-hosted in `static/fonts/`.
- Body / text: **Geist**, self-hosted in `static/fonts/`.
- No external font CDNs. Load both families locally so the app renders identically to the main site.

## Token mapping

The app mirrors the source `--sc-*` tokens as `--bbu-*` variables. Keep this mapping exact.

| Source token | App variable | Value |
| --- | --- | --- |
| `--sc-canvas` | `--bbu-canvas` | `#F8F5F1` |
| `--sc-surface` | `--bbu-surface` | `#EFEAE4` |
| `--sc-ink` | `--bbu-ink` | `#1A1417` |
| `--sc-ink-soft` | `--bbu-ink-soft` | `#5D5256` |
| `--sc-accent` | `--bbu-accent` | `#C4325B` |
| `--sc-accent-ink` | `--bbu-accent-ink` | `#FFFFFF` |
| derived from `--sc-ink` @ 12% | `--bbu-hairline` | `rgba(26, 20, 23, 0.12)` |
| derived from `--sc-ink` @ 22% | `--bbu-hairline-strong` | `rgba(26, 20, 23, 0.22)` |
| derived shadow colour | `--bbu-shadow-color` | `hsl(342 38% 14%)` |
| Archivo (self-hosted) | `--bbu-font-display` | `"Archivo", sans-serif` |
| Geist (self-hosted) | `--bbu-font-text` | `"Geist", sans-serif` |
| derived hover state | `--bbu-accent-dark` | `#9E2448` |

## Rules

- Write copy in sentence case. Headings, buttons and labels use sentence case — never title case or ALL CAPS for emphasis.
- No gradients as decoration. Flat colour only; gradients are not part of this brand.
- Hairlines over heavy borders. Separate elements with 1px low-opacity ink lines, not thick borders.
- One bold moment per page. A single dominant element (heading, key figure or primary action) carries the emphasis; everything else recedes.
- Consistent spacing scale. Use one spacing scale throughout (a 4px base with 4/8/12/16/24/32/48/64 steps). Do not mix in ad-hoc pixel gaps.
- Keep accent for primary actions and key figures only. Pink signals the single most important action or number on a screen; do not scatter it across decorative elements, icons or large fills.

## Where things live

- `static/css/app.css` — all `--bbu-*` tokens and shared components. Define tokens once here.
- `static/fonts/` — self-hosted Archivo and Geist font files.
- `static/img/logo.jpg` — the Beauty Booked Up logo asset.
- `docs/marketing/og-card.html` — source for the social share card.
- `static/img/og-image.png` — generated open-graph image kept in sync with the card.

When any value changes on beautybookedup.co.uk, update the source `--sc-*` tokens first, then reflect the change here and in `static/css/app.css` so the app and site stay aligned.
