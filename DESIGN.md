# Design System - Wine Tracker

> **Single source of truth** for all UI decisions in the Wine Tracker app (templates + `style.css` + `theme.js`). Consolidated from the full as-is inventory of 2026-10-18 - it documents the current state, defines target scales and maintains the migration list. The former `STYLE_GUIDE.md` has been fully absorbed into this document.
>
> **Scope of authority:** New UI work follows the target values in this document. Existing code that deviates is listed in `## Known Gaps & Migration` - it gets migrated the next time the spot is touched, not in a big-bang rewrite.
>
> **For codegen + audits:** The machine-readable token layer lives in the JSONC block under `## Tokens (machine-readable)`. Audits read that block, not the prose.
>
> The landing page (`docs/`) is a separate, dark-only system with its own token set. It is specified in `## Website` and in the `website` key of the token block; the app rules above that section do not apply to it.
>
> Out of scope: `wine-tracker-dev/` (generated mirror).

## Overview

Wine Tracker is a Flask app with classic server rendering and a hand-written CSS layer without a framework. The system rests on **10 core tokens** (`--bg --surface --border --accent --accent2 --gold --text --muted --empty --shadow`), fully defined in **7 themes x light/dark** (14 sets). On top of that come the theme-independent **wine type colors** (`--wine-*`), `--radius` and the **semantic tokens** (`--danger --success --warning --on-accent --overlay*`).

- **Default theme is `noir`** (the landing page look: wine-dark canvas, rose accent, gold), default mode is `system` (prefers-color-scheme). Dark is the `:root` base, light is the class `html.light`, themes via `html[data-theme]` (classic has no attribute).
- **Font:** system stack (`-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`), no webfonts. `monospace` is reserved for technical identifiers (API keys, model IDs, Vivino IDs). Icons: Lucide, served locally as CSS masks from the generated `static/lucide.css` (`<i class="lucide lucide-<name>">`), coloured through `color` and sized through `font-size`. New icons are added to `scripts/build-icons.py`, which regenerates the file. Icons Lucide does not offer (the sparkling-wine flute, drawn on the Lucide grid, and the GitHub mark from Simple Icons) are SVG files in `scripts/icons/`.
- **Surface logic:** `--bg` is the canvas, `--surface` carries cards/modals/panels, `--empty` marks empty states. Separation through 1px `--border` lines and surface changes; shadows only for real elevation.
- **`--accent` is the action color** (primary buttons, active states, FAB, links), `--accent2` its darker hover step for surfaces. `--gold` is the accolade color for wine value (stars, prices, bottle badges) - an orange in the HA theme.
- **Accessibility:** WCAG AA (4.5:1 text, 3:1 UI components) is the binding target in all 14 sets. Known violations are listed in the migration list.

## Design Principles

1. **One token, one role.** Color, radius, shadow, spacing and duration come from the token/scale layer; code references the name, never an inline literal. What the scale does not provide is not invented but added here.
2. **Every role has exactly one component.** There is ONE primary button, ONE secondary button, ONE input recipe, ONE popover recipe. Variants come from modifiers, not from new parallel classes.
3. **14 sets or not at all.** Every color decision is made against all 7 themes x light/dark. A value that only works in dark mode gets a light/dark pair.
4. **Accent acts, gold accolades.** `--accent` marks actions and active states, `--gold` exclusively wine value. The two never swap roles.
5. **AA is non-negotiable.** Text 4.5:1, UI components 3:1 - in every set. Where a theme color misses that, the color is adjusted or an `--on-accent` override is set; the threshold is never softened.
6. **Touch first.** Hover is reinforcement, never the carrier of information; hover styles live behind `@media (hover: hover)`. `:active`, `:disabled` and `:focus-visible` are mandatory states of interactive components.

## Tokens (machine-readable)

