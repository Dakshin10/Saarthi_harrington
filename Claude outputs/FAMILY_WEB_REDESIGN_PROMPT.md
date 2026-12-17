# Coding prompt: Family website redesign (calm home, five nav items)

You are working in `family-web/` (Next.js 16.4, React 19.3, Tailwind 4.3, lucide-react, vitest).
Read `family-web/AGENTS.md` first: this Next.js version has breaking changes, so check
`node_modules/next/dist/docs/` before using any Next API you are unsure of.

## Goal

Make the family website look like the reference screenshot: one calm home page that answers
"is everyone okay?" in five seconds, a short sidebar, and an "Ask" bar at the bottom.
Remove pages that repeat each other. Keep every safety and privacy rule that exists today.

The reference design comes from Maga (github.com/SiddarthAA/maga, MIT License). Several files
already say "Adapted from Maga". Keep those attribution lines, and add the same line to any new
file that copies Maga's layout. **The product name stays "Saarthi".** Never show "Maga" in the UI.

## Fixed rules (do not change)

- Family members see **derived summaries only**: no messages, transcripts or screens
  (`lib/types.ts` header). Do not add any field the backend does not already send.
- Status words stay deterministic and template-based (`lib/status.ts` `dayStatus`). No LLM text
  in status lines.
- A lesson is never sent from typed text without the "Send lesson" tap (`components/dock/chat-dock.tsx`).
- Keep the footer line: "Saarthi guides; your parent does every tap. You see summaries only,
  never messages or screens." It moves to Settings and the sidebar bottom in small text.
- All existing `lib/*.test.ts` keep passing. Do not change the API proxy (`lib/proxy.ts`, `app/api/[...path]/route.ts`).
- No new npm dependencies. No web fonts from a CDN. Use the system serif stack already in `globals.css`.
- Accessibility: keyboard reachable, visible focus, `aria-label` on rings and icon-only buttons,
  `prefers-reduced-motion` honoured. Text contrast at least 4.5:1.

## What the screenshot shows (build exactly this structure)

1. **Sidebar (≈200 px, white, thin right border).**
   - Logo: "Saarthi" in italic serif, with "for family" in small muted text.
   - `Home`.
   - One row per linked parent (`useParents().parents`). Each has a **status dot** on the right:
     green = `ok`, amber = `check`, red = `alert` (from `dayStatus`). Clicking opens `/parent/[id]`.
   - Gap, then `Memory` and `Settings`. Nothing else.
   - Mobile: the same items in the existing slide-in menu.
2. **Top-right date**: "Sunday, 22 November" in small muted text (India time).
3. **Greeting**: large italic serif, "Good afternoon, {caregiverName}." (keep `greeting()`).
4. **One summary line** under the greeting, coloured by the worst status:
   "Appa has one thing to check. Amma is doing well." It is built only from each parent's
   `dayStatus`: alert parents first, then check, then ok. Amber text when any parent is `check`, red when any is `alert`,
   muted green when all are `ok`. Add `familyLine(lines)` to `lib/status.ts` with tests.
5. **Parent cards, two per row (one per row on mobile).** Soft tinted background (very light
   green when `ok`, very light amber when `check`, very light red when `alert`), 24 px radius,
   1 px border, no heavy shadow. Each card holds:
   - A **single progress ring** with "taken/total" in the centre (e.g. `2/3`). Replace the nested
     rings in `MedRings` with one ring for the card (keep nested rings on the parent page).
     Ring colour follows status.
   - Name in serif, `↗` arrow top-right (whole card links to `/parent/[id]`).
   - Status dot plus short status text ("Doing well" / "One thing to check" / "Needs you now"),
     and for check/alert the `sub` line in small text ("He hasn't marked his 8:00 AM Telmisartan as taken yet").
   - The brief (`brief.summary`), max 3 lines, muted.
   - The **day path** (`DayPath compact`), restyled as a thin green line lit up to now, with
     small round icon marks. Keep the existing marks and tooltips.
   - The **two latest events today**: time on the left, words (`eventWords`), a small tag on the right.
   - The first nudge as a pill: "**Saarthi noticed** Appa missed or took Aspirin late twice this week."
6. **"Today across the family"**: serif heading, then one merged list of today's events from all
   parents, newest first, max 8 rows, "Show all" link to the parent page. Each row: time,
   small icon, "**Amma:** {eventWords}", tag on the right. Rows divided by thin lines, no cards.
   Add `familyTimeline(perParent, now)` to `lib/timeline.ts` with tests (merge, sort, today only, limit).
7. **Ask bar**: a pill input fixed at the bottom centre, "Ask Saarthi anything…", sparkle icon on
   the left, round send button on the right. It replaces the current floating dock button. It opens
   the existing dock panel with the typed text (keep `lib/dock.ts` routing and the "Send lesson" tap).

