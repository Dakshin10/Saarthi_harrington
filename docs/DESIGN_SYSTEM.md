# Saarthi Design System

The single source of truth for Flutter (`mobile/lib/core/design_tokens.dart`) and the Kotlin overlay
(`overlay/SaarthiTokens.kt`). A unit test on each side asserts that both copies hold the same values
(`test/design_tokens_test.dart`, `SaarthiTokensTest.kt`). Target reference: `docs/design/target_ui.png`.

## Principles
1. **One primary action per screen.** It sits in the bottom two-thirds (thumb zone), is ≥ 56dp tall, and is the only filled terracotta button on screen.
2. **Values over labels.** The task and the instruction are large; chrome is quiet.
3. **Warm and calm.** Blush-cream background, deep red-brown ink, amber only for "look here".
4. **Colour is never the only signal.** Every status pairs colour with an icon and text.
5. **Respect the system.** Font scale, display size, dark mode and remove-animations are always honoured.

## Colour tokens (light / dark)

| Token | Light | Dark | Use |
|---|---|---|---|
| `bg` | `#FAF1EB` warm blush cream | `#1E1611` | Screen background (60%) |
| `surface` | `#FFFAF6` | `#2A201A` | Cards |
| `card` | `#FBE8DC` soft peach | `#33271F` | Tonal cards, tertiary buttons |
| `ink` | `#4A1B10` | `#F7EDE4` | Headings, body |
| `inkMuted` | `#6B473B` | `#CDBBAE` | Secondary text |
| `primary` | `#B04E26` terracotta | `#F0B27A` | Primary buttons, selected states (30%) |
| `onPrimary` | `#FFFFFF` | `#2B1B10` | Text/icons on primary |
| `accent` | `#F2A356` amber glow | `#F6B651` | Highlight ring, glow, focus (10%) — never text on cream |
| `accentInk` | `#96441C` | `#F6B651` | Amber-family text/icons on light surfaces |
| `success` | `#3F6429` | `#7FD39A` | Ready chip, completed ticks |
| `successBg` | `#E9EDD9` | `#1F3A28` | Ready chip background |
| `danger` | `#A82A17` | `#FF9C8C` | Stop, errors (rare) |
| `outline` | `#99776A` | `#A08878` | Outlined controls, ≥ 3:1 on `bg` |
| `divider` | `#F2DFD4` | `#3E3129` | Decorative only (never a control boundary) |

**Contrast contract** (enforced by `design_tokens_test.dart` / `SaarthiTokensTest.kt` in both modes):

| Pair | Min |
|---|---|
| ink/bg, ink/surface, ink/card, inkMuted/bg, inkMuted/surface, inkMuted/card | 4.5 |
| onPrimary/primary, primary/bg, primary/surface, accentInk/bg, accentInk/card | 4.5 |
| success/successBg, success/bg, danger/bg | 4.5 |
| outline/bg, outline/surface (control boundary), accent/scrim-dimmed underlying | 3.0 |

## Typography
- Families: **Noto Sans** (Latin), **Noto Sans Tamil**, **Noto Sans Devanagari** — bundled, OFL-1.1 (U3).
  Script fallback order: Latin → Tamil → Devanagari, the same in Flutter (`fontFamilyFallback`) and Kotlin (`Typeface` chain).
- At most 4 sizes and 2 weights (400 regular, 700 bold). All sizes are in sp and scale with the system font scale; no clamping below 1.0.

| Role | Size | Weight | Line height |
|---|---|---|---|
| `display` (task text, headline) | 28 | 700 | 1.25 |
| `title` (screen title, button label) | 22 | 700 | 1.3 |
| `body` | 18 | 400 | 1.45 |
| `label` (chips, hints, nav labels) | 18 | 400 / 700 | 1.3 |

Body is never below 18sp. Captions use `label`.

## Spacing, shape, elevation (4/8-pt grid)
- Spacing: `xs 4 · sm 8 · md 12 · lg 16 · xl 24 · xxl 32 · xxxl 48`. Page padding `lg`; gap between groups `xl`.
- Radius: `chip 999 · control 16 · card 24 · sheet 28`.
- Shadow: one soft terracotta shadow, from `core/saarthi_glass.dart`. No pure-black shadows.
- Targets: every interactive element ≥ **48×48dp**; primary buttons ≥ **56dp** tall.