```jsonc
{
  "$id": "design-tokens/wine-tracker",
  "meta": {
    "defaultTheme": "noir",
    "defaultMode": "system",
    "themeStrategy": ":root = dark base; html.light; html[data-theme=x]; classic = no attribute",
    "fontStrategy": "system stack, no webfonts; monospace only for technical identifiers"
  },
  "requirements": {
    "darkMode": true,          // all 7 themes in light + dark
    "responsive": true,        // breakpoints below
    "a11y": "WCAG AA"          // 4.5:1 text, 3:1 UI, focus-visible mandatory
  },
  // 10 core tokens x 14 sets (theme: [dark, light])
  "themes": {
    "tokens": ["bg", "surface", "border", "accent", "accent2", "gold", "text", "muted", "empty"],
    "noir":          { "dark": ["#110a0c","#1c1215","#35282c","#fb7185","#f43f5e","#f5b14c","#f3eced","#b8a6aa","#241a1d"],
                       "light": ["#fefafa","#ffffff","#e7d5d8","#be123c","#9f1239","#9a5b06","#1f1215","#6f5d61","#f5ecee"] },
    "classic":       { "dark": ["#1a0a0f","#2a1520","#5a2a3a","#c0392b","#8b1a2a","#d4a843","#f0e0e5","#9b7b83","#3a2a30"],
                       "light": ["#f5f0eb","#ffffff","#ddd0c8","#a03025","#7a1520","#8f721e","#2a1a10","#7a6a60","#ece5de"] },
    "vineyard":      { "dark": ["#0f1a12","#1a2a1e","#3a5a3e","#3a863d","#2e7d32","#c9a84c","#e0f0e5","#7a9a80","#253525"],
                       "light": ["#f0f5ef","#ffffff","#c5d8c5","#348538","#2e7d32","#867624","#1a2a1a","#5d765d","#e0ece0"] },
    "champagne":     { "dark": ["#1a1508","#2a2418","#5a4a35","#8c722a","#6e5a21","#d4a843","#f0ebe0","#9a8a70","#352e20"],
                       "light": ["#faf8f0","#ffffff","#e0d8c5","#8e722b","#806520","#8f721e","#2a2510","#7c715d","#f0ebe0"] },
    "slate":         { "dark": ["#12151c","#1c2030","#3a4058","#4368f9","#4263d8","#c9a84c","#dde0f0","#8088a4","#252838"],
                       "light": ["#f0f2f8","#ffffff","#c8cee0","#4263d8","#3050b8","#7a7a30","#1a1e30","#606880","#e2e5f0"] },
    "burgundy":      { "dark": ["#180a1c","#281525","#58284e","#ab47bc","#8e24aa","#d4a843","#f0e0f2","#9a7a95","#301a30"],
                       "light": ["#f8f0f8","#ffffff","#ddc5dd","#9c27b0","#7b1fa2","#8a6a30","#2a1a2c","#7a6080","#ece0ee"] },
    "homeassistant": { "dark": ["#111111","#1c1c1c","#3a3a3a","#0080a6","#006787","#ff9800","#e1e1e1","#9b9b9b","#282828"],
                       "light": ["#fafafa","#ffffff","#cccccc","#006787","#004156","#c94e00","#141414","#5e5e5e","#e6e6e6"] }
  },
  "shadowToken": { "dark": "0 4px 24px rgba(0,0,0,.5)", "light": "0 4px 24px rgba(0,0,0,.1)" },
  // semantic tokens, theme-independent, as light/dark pairs
  "semantic": {
    "danger":   { "dark": "#e74c3c", "light": "#c0392b" },
    "dangerFill": "#c0392b",          // solid danger surfaces (delete button), same in both modes
    "dangerFillHover": "#a93226",
    "success":  { "dark": "#27ae60", "light": "#1e8449" },
    "warning":  { "dark": "#e67e22", "light": "#b45309" },
    "onAccent": "#ffffff",            // target; themes whose accent misses AA adjust the accent (see migration)
    "onAccentNoirDark": "#1c0f13",    // the only override: the rose accent of noir dark carries dark text
    "onDanger": "#ffffff",            // text on --danger-fill, independent of the theme's --on-accent
    "overlay":        "rgba(0,0,0,.75)",   // modal scrim
    "overlayStrong":  "rgba(0,0,0,.92)",   // lightbox
    "overlaySoft":    "rgba(0,0,0,.6)"     // dialog on top of a modal
  },
  "wineColors": {
    "rotwein": "#803039", "weisswein": "#f4ca4f", "rose": "#ffd1d8", "schaumwein": "#f3efaf",
    "dessertwein": "#eb7a17", "likoerwein": "#800f1c", "anderes": "#6c3461", "empty": "#aaa"
  },
  "scales": {
    "fontSize":  [".65rem", ".7rem", ".75rem", ".8rem", ".85rem", ".9rem", ".95rem", "1rem", "1.1rem", "1.25rem", "1.5rem", "2rem"],
    "fontWeight": [400, 500, 600, 700],
    "spacing":   [".25rem", ".5rem", ".75rem", "1rem", "1.25rem", "1.5rem", "2rem", "2.5rem"],
    "radius":    { "container": "12px", "containerNoir": "18px", "popover": "10px", "control": "8px", "item": "6px", "tag": "4px", "pill": "999px", "circle": "50%" },
    "controlHeight": { "bar": "56px", "control": "38px", "iconButton": "34px", "iconButtonMobile": "30px", "toggle": "24px" },
    "zIndex":    { "inCard": 2, "stickyHeader": 100, "tabBar": 140, "fabPopover": 150, "modal": 200, "dialogOnModal": 220, "lightbox": 300, "tooltip": 500, "dropdown": 1000, "toast": 9999, "modalDropdown": 10000 },
    "motionMs":  { "hoverColor": 150, "standard": 200, "layout": 250, "fade": 400 },
    "shadow":    { "elevation": "var(--shadow)", "floating": "0 8px 24px rgba(0,0,0,.4)", "toast": "0 4px 16px rgba(0,0,0,.3)" }
  },
  "breakpoints": { "phone": 500, "mobileNav": 600, "modalWide": 700, "chatSidebar": 768, "navCollapse": 800, "tableTrim": 900 },
  // landing page (docs/site.css), dark only, independent of the app themes
  "website": {
    "colors": {
      "bg": "#110a0c", "bgRaised": "#1c1215", "bgSunken": "#0b0607",
      "line": "rgba(255,255,255,.08)", "tint": "rgba(255,255,255,.08)", "tintHover": "rgba(255,255,255,.12)",
      "text": "#f3eced", "muted": "#b8a6aa", "codeText": "#e7dadd", "link": "#fda4af",
      "bright": "#fff", "onBright": "#1c0f13",
      "wine": "#be123c", "crimson": "#e11d48", "rose": "#fb7185", "gold": "#f5b14c",
      "overlayStrong": "rgba(0,0,0,.92)"
    },
    "radius":   { "container": "18px", "band": "28px", "code": "12px", "inlineCode": "6px", "pill": "999px" },
    "layout":   { "maxWidth": "1120px", "sectionPadding": "96px 24px", "sectionPaddingMobile": "72px 20px", "shotMaxWidth": "1040px" },
    "fontSize": { "body": "17px", "h1": "clamp(44px, 7vw, 80px)", "h2": "clamp(32px, 4.5vw, 48px)", "h3": "19px", "lead": "clamp(18px, 2.2vw, 21px)", "small": "14px" },
    "fontWeight": [400, 600, 650, 750, 800],
    "shadow":   { "shot": "0 40px 120px rgba(0,0,0,.6), 0 0 0 1px rgba(255,255,255,.03)", "lightbox": "0 0 40px rgba(0,0,0,.6)" },
    "breakpoints": { "stack": 860, "featuresTwoColumns": 1040 },
    "screenshots": { "viewport": "1280x800", "deviceScaleFactor": 2, "pixels": "2560x1600", "formats": ["webp", "png"] }
  }
}
```

