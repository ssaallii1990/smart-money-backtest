# Review notes: batch vox-exchange-01 (58 rows)

Problems seen on first read, to check in Stage 3 (verify). Nothing in `data/mentions.csv` has been changed; corrections go in at verification.

## Likely name errors (speech-to-text)
- "Stellrad" is probably Stelrad Group.
- "Sarabi Gold" is probably Serabi Gold.
- "Knox" (Dominic Weller) is probably NIOX Group.
- "AroCell" (quote says "Aracore") is Arecor Therapeutics (AREC). CONFIRMED by Gemini check of the video, 2026-12-21.
- "RM Group" is probably RM plc.
- "Greenham" (Laurence Hulse, copper): company unclear. Needs checking.
- "Rent Guarantor": confirm it is listed and the right name.

## Rows that look wrong
- "Harwood Capital" (Nick Mills): the quote says "harris", so this is probably about Hargreaves Services, not Harwood.
- Vodafone, "upside to £30": the price looks wrong. Check it.
- Pebble Group, "US acquisition in podcasting": the trigger may belong to another company.
- Supreme, the Oak Bloke: the quote and valuation look like the Venture Life row. Check it.
- Mitie (OCS bid at ~220p) and Rotork (ABB bid): confirm against RNS with dates.

## Not usable for the backtest (RULES.md)
- Nvidia: not London-listed.
- "Cloud Infrastructure / Software Sector": not a company.
- "Harwood Capital Strategy": a RULE row, not a pick.

## Data quality
- `owns_it` is "yes" on almost every row. The prompt may be defaulting to yes. Spot-check before the qualifying filter relies on it.
- All 10 episodes still have no date.