### Tags (from event kind only; no new event kinds)

| Tag | Kinds |
|---|---|
| Health | `dose_taken`, `dose_snoozed`, `missed_dose`, `red_flag` |
| Safety | `scam_flagged`, `scam_high` |
| Lesson | `task_*`, `skill_learned` |
| Phone | `read_done`, `pairing_connected`, `consent_changed`, anything else |

Put the mapping in `lib/timeline.ts` (`eventTag(kind)`), tested. Saarthi does not send media
events ("Played … on YouTube"), so there is no Media tag. Do not invent one.

## Remove or merge (fewer pages, same features)

The sidebar today has 12 links. Fold them as below. Old URLs must keep working: make each removed
route a small client page that redirects (`router.replace`) to its new home, so shared links,
the phone and old bookmarks do not break.

| Today | New home |
|---|---|
| `/today` | redirect to `/parent/[current]` |
| `/medicines` | section "Medicines" on `/parent/[id]` (list, add medicine, remind now) |
| `/alerts`, `/history` | section "Everything that happened" on `/parent/[id]` (filters + "Show older", from the History page) |
| `/letters` | collapsed "This week" section on `/parent/[id]` |
| `/lessons`, `/lessons/packs` | section "Teach {name}" on `/parent/[id]` (send lesson + packs) |
| `/ask` | the bottom Ask bar (redirect to `/`) |
| `/remembers` | a tab "What Saarthi keeps" inside `/memory` |
| `/pair` | keep the route; link it from Settings ("Link another parent") and from the empty home state |

**Parent page (`/parent/[id]`) order:** header (name, big nested rings, status line) → Today path →
Medicines → Saarthi noticed → Everything that happened → Teach → This week. Put sections behind
anchors (`#medicines`, `#history`, `#teach`) so the redirects can land on the right one.

Delete code only when nothing imports it any more. Move page bodies into components under
`components/parent/` instead of copying them. Keep each file under 300 lines.

## Visual style

Update `globals.css` `@theme`. Keep the token names so old classes still work; change values:

- Page background: near-white `#fbfbf8`. Card background: `#ffffff`.
- Primary accent: sage green (`--color-sage: #5d9447`, `--color-sage-soft: #eef5e8`).
- Warning: amber (`--color-warn: #d98a1c`, `--color-warn-soft: #fdf3e3`).
- Alert: `--color-bad: #c0392b`, `--color-bad-soft: #fbe9e6`.
- Text: charcoal `#26241f`; muted `#7a756b`; lines `#ebe8e1`.
- Terracotta stays only for focus outlines and the logo, not for big surfaces.
- Headings: italic serif (`font-display italic`), normal weight. Body text: 15 px, sans.
- Spacing: content max-width 760 px centred (the screenshot keeps the middle column narrow),
  32 px between blocks, cards 24 px padding.
- Motion: card hover lifts 2 px; the day path draw animation stays; all off under reduced motion.

## Tests

- `lib/status.test.ts`: `familyLine` for all-ok, one check, one alert, three parents, no parents.
- `lib/timeline.test.ts`: `familyTimeline` and `eventTag`.
- A test that every removed route still exists as a redirect page (scan `app/` for the paths above).
- A test that `NAV` in `components/shell.tsx` has exactly Home, Memory and Settings, plus one entry per parent.

## Verify

From `family-web/`:
```
npm run typecheck
npm run lint
npm test
npm run build
```
Then `npm run dev`, open http://localhost:3000 with two paired parents (or the existing test
fixtures) and check:
1. Home matches the screenshot layout at 1280 px wide and stacks cleanly at 390 px.
2. The sidebar dots match each card's status.
3. Every old URL in the table redirects to the right place.
4. The Ask bar opens the dock, and a lesson still needs the "Send lesson" tap.
5. Keyboard only: you can reach every card, the Ask bar and every nav item.

Save before/after screenshots to `docs/evals/family_web_redesign_<date>/`.

## Done when

- The sidebar has Home, one row per parent, Memory and Settings, and nothing else.
- Home shows the greeting, summary line, parent cards, "Today across the family" and the Ask bar.
- Nothing a family member could do before is lost: every old page is reachable from its new place.
- All commands above pass.
- Report: files changed, routes removed or redirected, components moved, and anything left `DONE-UNVERIFIED`.

## Do not

- Do not show "Maga" or the reference screenshot's names or data.
- Do not add new backend calls or event kinds, and do not show raw event params.
- Do not remove the privacy footer line or the "Send lesson" confirmation.
- Do not add a CSS or UI library.