## Colors

- **Core tokens:** see the theme matrix above. `--accent2` is darker than `--accent` in all sets and serves as the **hover surface** for solid accent elements. As a hover **text color**, `--accent2` is forbidden in dark mode (too dark on dark ground, contrast down to 1.9:1) - hover text switches to `--text` or `--accent` instead.
- **Semantics:** `--danger`/`--success`/`--warning` progressively replace the ~30 hardcoded `#e74c3c`/`#27ae60`/`#e67e22` spots; every usage automatically gains the light variant. Danger surfaces (delete button) use `--danger-fill`/`--danger-fill-hover` (dark-enough reds, identical in both modes) with `--on-danger` text.
- **`--on-accent` per theme:** white in every set except noir dark, whose rose accent (`#fb7185`) misses 4.5:1 against white and therefore carries dark text (`#1c0f13`, 6.9:1 on `--accent`, 5.1:1 on `--accent2`). Everything that sits on a solid accent surface (text, icons, the knob of a checked toggle) uses `--on-accent`, never a literal `#fff`.
- **Noir extras:** in dark mode the canvas carries two radial glows mixed from `--accent2` and `--gold`; the header is a glass bar (`--bg` at 80% + 16px blur, no shadow); the bottle/wine counters render as an `--accent` to `--gold` gradient text. These are the only theme-specific component rules.
- **Hover tints:** `color-mix(in srgb, var(--accent) 10%, transparent)` is the standard tint for list/item hover. Black/white alpha tints are retired (they fail depending on mode; the nav still uses black alpha in dark mode - migration list).
- **Overlays:** `--overlay` (modal), `--overlay-strong` (lightbox), `--overlay-soft` (dialog on top of a modal). No other scrim values.
- **Wine type colors** (`--wine-*`) are data colors for ribbons, dots, charts - identical across all themes and never used for UI states. Ribbon text: `#333` on light types (white/rose/sparkling), otherwise `#fff`.
- **Theme preview colors** (settings dropdown) are deliberately hardcoded `[bg-dark, accent-dark, gold-dark]` - the only permitted hex duplication, since they show all themes at once.

## Typography

- **Family:** system stack on `body`; `font-family: inherit` on all form controls (global rule - migration list). `monospace` only for technical identifiers.
- **Target scale** (12 steps): `.65 / .7 / .75 / .8 / .85 / .9 / .95 / 1 / 1.1 / 1.25 / 1.5 / 2rem`. Larger values (2.5-4rem) only for icon placeholders and empty states. The legacy in-between values (`.72 .78 .82 .88 .92 .97 1.05 1.15 1.2rem`, `10px`) are deprecated and get rounded to the nearest scale step when touched.
- **Roles:** `.85rem` UI default (nav, tabs, tables, chips) - `.9rem` inputs and dialog buttons - `.8rem` labels and secondary text - `.7rem` uppercase section titles (+ `letter-spacing .05em`) - `.75rem` data chips - `1.1rem` modal headers and icon buttons.
- **Weights:** 400 body text - 500 navigation - 600 buttons, table headers, active secondary elements - 700 primary buttons, card/modal titles, active navigation. 800 only for big statistic numbers.
- **Uppercase label recipe:** `.7rem / 600 / uppercase / letter-spacing .05em / --muted` - applies to all section titles (unify settings, filter, table → migration list).

## Spacing & Layout

- **Grid:** 4px base; scale `.25 / .5 / .75 / 1 / 1.25 / 1.5 / 2 / 2.5rem`. Component fine values (`.35 .4 .6rem`) are allowed inside component recipes; new layout spacing comes from the scale. px spacing only for 1px lines and 2-6px micro details.
- **Core recipes:** input padding `.55rem .75rem` - button padding `0 1.2rem` (with fixed height) or `.6rem 1rem` - card body `.75rem 1rem` - modal header `1rem 1.25rem` - modal body `1.25rem` (gap `.9rem`) - modal footer `0 1.25rem 1.25rem` (gap `.75rem`) - this is the base rule for ALL modals (deviations in the migration list).
- **Containers:** content pages (stats/timeline) max-width 900px, padding 1.5rem. Card grid `1.25rem 1.5rem`, gap 1rem, padding-bottom 5rem (FAB space).
- **Safe area:** `env(safe-area-inset-bottom)` on tab bar, FAB and chat page - **except** `body.embedded` (HA ingress handles the safe area itself).

## Shape (Radius)

| Step | Value | Usage |
|---|---|---|
| container | `var(--radius)` = 12px (noir: 18px) | cards, modals, panels, stat cards, chat composer |
| popover | 10px | popovers, dropdown lists, tooltips, chat bubbles, accordion groups |
| control | 8px | buttons, inputs, selects, toasts, nav hover surface, segments |
| item | 6px | list row hover, small icon buttons in context, bar tracks |
| tag | 4px | data chips (card-meta/-extra), food tags, mini thumbnails |
| pill | 999px | count badges, filter chips, quantity badge |
| circle | 50% | FAB, spinners, dots, toggle knob, round chat buttons |

Legacy outliers (20px qty badge, 24px toggle slider, 16px badge with r8, 12px literal in login) → migration list; the toggle keeps its capsule shape via `pill`.

## Elevation & Depth

| Step | Value | Usage |
|---|---|---|
| elevation | `var(--shadow)` | header, card hover, modals, dropdown lists |
| floating | `0 8px 24px rgba(0,0,0,.4)` | popovers, tooltips (floating above content) |
| toast | `0 4px 16px rgba(0,0,0,.3)` | toasts, FAB resting state |

