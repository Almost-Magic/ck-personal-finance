# CK Personal Finance — User Guide

**Version 1.5.0**  
**Almost Magic Tech Lab Pty Ltd**  
**Updated:** 24 December 2026, Sydney time (AEDT)  
**Language:** Australian English

This guide is for the person using the free personal edition on their own computer.

## Start here

1. Open the app. On this computer or your home network it does not ask for sign-in.
2. If you open it from outside the home network, sign in with the username and password set on that copy.
3. Look at Today. If you have not imported a statement, the screen says so. That is normal.

The header shows the Sydney date, the day, and Sydney time with AEDT or AEST.

## Bring in a statement

1. Choose **Import**.
2. Pick an existing account, or type a new account name.
3. Choose a CSV, PDF, OFX, QFX or QIF file from your bank.
4. Choose **Preview import**.
5. Read every line. The preview shows:
   - new rows
   - rows already in the ledger
   - amounts that changed, with both figures
   - ledger lines missing from this statement
   - the category and why it was chosen
6. Change a category if the guess is wrong.
7. Confirm only when the preview looks right.

Nothing is written until you confirm. You can undo the last import.

Supported statement sources include CBA, ANZ, Westpac, NAB, ING, Macquarie, Bendigo, Bank of Queensland, HSBC, Citibank, and card exports, plus a generic CSV with date, description and amount columns.

## Today, budget and goals

- **Today** shows one useful next step from your imported rows.
- **Budget vs actual** compares the budget you set with imported spending for the Sydney month. If this month has no imported spending yet, the screen says so.
- **Goals** show progress in plain words, and the extra amount needed to get back on track.
- **Safe-to-spend** stays empty until a statement is imported.

## Planning screens

- **Investments** records lots and the prices you type. There is no live price feed.
- **CGT** compares FIFO, LIFO and specific identification, applies the 50% discount when a lot was held more than 12 months, and can apply carried-forward losses. This is an estimate, not tax advice.
- **Super and HECS** use the balances and fees you enter.
- **Tax estimate** includes franking credits and Medicare levy. Confirm with a registered tax agent before lodging.
- **Insurance** tracks policies, renewals and cover gaps you record.
- **Net worth** adds the assets and liabilities on this computer. Save a snapshot when you want a history point.
- **Debt** shows avalanche and snowball order. The app does not make a payment.

## Tools

- **Calculators:** fifteen session-only tools. Results are not stored.
- **Vault:** optional AES-256-GCM encryption with Argon2id. If the password is forgotten, the vault cannot be recovered.
- **Session-only mode:** changes made while it is on are discarded when the app stops.
- **Bills:** a local register of what is due. The app does not pay bills.
- **Custom report:** pick a grouping, measures and filters. Every total opens to its transactions.

## Ask

Ask a question about your imported rows. If a local Ollama model is installed, Ask can use it on this computer. If it is not installed, Ask still answers from the local records. Ask "What changed since my last import?" to see every new, present, changed and missing line.

## Privacy

Your records stay in the local data folder.

- **Export everything** downloads a zip of that folder.
- **Delete all local records** asks you to type DELETE. This cannot be undone.
- Hide amounts or account names from the Privacy panel if someone else can see the screen.

The app does not connect to your bank and does not send your figures to AMTL.

## What this app is not

It is not financial, tax, legal or investment advice. Figures are only as good as the files and numbers you enter. Speak to a licensed adviser, accountant or tax agent before you act.

The personal edition is free. Hosted or commercial pricing is [TBC — awaiting Mani's pricing approval].

*CK Personal Finance user guide*
