# CK Personal Finance — Loop 3 UX audit

**Product:** CK Personal Finance 1.5.0  
**Audit date:** 24 December 2026, Sydney time (AEDT)  
**Method:** Live local server at `http://127.0.0.1:5002` and headless browser checks at 1440×900, 1366×768, 1280×800 and 390×844.  
**Locale:** Australian English  

This audit is the Loop 3 standing check before handover. It looks at calm feel, header, menus, plain language, the right-hand panel, contact and feedback, empty states, laptop and mobile fit, the first-visit cue, and live clicks.

## Findings on the 1.5.0 screen

| ID | Checklist | Issue found | Evidence |
|---|---|---|---|
| L3-01 | 1 Calm | Today repeats the word Today three times, shows four zero metric tiles, and the money note appends reminder and evidence counts. The first screen feels busy. | `loop3-1440.png` |
| L3-02 | 2 Header | Date reads `24 Dec`, not `ddmmyy`. Location `Sydney` is missing. Weather is replaced by `Status: local database connected`. | Header on every Loop 3 screenshot |
| L3-03 | 2 Header | At 1280×800 the quote wraps and Admin drops to a second segment row. At 390×844 the quote, seal and left menu are hidden. | `loop3-1280.png`, `loop3-390.png` |
| L3-04 | 3 Menus | The default left menu is a flat Start here list, not grouped collapsible customer features. Admin sits in the main segment row. | Left nav on `loop3-1440.png` |
| L3-05 | 4 Plain language | No `?` hover tips. Copy uses “evidence chunks”, “quiet risks”, “source freshness”. Explain this dumps raw keys such as `cash_now` and `buffer_target`. | `loop3-x-explain-this.png` |
| L3-06 | 5 Right panel | The helper repeats the middle title and intro. It does not add a distinct next step. | Right rail on `loop3-1440.png` |
| L3-07 | 6 Contact and IP | No contact control, no feedback form, and no Patent Pending mark. | Full page scan |
| L3-08 | 7 Empty and error | Zero tiles have no plain next action. Readiness shows raw keys. Runtime error text is technical. | `loop3-x-readiness.png` |
| L3-09 | 8 Fit | Laptop 1366 and 1280 keep three columns but the header and floating buttons crowd the helper. Mobile hides required header items and the Start here menu. | `loop3-1366.png`, `loop3-1280.png`, `loop3-390.png` |
| L3-10 | 9 Start here | “Start here” is only a label. There is no dismissible first step that says what to click. | Left nav |
| L3-11 | 10 Clicks | Collapsible More screens works. There are no `?` tips or contact/feedback controls to click. | Live click pass |

## Fix plan

1. Rebuild the header as AMTL logo → product logo → quote → Sydney, time, `ddmmyy`, honest weather unavailable → seal.
2. Make the default menu grouped and collapsible around customer jobs: Today, Import, Money, Plan, Ask, Reports. Keep Admin behind More.
3. Add page purpose, explain-like-I'm-10 copy, and `?` tips.
4. Make the right panel add a next action and a plain explanation, without repeating the middle heading.
5. Add a local contact and feedback panel that never sends, plus Patent Pending.
6. Replace zero tiles and technical errors with plain English and one next action.
7. Keep the header and three-panel layout usable at 1366, 1280 and 390.
8. Add one dismissible Start here cue: Import a bank file.
9. Re-check every toggle, tip, form and link.

## Follow-up after the live audit pass

A later live pass found leftover issues on the same build: repeated Today labels, the old Today intro, honesty jargon, an empty `?` circle, raw keys on some report screens, Privacy hard to find, Open Import leaving the cue open, empty feedback causing a console 400, and mobile Today sitting below a long menu.

Those items were fixed and re-checked on 24 December 2026, Sydney time (AEDT).

## Status after fixes

| ID | Result |
|---|---|
| L3-01 | Fixed. Today shows one page title. The old intro is gone. Empty counts stay quiet. |
| L3-02 | Fixed. Header order is Sydney, Sydney time with AEDT/AEST, `ddmmyy`, then honest weather unavailable. |
| L3-03 | Fixed. Header items stay visible at 1366×768, 1280×800 and 390×844. |
| L3-04 | Fixed. Default menu is grouped and collapsible. Privacy is in Start. Admin stays in More screens. |
| L3-05 | Fixed. The `?` is visible, opens on click or tap, and report screens use plain sentences. |
| L3-06 | Fixed. Right panel explains how to use the page and the next step. |
| L3-07 | Fixed. Contact and feedback stay on this computer. Empty save asks for a note without a failed request. Patent Pending stays on the seal and contact panel. |
| L3-08 | Fixed. Empty and readiness copy is plain English with one next action. |
| L3-09 | Fixed. Laptop layouts keep the helper readable. Mobile shows Menu, Start here, and Today on the first screen. |
| L3-10 | Fixed. Dismissible Start here cue points to Import. Open Import closes the cue. |
| L3-11 | Fixed. Live clicks covered Start here, Import, `?` tip, Contact save, Privacy, Monthly money story, Explain this, and Budget vs actual. |

Remaining Loop 3 issues: **zero**.

Automated tests: 29 passed.