Named special cases remain: lightbox image `0 0 40px .6`, sommelier drawer `4px 0 16px .2` (directional), focus/selection rings via `box-shadow: 0 0 0 1-2px`. The remaining stray values (nav menu `.15`, stock tooltip `.25`, ribbon) get migrated onto the three steps.

## Motion

- **Durations:** 150ms color/text hover - 200ms standard (border, transform, surface) - 250ms layout changes (modal width, panels, `--kb-inset`) - 400ms fade in/out (toasts, images). Running animations: spinner .8-1s linear, chat dots 1.2s, shimmer 1.8s, glow 2s.
- **Easing:** `ease` as default, `linear` only for endless rotation.
- **Rules:** `transition: all` is forbidden (name properties explicitly). `@media (prefers-reduced-motion: reduce)` disables shimmer, glow, scale effects and transitions - mandatory (implemented as a global reduce block).

## Components

### Buttons

| Role | Canonical class | Recipe |
|---|---|---|
| Primary | `.btn-submit` | BG `--accent`, text `--on-accent`, h38, r8, `.95rem/700`, hover BG `--accent2`, `:disabled` opacity .5 |
| Secondary | `.btn-cancel` | BG `--bg`, 1px `--border`, text `--text`, r8, `.9rem/600`, hover border `--accent` + BG `--surface` |
| Danger | `.btn-delete` | BG `--danger-fill`, text `--on-danger`, hover `--danger-fill-hover`, otherwise secondary geometry |
| Icon (header) | 34x34 (mobile 30x30), outlined, r8, icon 1.1rem | hamburger, theme, filter, sommelier sidebar toggle |
| Icon (form) | 38x38, r8 or r6 in image context | reload trigger, image actions |
| FAB | 56px circle, `--accent`/`--on-accent`, shadow toast, hover `--accent2` + scale 1.05, active scale .92 | |
| Text button | no BG, `--gold` or `--muted`, hover tint accent 10% | toast undo, popover buttons |

`.btn-primary`/`.btn-secondary` (adv filter) and `.ai-btn` are **deprecated aliases** - they migrate onto the trio above. Mandatory states everywhere: `:active`, `:disabled`, `:focus-visible`.

### Inputs & Controls

- **Recipe:** BG `--bg`, 1px `--border`, r8, h38, padding `.55rem .75rem`, `.9rem`, `font-family: inherit`. Focus: `border-color: --accent` **plus** `:focus-visible` ring (`0 0 0 2px color-mix(accent 40%)`) - implemented as a global rule. `--surface` as input BG is deprecated (6 spots).
- Technical identifiers (keys, model IDs): additionally `monospace .85rem`.
- Toggle: 44x24 capsule, off `--muted`, on `--accent`; radios/checkboxes native with `accent-color: --accent`; star input 1.5rem `--border`→`--gold`.
- Dropzones (image upload): dashed, hover border `--accent` + tint 5%.
- **Wine photos** (edit and view modal): one large photo, below it a wrapping strip of 56px thumbnails (r4, 2px border, selected in `--accent`), the cover marked with a filled star (`#d4a843` with a dark shadow, since it sits on a photo). In the edit modal a dashed `+` tile of the same size adds photos and disappears at the limit; kind select and cover button (38px) sit between photo and strip. Full-bottle photos are always shown uncropped (`.is-bottle`, `object-fit: contain`), except in the 48px list thumbnail.
- **Bottle crop:** dialog on top of the wine modal (z210, `--overlay`); the photo moves behind a fixed, centered 1:3 frame (2px white, `--overlay-soft` outside), by drag, pinch, wheel, slider or arrow keys, and always covers the frame.

### Modals

- Base: overlay `--overlay` z200, `.modal` on `--surface` with `--radius`, `--shadow`, max-height 90vh; header sticky `1rem 1.25rem/1.1rem/700`; body `1.25rem` gap `.9rem`; footer `0 1.25rem 1.25rem` gap `.75rem`.
- **Width grid:** 360 (confirmations) - 480 (standard: view, settings, name dialog) - 640 (advanced filter, import) - 900 (from min-width 700: wine/view/settings with photo or wide layout). The 560/600 in-between values migrate onto the grid.
- **Mobile:** settings (below 500px), advanced filter, wine, view and import modal (below 600px) go fullscreen (`100dvh`, r0) - the pattern for all complex modals; confirmation modals stay centered.
- Settings modal: top-anchored (10vh), tab bar between header and body, fixed account footer.
- Dialog on top of a modal (name dialog): overlay `--overlay-soft`, z220.

### Dropdowns, Popovers, Tooltips

- **Dropdown list** (theme, model, filter): BG `--surface`, r10, `--shadow`; item `.6rem .8rem`, hover `--bg`, active accent tint 8%; inside the settings modal `position: fixed` z10000. The filter dropdown migrates from `--bg` to `--surface`.
- **Popover** (qty, reload, Vivino ID): BG `--surface`, r10, shadow floating, padding by content (.3-.75rem).
- **Tooltip** (charts): like popover, z500.
- **Clipped text:** every element with `text-overflow: ellipsis` gets its full text as a native `title` while it is actually cut off (`titleClippedText()` in `theme.js`, one delegated `mouseover` listener). New truncated labels need no markup for this; a `title` set in the template is left alone.
- **Info tip** (settings labels): `lucide-info` `.9rem` in `--muted` directly behind the label, text on hover and keyboard/touch focus in a tooltip (`--surface`, 1px border, r10, shadow floating, `.75rem`, max 320px, z500), `position: fixed` and placed by `positionInfoTip()` below the icon, above it when the viewport ends, so the scrolling modal body never clips it. Explanatory texts for a setting go here, not in a hint line below the label.

### Toasts