## Surfaces
One set for the whole app and for the windows over other apps. Flutter: `core/saarthi_glass.dart`. Kotlin: `overlay/GlassSurfaces.kt`. Change both together.

| Surface | Look | Use |
|---|---|---|
| Backdrop | Cream-to-blush gradient (`SaarthiScaffold`) | Behind every page |
| Pane | Near-white gradient, light edge, soft shadow | Cards, pills, round icon buttons, the guide card |
| Sheet | Warm gradient with light spilling out around it | Cards that ask or work: the confirm card, the panel over other apps |
| Button | Terracotta gradient, fully rounded | The one main action. The second button is light with a thin outline |

## The flower
The flower is Saarthi's face. Flutter: `SaarthiBloom` in `core/saarthi_flower.dart`. Kotlin: `SaarthiFlowerView` and `FlowerArt`. Change both together.

| State | What moves |
|---|---|
| Idle | Floats slowly, then rests |
| Listening | Crescents on both sides follow the voice |
| Thinking | Thin rings spread outwards while the flower turns |
| Asking | Petals open above it, with a warm glow |
| Completed | Sparkles |

With reduce-motion on, each state is drawn still.

## Action Mode over other apps
- **Pill**: flower, "Saarthi" and the current step. From the second step it opens into the **panel**: checklist, status line, round Stop button.
- Touches go through the pill and the panel. They move to the other end of the screen before a tap that would land under them.
- **Stop** is red, in its own window, and there for the whole run.
- **Confirm card**: short title, who it goes to, the whole message, "No" and "Yes". The pencil ends the run and asks again with the new message; nothing is sent meanwhile.
- The microphone is closed during a run, so the status line never says "Listening".

## Motion
- Durations: `fast 150ms`, `base 250ms`, `slow 400ms`; pulse 1200ms.
- With reduce-motion (Flutter `MediaQuery.disableAnimations`; Android animator scale 0 or remove-animations): no pulse, no flight, no confetti; state changes are instant cross-fades ≤ 150ms.

## Overlay tokens (configurable, `OverlayTokens`)

| Token | Default | Notes |
|---|---|---|
| `scrimOpacity` | 0.45 | Black. Clamped 0–0.6 so the target app stays readable (and below the 0.8 obscuring limit — see OVERLAY_ARCHITECTURE). |
| `ringThicknessDp` | 4 | Amber stroke, plus a 2dp ink outline for light backgrounds |
| `ringCornerRadiusDp` | 12 | Follows the target's shape when it is circular |
| `spotlightPaddingDp` | 8 | Cut-out grows by this on each side, never into another control |
| `ringGlowBlurDp` | 12 | Glow alpha 0.35; off under reduce-motion (static ring) |
| `calloutMaxWords` | 12 | Enforced by `CalloutText` |
| `idleOfferMs` | 15000 | U11 idle offer |
| `shadow` | as above | Callout card shadow |

## Components
- **Primary button**: terracotta gradient, at least 56dp, fully rounded, optional leading icon, label `title`.
- **Secondary button**: outlined, `outline` border 1.5dp, `primary` text, 56dp.
- **Tertiary button**: `card` fill, `primary` text, 56dp.
- **Status chip**: icon + text; ready = `success` on `successBg`.
- **Language chip**: current native name + chevron → opens the picker grid.
- **Home screen**: name and Settings, language and status pills, greeting, microphone, type box, Guide | Action switch (action build only), Medicines and Family, then the village scene. Every gap is equal: spare height is shared out between the groups, with a minimum of 12; a short screen scrolls. The name and greeting use the phone's serif font.
- **Bottom nav**: Home, Learn, History, Settings; icon + label; selected = `primary` + bold label (not colour only).
- **Step pill**: "Step n" or "Step n of N" (only with a reliable total) + progress dots (only with a total) + Pause.
- **Callout**: speaker icon + ≤ 12 words, `surface` card, `display`-weight text at `title` size.
