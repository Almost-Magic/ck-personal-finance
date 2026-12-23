# CK Personal Finance — Sales Training Playbook

**Almost Magic Tech Lab Pty Ltd**  
**Edition:** Personal giveaway, version 1.5.0  
**Prepared:** 24 December 2026, Sydney time (AEDT)  
**Locale:** Australian English  
**Audience:** Internal sales conversations and partner briefings  
**Classification:** Enablement copy. Not a public price list.

## 1. What you are offering

CK Personal Finance is a calm, private money cockpit for individuals and families. It runs on the person's own computer. Bank statements arrive as files the person chooses. Nothing is uploaded to AMTL. There is no bank feed, no cloud sync, and no requirement to create an account.

The personal edition is a **free giveaway**. Do not invent a price, a discount, or a paid tier.

Any hosted or commercial tier is **[TBC — awaiting Mani's pricing approval]**. Do not quote a figure, a seat price, or a partner margin until that approval is written into the Product Bible.

## 2. Who it is for

- An Australian household that wants to see where money went without sending statements to a cloud app.
- A person who already exports CSV, OFX, QFX, QIF or a text PDF from CBA, ANZ, Westpac, NAB, ING, Macquarie, Bendigo, Bank of Queensland, HSBC, Citibank, or a card statement.
- Someone who wants budget, goals, super, HECS, CGT and tax estimates labelled as estimates, with a registered adviser still in the loop.

It is **not** Genie. Genie is business finance: BAS, GST, invoicing. CK Personal Finance is household money only.

## 3. The promise, in plain words

1. Your records stay on your computer.
2. From home, this computer, or a private home network, the app opens without sign-in.
3. If the same copy is reached from outside the home network, it asks for sign-in.
4. Empty screens stay empty. The app does not invent customers, balances, or sample spending and present them as yours.
5. Tax, CGT, super and investment screens say they are estimates, not advice.

## 4. The story to tell

Open on Today. If nothing has been imported, the screen says so and points at Import. That honesty is the product.

Then walk the killer flow:

1. Import a statement.
2. Preview every line. New, already present, changed amounts, and missing ledger lines are shown with both values and both sources.
3. Confirm only after the person says yes.
4. Budget versus actual, goals, and safe-to-spend fill from those imported rows.

One insight at a time. No shame language. Progress is framed as "you are part-way there", not as a scolding.

## 5. What to demonstrate

| Moment | Show | Say |
|---|---|---|
| First open | Today, empty | "It starts empty. Import a statement to see this." |
| Import preview | Rule 18 disagreement | "Nothing lands until you confirm. Changed amounts show both figures." |
| Budget | Variance and forecast line | "This is the pace for the rest of the month, not a telling-off." |
| Calculators | One of the 15 | "Session only. Nothing is stored." |
| Tax / CGT / super | Disclaimer on the screen | "Estimate only. Confirm with a registered tax agent or adviser." |
| Privacy | Export everything / Delete all | "You can take the folder with you, or wipe it." |
| Access | Home versus outside | "Home opens. Outside the home network asks for sign-in." |

## 6. Questions you will hear

**Does it connect to my bank?**  
No. You export a file and import it.

**Is my data in the cloud?**  
No. Records stay in the local data folder.

**Is this financial advice?**  
No. It is record-keeping and planning. Speak to a licensed adviser, accountant or tax agent before acting.

**What does it cost?**  
The personal edition is free. Hosted or commercial pricing is [TBC — awaiting Mani's pricing approval].

**Can I use it for the business?**  
Use Genie for the business. Use CK Personal Finance for the household.

**What if I forget the vault password?**  
The vault cannot be recovered. That is deliberate.

## 7. What you must not say

- Do not say the app is hosted, unless Mani has approved a hosted offer in writing.
- Do not quote a hosted or commercial price.
- Do not claim live bank feeds, live share prices, or automatic SMS.
- Do not claim the Windows download page has already been updated to 1.5.0. This repository change does not deploy.
- Do not show fabricated household figures as if they were a customer's real money.
- Do not send email or messages from a demo.

## 8. Close

Leave the person with three facts: free personal edition, local records, honest empty screens. Offer the download path Mani has already published. Do not promise a rebuild or a new public zip until Mani asks for that deploy.

## 9. Proof points from this build

- Version 1.5.0 on `/api/health`.
- Home loopback opens; an outside address is asked to sign in.
- Import accepts CSV, PDF, OFX, QFX and QIF.
- Merchant catalogue holds more than 1,000 Australian merchant strings.
- Rule 18 preview lists new, already present, changed, and missing lines.
- Fifteen session-only calculators.
- Optional AES-256-GCM vault with Argon2id.

*CK Personal Finance sales training playbook — Almost Magic Tech Lab*