- One component, bottom-centered (bottom 2rem), BG `--surface`, border, r8, shadow toast, z9999, fade 400ms.
- Variants: **undo** (message + gold text button, 6s) - **error** (`.error`: message in `--danger`, no button, 4s) - **success** (reload toast: BG `--gold`, text `--bg`, 2.5s). Reload and undo toast migrate onto one shared recipe.
- Mobile: toasts move above the tab bar (bottom 2rem + 56px) - migration list.

### Tabs & Navigation

- Header 56px sticky z100; desktop nav `.85rem/500`, active 700 `--text`; below 800px hamburger menu; below 600px bottom tab bar (56px + safe area, icon 1.25rem, active `--accent/700`).
- Content tabs (settings, sommelier sidebar): icon + label `.85rem/600`, active tab text `--text` with accent icon and 2px accent underline, horizontal swipe strip without visible scrollbar. Bottom tab bar active item: text `--text`, icon `--accent`.
- Sommelier page (`/chat`): fixed below the header; sidebar 320px on `--surface` with primary "new chat" button, content tabs (chats, wines) and list rows r8 with accent tint 10% hover / 12% active; chat column and composer max 800px, composer on `--surface` with `--radius` and accent border on focus. Below 768px the sidebar is a drawer (min(320px, 85vw), scrim `--overlay-soft`, local z9/z10) opened from a header icon button.
- Chat change card (wine change proposed by the AI): inside the assistant bubble, title with action icon and wine in bold, changed fields as a two-column list (`.8rem`, label in `--text`, value 600 and as "old → new" for edits - `--muted` fails AA on `--empty`), confirm button primary (delete: danger fill) plus "dismiss" as secondary. After the decision the card is replaced by the result line (success tint, danger tint for deleted or failed). Card and outcome are stored with the chat message and come back when the chat is reopened.

### Chips, Badges, Cards, Tables

- Data chips: BG `--bg`, r4, `.75rem`; count/status badges: pill, `--accent`/`--on-accent`, `.72→.75rem`; quantity badge on cards: dark overlay + blur, fixed light text values (`#ccc`, filled `#d4a843`) since the overlay is dark in every theme, clickable (popover); in list view (no overlay) it uses `--muted`/`--gold`.
- Card: `--surface`, 1px border, `--radius`, hover translateY(-2px) + `--shadow`; `.empty` opacity .5 dashed; ribbon diagonal with `--wine-*`.
- Table: TH `.75rem/600` uppercase `--muted`, row hover accent tint 8%, responsive column hiding (900/700/500).
- Empty state: centered, icon 4rem, logo 96px opacity .5 - one class for all pages.

### Statistics

- **Scope:** every figure counts wines in stock only (`quantity > 0`). Wines at 0 keep their history but stay out of the numbers.
- **Reading order:** tiles (bottles, wines, bottles ready to drink, total value - a tile without data is not rendered), globe, drinking status with "open first", drink window chart, stock history, types and regions, best rated and prices, missing details. The globe is the page's opener right below the tiles. On a phone the tiles form a 2x2 grid.
- **List rows** (`.wine-list-item`, also on the timeline): BG `--bg`, 1px `--border`, r8. The border carries the row, because `--bg` on `--surface` only reaches 1.04-1.18:1 in the 14 sets.
- **Drinking status:** segmented bar h22, r6, 2px gap, segments sized by bottles in the order past `--danger`, last chance `--warning`, in window `--success`, not yet `--muted` (each >= 3:1 on `--surface` and `--bg` in all 14 sets). The legend below repeats every status with its bottle count as text; bottles without a drink window get an outlined dot and stay out of the bar. The status logic is shared with the cellar filter (`drink_window_status()` in `app.py`, `dwStatus()` in `filter-advanced.js`). "Open first" lists the 5 wines whose window ends earliest, with the status dot in the rank slot and the end year on the right.
- **Value:** a figure that rests on optional data names its coverage. The total value tile adds a `.note` line (`.7rem`, `--muted`) "x of y bottles with a price" while bottles without a price exist; the price card repeats it under the average, which is per bottle, not per wine.
- **Stock history:** line of the bottle count over 6 months; below it one diverging column per month on the same x positions, up for added `--success`, down for consumed `--accent` and removed `--muted` (each >= 3:1 on `--surface` in all 14 sets), with `+n` / `-n` as text and a legend. Two KPIs above the chart (`1.5rem/800` value in `--text`, `.8rem` `--muted` label): bottles consumed per month and the supply in months, in years from 24 months. They only show with at least 60 days of history and 3 consumed bottles (`consumption_forecast()`).
- **Missing details:** one native `<details>` row per gap (no price, no drink window, not rated) with label, wine count and a chevron that turns when open (row on `--bg`, 1px `--border`, r8, at least 34px high, accent tint 10% on hover); opened, it lists the affected wines as links into the wine modal. Rows without a gap and a card without rows are not rendered.
- **Drink window chart:** stacked columns by wine type, first column is the current year (accent outline and label), at most 11 columns; later years collapse into one last column labelled `YYYY+`. Every column carries its bottle total as text above the bar (`.7rem/600`), the tooltip only adds the wine names. A window without a start year counts from the current year. Below 600px with more than 5 columns the labels shorten to 2 digits.

## Responsive

Breakpoints (max-width, current = target): **500** phone condensing + fullscreen settings modal - **600** bottom tab bar, FAB offset, 2-column grid, fullscreen complex modals - **700** table trim 2 / min-width 700 wide modals - **768** chat sidebar as overlay - **800** nav collapse - **900** table trim 1. `100dvh` is the target value for fullscreen heights (migrate vh leftovers). JS breakpoints must match the CSS values (600/768).

## Accessibility

