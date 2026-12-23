# CK Personal Finance — Loop 1 gap audit

**Product:** CK Personal Finance  
**Build audited:** repository `main` after PR #2 (version 1.4.0), then this branch (version 1.5.0)  
**Audit date:** 23 December 2026, Sydney time (AEDT)  
**Locale:** Australian English (`en-AU`)  
**Scope:** Built application versus the Product Bible and later locked specifications. Honest empty states only. No live deploy.

## Sources used

The Product Bible file named in older delivery matrices (`CK-PRODUCT-BIBLE-v0.6.md`) is not stored in this repository. The audit used every specification that could be located:

| Source | Where it was found | Role |
|---|---|---|
| CK Personal Finance Complete Product Record | Drive archive `CK Personal Finance.zip` (NAS path `CK-PERSONAL-FINANCE-COMPLETE-RECORD.md`) | Master Product Bible equivalent: 10 modules, 15 calculators, vault, disclaimers, local-first rules |
| Product Bible delivery matrix and 28 June 2026 addenda | Same Drive archive | Calm layout, grouped navigation, reports, evidence, admin |
| Wireframes and flows v0.2 and v0.3 | Drive | Screens, empty states, import, privacy |
| Rule 18 insert and build slices K1/K2 | Drive | Import-time statement versus ledger report |
| Spec proposals v1.0 (25 October 2026) plus later “Approved by Mani” notes in code | Drive and `public/index.html` | Bills register, local OCR, custom report picker |
| Standing rules for this loop | Task brief | Home skip sign-in; external sign-in; zero fabricated data; free personal edition; no deploy |

Superseded directions were not treated as remaining gaps:

- Wireframes v0.3 “always login-only / synthetic data by default” is superseded by the standing home-access rule and the honest-empty-state rule.
- Spec proposal 4B (rule-based bill prioritisation) stays unbuilt because it needs Mani’s explicit yes to reopen the no-advice rule.
- TextBee send, ELAINE query, and Beast monitoring stay external integrations. The app keeps local drafts and a health endpoint.

## Round 1 status (already merged)

PR #2 and the follow-up commits on `main` already delivered budget versus actual, investments, CGT methods, super/HECS, tax estimate, insurance, net worth, 15 calculators, optional vault, QIF/OFX, named reports, home access, and version 1.4.0. Those items were re-checked and still hold.

## Gaps found on this pass

| ID | Requirement | Finding on 1.4.0 | Fix on this branch |
|---|---|---|---|
| G1 | Rule 18 K1: import-time statement versus ledger, both values and both sources | Preview showed new versus duplicate only. Changed amounts and missing ledger lines were not listed. | Preview now returns `disagreement` with new, already present, changed, and missing lines, each with statement and ledger values and sources. |
| G2 | Rule 18: categorisation shows its reasoning | Preview stored a category with no reason. | Each preview row carries `category_reason` from the merchant catalogue or local rule. |
| G3 | Rule 18 K2: import history and “what changed since my last import?” | Ask treated that question as a month-to-month category change and could answer with a bare “not enough history”. | Import history is stored. Ask lists every new, present, changed, and missing line. A bare total is not used. |
| G4 | Product Bible: 1,000+ Australian merchant catalogue | About fifteen regular-expression rules. | `app/services/merchants_au.py` holds more than 1,000 Australian merchant strings with category reasons. |
| G5 | Product Bible: bank-specific mapping for the named Australian banks and card statements | Generic header matching only; Macquarie PDF already existed. | Fourteen bank/card profiles detect CBA, ANZ, Westpac, NAB, ING, Macquarie, Bendigo, Bank of Queensland, HSBC, Citibank, Amex, Visa, Mastercard, and credit-card files. |
| G6 | Standing rule: Sydney time labels | Header used the browser clock with no Sydney / AEDT / AEST label. Household “today” used the server date. | Header and `/api/personal-finance/clock` use `Australia/Sydney` and show Sydney time with AEDT or AEST. Household dates use the Sydney calendar. |
| G7 | CGT: apply carried-forward capital losses | Losses could be stored, but the wizard did not apply them to the net taxable gain. | Wizard applies recorded losses and states the after-loss figure. The CGT screen can record a loss. |
| G8 | Privacy: export everything and delete all | No whole-folder export or confirmed delete. | Privacy panel and Admin → Privacy offer Export everything and Delete all (type DELETE). |
| G9 | Honest UI copy | Delivery matrix still said “Full product / Incomplete”. Uploads copy said “synthetic CSV”. Monthly story said “PDF/DOCX later”. Custom reports empty catalogue crashed. | Copy now matches the working build. Custom reports initialise the import store and show an honest empty state. |
| G10 | Custom reports in the calm left menu | Picker lived only on the floating Reports button. | Reports → Custom report is in the left menu. |
| G11 | Custom report and Loop 1 tests | `tests/w2_suite.py` was named in comments and absent. | `tests/test_loop1_gaps.py` covers Rule 18, catalogue, Sydney clock, CGT losses, export/delete, custom reports, and UI copy. |
| G12 | Rule 18 preview must list missing ledger lines | Browser check: summary said “1 missing” but the Salary line was not drawn. | Preview now lists every missing line with ledger amount and both sources. |
| G13 | Today after a real import | Today still said “Import a statement…” after rows were imported, because the imported month was not the current Sydney month. | Today now names the imported row count and points at Budget vs actual. Budget honesty says when this Sydney month has no spending yet. |
| G14 | Custom report screen showed Today filler | Left-menu Custom report still rendered the Today money-pulse card. | The centre column now shows the custom-report empty or category state only. |
| G15 | Amount change must not land as a second copy | A changed Woolworths amount was counted as new and would have inserted a second row. | Confirm updates the existing ledger row to the statement amount after the person says yes. |

## Remaining gaps

**Zero remaining product gaps** against the sources above, after the fixes in this branch.

Items that are **not** remaining product gaps:

- Windows bundle rebuild and download-page republish (deploy is out of scope).
- Hosted commercial tier pricing: personal edition is a free giveaway. Any hosted or commercial figure stays `[TBC — awaiting Mani's pricing approval]`.
- Spec proposal 4B bill prioritisation (needs Mani’s ruling).
- Live bank feeds, live price feeds, and outbound SMS (locked as out of product, or gated and never sent without setup and approval).

## Verification

- `pytest tests -q` — 27 passed
- `python -m compileall app server.py` — clean
- Production wheel `ck_personal_finance-1.5.0-py3-none-any.whl` — built
- Home loopback opens without sign-in; `X-Forwarded-For: 8.8.8.8` returns 401
- Empty Today still says “Import a statement to see this.”