- **Contrast:** AA in all 14 sets. The 2026-10-18 token adjustments (gap 2) resolved the computed violations; remaining documented exceptions: in-content accent links in classic/burgundy dark, dessertwein ribbon text at 4.41, `--accent2` as hover text stays retired per colors rule.
- **Focus:** `:focus-visible` ring for all interactive elements (mandatory, implemented globally). `outline: none` without replacement is forbidden. Non-native click targets (div/tr with onclick) must be keyboard-reachable: `button` element or `role` + `tabindex="0"` + Enter/Space (see gap 13).
- **Touch:** minimum target size 34px (header icons 30px on mobile is the documented floor); hover only behind `@media (hover: hover)`.
- **Motion:** respect `prefers-reduced-motion` (see Motion).
- Language: UI in 7 languages (`translations.py`), German by default; the German informal "du" forms are lowercase in the UI.

## Voice & Tone

Concise, functional, friendly - no exclamation-mark density, no marketing fluff. Error texts name the problem and the next step ("Stored - leave empty to keep"). Numbers in Swiss format, currency `CHF 12.50`. All visible strings go through `translations.py` (7 languages) - no hardcoded UI texts in templates/JS.

## Code Snippets

Semantic tokens as implemented in `style.css` (dark base in `:root`, light pairs on `html.light`):

```css
:root {
  --danger: #e74c3c;
  --success: #27ae60;
  --warning: #e67e22;
  --on-accent: #ffffff;
  --on-danger: #ffffff;
  --danger-fill: #c0392b;
  --danger-fill-hover: #a93226;
  --overlay: rgba(0,0,0,.75);
  --overlay-strong: rgba(0,0,0,.92);
  --overlay-soft: rgba(0,0,0,.6);
}
html.light {
  --danger: #c0392b;
  --success: #1e8449;
  --warning: #b45309;
}
```

## Website

The landing page in `docs/` (`index.html`, `404.html`, `site.css`) is served by GitHub Pages from `main` at `https://xenofex7.github.io/ha-wine-tracker/`. It is static, dark only and shares no CSS with the app. Its tokens are the `website` key of the token block and live as custom properties in the `:root` of `site.css`.

### Rules

- **No third-party requests.** Fonts, scripts, styles and images come from `docs/`. No webfonts, no CDN, no analytics, no embeds. The only script is the inline one for the lightbox and the copy button.
- **Tokens instead of literals.** Colors in `site.css` reference a custom property. Alpha steps of `--wine` and `--gold` (glows, button shadows) and the glass navigation are built with `color-mix()` from the token. The two black shadows (`shot`, `lightbox`) are the only literals outside `:root`.
- **No eyebrows.** A section opens with its `h2`, without an uppercase label above it.
- **No icon cards.** Features are text in a grid with divider lines. Inline SVG icons and tinted icon tiles are not used.
- **Buttons are links that lead somewhere.** Nothing is announced with a button-shaped element that is not clickable.
- **Copy:** English, short sentences, no superlatives and no stock phrases ("Everything you need"). Numbers as digits.

### Colors

| Token | Value | Role |
|---|---|---|
| `--bg` | `#110a0c` | page canvas |
| `--bg-raised` | `#1c1215` | install cards, privacy band |
| `--bg-sunken` | `#0b0607` | code block |
| `--line` | white 8% | 1px borders and divider lines |
| `--tint` / `--tint-hover` | white 8% / 12% | secondary button, pills, inline code, copy button |
| `--text` | `#f3eced` | headings and body |
| `--muted` | `#b8a6aa` | secondary text, navigation, lists |
| `--code-text` | `#e7dadd` | code block text |
| `--link` | `#fda4af` | links, hover `--bright` |
| `--bright` / `--on-bright` | `#fff` / `#1c0f13` | primary button surface and its text |
| `--wine` | `#be123c` | glows and button shadows, only through `color-mix()` |
| `--rose`, `--crimson`, `--gold` | `#fb7185`, `#e11d48`, `#f5b14c` | gradient text; `--rose` and `--gold` also color keys and strings in the code block |
| `--overlay-strong` | black 92% | lightbox backdrop |

Contrast (computed 2026-12-05): `--text` 16.8:1 and `--muted` 8.5:1 on `--bg`, `--muted` 7.9:1 on `--bg-raised`, `--link` 10.4:1 on `--bg`, `--on-bright` 18.6:1 on `--bright`, in the code block `--rose` 7.5:1 and `--gold` 10.8:1 on `--bg-sunken`. The gradient text is only used on `h1` and `h2`.

### Typography & Layout

- **Font:** system stack (`-apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, sans-serif`), body `17px/1.6`; code in `ui-monospace`.
- **Headings:** `h1` `clamp(44px, 7vw, 80px)/800`, `h2` `clamp(32px, 4.5vw, 48px)/750`, `h3` `19px/650`, line-height 1.1, letter-spacing `-0.02em`. One `h1` per page; `.gradient` highlights at most one phrase per heading.
- **Sections:** `.section` with max-width 1120px and padding `96px 24px` (`72px 20px` up to 860px). `.section-head` centers `h2` and one sentence at max 680px.
- **Breakpoints:** up to 860px everything stacks into one column and the changelog link leaves the navigation; 861-1040px the feature grid has 2 columns.
- **Motion:** only the primary button lifts by 1px (150ms) and anchors scroll smoothly; both are off under `prefers-reduced-motion`.

### Components

- **Navigation** (`.nav`): sticky glass bar (`--bg` at 80% + 16px blur, 1px `--line` below), brand with the 40px icon on the left, text links in `--muted` on the right.
- **Hero** (`.hero`): centered icon (112px, r26), `h1`, `.lead`, `.actions`, `.meta`, then the main screenshot. Two blurred radial glows from `--wine` and `--gold` sit behind it.
- **Buttons** (`.button`): pill, `14px 26px`, `16px/600`. Primary `--bright` with `--on-bright` text and a wine-colored shadow, secondary `--tint` with 1px `--line`. One primary per button group.
- **Screenshot** (`.shot`): link around a `<picture>` (WebP source, PNG fallback), r18, 1px `--line`, `shot` shadow, max-width 1040px. A click opens the lightbox (`<dialog>`, backdrop `--overlay-strong`); a click on it closes it.
- **Split** (`.split`, `.split.reverse`): text column and screenshot in the ratio 1 : 1.25, 64px gap. Text is `h2`, one paragraph and up to 3 bullet points in `--muted`.
- **Feature grid** (`.features`, `.feature`): 3 columns with a 48px column gap. Every cell is an `h3` plus one paragraph (`15.5px`, `--muted`) below a 1px `--line` divider, padding `28px 0 36px`. No background, no border box, no icon.
- **Privacy band** (`.privacy-band`): one raised block (r28, `--bg-raised`, wine glow from the top edge) with `h2`, one paragraph and `.pill` facts. Every pill states something the app verifiably does or does not do.
- **Install cards** (`.install .card`): the only cards on the page (`--bg-raised`, 1px `--line`, r18, padding 36px), because each one groups steps with an action. Numbered steps in `--muted`.
- **Code block** (`.code`): `--bg-sunken`, r12, header row with file name and copy button, `pre` in `13.5px` with keys in `--rose` and strings in `--gold`.
- **Footer** (`.footer`): 1px `--line` on top, license line on the left, text links on the right, `14px` in `--muted`.
- **404** (`404.html`): navigation, a hero without screenshot (`.not-found`) with icon, `h1`, one sentence and 2 buttons back to the start page and to GitHub, and the footer. All paths are absolute (`/ha-wine-tracker/...`) because GitHub Pages serves the file for any unknown path depth.

### Screenshots

- Taken from the running app in the noir theme, dark mode, English UI, at a 1280x800 viewport with device scale factor 2, which gives 2560x1600 pixels. The widest slot is 1040 CSS pixels, so every screenshot stays above 2x.
- Stored in `docs/assets/` as `YYMMDD_<screen>_screen.webp` plus a `.png` of the same name; `<picture>` serves the WebP. `width` and `height` on the `<img>` match the file.
- Every screenshot has an `alt` text that names what is visible. Screenshots below the hero carry `loading="lazy"`.
- A UI change that is visible in a screenshot means retaking it with the release.

### Metadata

- `index.html` carries title, description, canonical URL, Open Graph and Twitter tags including `og:locale` (`en_US`), `og:image:alt` and `twitter:image:alt`, and a `SoftwareApplication` JSON-LD block. The share image is `assets/og-image.jpg` at 1200x630.
- `sitemap.xml` lists the start page only. `404.html` carries `noindex` and stays out of the sitemap.
- `scripts/deploy.sh` bumps the Docker image tag in `index.html` and `llms.txt` and the `lastmod` in `sitemap.xml` with every release.

## Known Gaps & Migration

Prioritized list - to be worked off the next time the spot is touched, not as a big bang:

1. ~~**Introduce semantic tokens**~~ **Done (2026-10-18):** `:root` block added; ~30 hardcodes migrated to `--danger/--success/--warning/--on-accent/--overlay*`. The `.btn-delete` fill migrated to `--danger-fill`/`--danger-fill-hover` (gap 14).
2. ~~**Contrast fixes**~~ **Done (2026-10-18, ratified):** accent tones of vineyard/champagne/slate/HA dark and vineyard/champagne light adjusted to >= 4.5:1 against white (champagne dark accent2 followed; theme previews synced); light gold values darkened to >= 4.5:1 as text (classic/champagne/vineyard); `--muted` fixed in classic/slate dark and vineyard/champagne light; active tabs show text in `--text` with the accent as underline/icon marker; qty badge uses fixed light text values (`#ccc`/`#d4a843`) on its always-dark overlay, list view keeps tokens; toggle track in HA dark `#767676`; empty stars `--muted` instead of `--border`; dessertwein/empty ribbons use `#333` text (dessertwein lands at 4.41 - documented residual). Remaining: in-content accent links in classic/burgundy dark stay below 4.5 (accepted, navigation affordance).
3. ~~**Button consolidation**~~ **Done (2026-12-03):** `.btn-primary`/`.btn-secondary` (adv filter) and `.ai-btn` folded into `.btn-submit`/`.btn-cancel` (scoped layout overrides only); import cancel button 42px → 38px; the last `white` text colors (`.btn-submit`, ex-`.ai-btn.primary`) moved to `--on-accent`.
4. ~~**Focus-visible**~~ **Done (2026-10-18):** global ring rule plus input ring recipe introduced; all `outline: none` spots retrofitted. Keyboard reachability of non-native targets remains gap 13.
5. ~~**Input unification**~~ **Done (2026-12-03):** the remaining `--surface` inputs (`.vivino-id-input`, `.adv-filter-edit-input`, `.adv-filter-name-input`, `.chat-fullpage-input input`) moved to `--bg`; chat/adv inputs on 38px/.9rem; global `input, select, textarea, button { font-family: inherit }` rule; `login.html` input duplicate removed with the inline style block (gap 11).
6. ~~**prefers-reduced-motion**~~ **Done (2026-10-18):** global reduce block added; 12x `transition: all` and the toggle `.3s` replaced with explicit properties on the motion scale.
7. ~~**Hover policy**~~ **Done (2026-12-03):** the 4 `--accent2` hover text spots now use `--accent`; nav link/menu hover uses the `color-mix(accent 10%)` tint (light-mode alpha overrides dropped); all 72 hover-only rules wrapped in-place in `@media (hover: hover)` (only the star-rating mixed selector stays unwrapped). Remaining alpha hovers (`.filter-option`, chart tooltip, `wine-list-link`, Vivino thumb) belong to gap 18.
8. ~~**Z-index/shadow cleanup**~~ **Done (2026-12-03):** filter dropdown on the dropdown step (z1000) and `--surface`; reload/Vivino popovers z100 → 150; stray shadows mapped (nav menu + FAB hover + chat panel → floating, FAB rest/active + stock tooltip → toast step). Documented exceptions: ribbon micro-shadow, lightbox image glow, chat sidebar directional shadow; local stacking values z5 (sticky modal header), z10 (in-chart tooltip), z301 (lightbox close above its own scrim).
9. ~~**Dead code**~~ **Done (2026-12-03):** `.qty-btn/.qty-controls`, `.step-link`, `.theme-segmented/.theme-seg-btn` and the `a.btn-cancel[href*="logout"]` selector removed; `--text-muted` (stats SVG) → `--muted`, `--bg-soft` (import chip) → `--empty`.
10. ~~**Toast unification**~~ **Done (2026-12-03):** one `.app-toast` recipe (default surface, `.success` gold, `.error` danger text) used by the undo/error toast, `appToast` and the reload toast; `.reload-toast.neutral` dropped; mobile offset `calc(56px + safe-area + 1rem)` above the tab bar.
11. ~~**Page-level special styles**~~ **Done (2026-12-03):** the inline `<style>` blocks of `login.html`, `timeline.html` and `_import_preview_modal.html` moved into `style.css` (px spacings → rem, `100vh` → `100dvh`, dead `var(--x, #hex)` fallbacks dropped).
12. **Not validated:** ~~the landing page (`docs/`)~~ specified in `## Website` (2026-12-05); `design.html` (living styleguide) is not yet rebuilt on the Wine Tracker tokens; the gold glow uses classic gold instead of `--gold` (decision open: per theme or fixed).

Added after the consistency audit of 2026-10-18 (three agents: tokens/scales, components, hardcodes/a11y):

13. ~~**Keyboard reachability**~~ **Done (2026-10-18):** all div/td/tr click targets carry `tabindex="0"` (+ `role="button"` outside tables), activated via a shared Enter/Space handler in `theme.js`; star inputs are visually hidden instead of `display: none` and stars/toggles show a focus ring via sibling selectors. The card image stays without a tab stop (same action as the card body).
14. ~~**Button states**~~ **Done (2026-10-18):** trio has `:disabled` (opacity .5) and `:active` (translateY 1px); `.btn-delete` uses the new `--danger-fill`/`--danger-fill-hover` tokens (hover now darkens, white text >= 4.5:1).
15. ~~**Unify close behavior**~~ **Done (2026-10-18):** one shared implementation in `theme.js` (`closeTopLayer`: one layer per ESC - dropdowns/popovers before lightbox before dialogs before modals - plus a delegated overlay-click handler); the 4 page copies are removed, the name dialog bubbling bug is fixed, and all native `confirm()`/`alert()` calls are replaced with the shared `appConfirm` dialog and `appToast` error toast.
16. ~~**Icon buttons and touch targets**~~ **Done (2026-12-03):** ghost recipe `.icon-btn` introduced (borderless, 34px, 30px mobile, accent-tint hover); `.modal-close` (all 7) and `.search-clear` carry the class plus `aria-label` (new key `search_clear`); `.chat-header-btn`, `.chat-session-delete`, `.chat-image-remove` and the preset edit/delete buttons sized to 34px; `.adv-cond-op/-input` on 38px; `.adv-cond-chip` min-height 34; `.chat-send`/`.chat-upload-btn` on 38 beside the 38px input. `.filter-option` keeps its list-row height (full-width rows, not icon buttons).
17. ~~**Scale rounding**~~ **Done (2026-12-03):** 40 font-size and 60 spacing declarations in `style.css` rounded to the scales (property-restricted: font-size, padding, margin, gap); `.nav-menu-item` 12px 20px → .75rem 1.25rem, 8px → .5rem; chart fill .6s → .4s; `@media (max-width: 420px)` → 500; `100vh` → `100dvh`. Left alone: the two 1.6rem icon sizes (FAB per gap 19, source-option icon), sub-grid 1-6px micro-offsets (below the .25rem step), and negative margins.
18. **Dead hex fallbacks and alpha tints:** ~~fallbacks + alpha hovers + chat code BG~~ **Done (2026-12-03):** all `var(--x, #hex)` fallbacks removed; `.filter-option`, chart tooltip, `wine-list-link` and the Vivino result hover on the standard `color-mix(accent 10%)` tint (light-mode alpha overrides dropped); chat code BG on `--empty`. **Open:** image overlay controls (lightbox close, img actions) need a token (`--overlay-control`, decision open).
19. **Recipe drift, small items:** ~~badges/footer/titles/chips/tooltip/taste-bar/toast-neutral~~ **Done (2026-12-03):** count badges on pill 999px (badge font 10px/.72rem → .65-.7rem); `.modal-footer` base rule (`0 1.25rem 1.25rem`, gap .75rem) with scoped footer overrides; the 3 section-title variants on `.7rem/600/uppercase/.05em/--muted` (table `th` and donut sublabel stay their own roles); import chip on the chip padding `.25rem .7rem`; `.stock-tooltip` radius 10px; `.taste-bar` radius 6px; FAB already 1.6rem; `.reload-toast.neutral` dropped with the toast merge. ~~Fullscreen mobile for the wine/view/import modal~~ **Done (2026-12-04):** all three go fullscreen below 600px (`100dvh`, r0, overlay padding 0); import modal 560 → 640 and wine source step 600 → 640 on the width grid.
20. ~~**Hardcoded UI strings**~~ **Done (2026-12-03):** `login.html` (labels, submit, error text), image action titles (Rotate/Delete), filter button title and the table drink-window icon titles now render from `translations.py`; the German import error strings (backend + `theme.js` fallbacks) moved to translation keys. Key parity across the 7 languages is test-enforced. The JS fallbacks `'Delete photo?'`/`'No conversations yet'` were already keyed (`confirm_delete_photo`/`chat_no_sessions`) and keep their defensive literals.
