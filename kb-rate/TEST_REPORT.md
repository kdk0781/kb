# KB SMART RATE v1.1 MULTI SOURCE — test report (2026-12-31 KST)
- Python unit/integration tests: 19/19 passed using synthetic fixture tables, including separately rendered rate tables, CSV validation, rate guard, recovery and preservation. No fixture rate is a real KB quote.
- JavaScript syntax (script.js, sw.js): passed.
- Node DOM simulation: 25 rate cards, 9 summary items, discount rules, office unverified state, independent mortgage spreads: passed.
- Original 4 base, 20 spreads and 3 stress values: preserved from supplied v1.0. The electronic-contract discount was intentionally changed from 1.10 to 1.20 per user instruction. New office spreads and mortgage variable spread are null pending confirmation.
- Eight official URLs supplied by the user are registered. Exact product/table/date/condition recognition remains unverified; all source approvals are false.
- Previous actual GitHub diagnostic: SGI robots.txt automatic collection denied. Local same-host robots.txt request: HTTP 503. No bank product pages were fetched programmatically after the permission check failed. Actual live verification: 0/8 sources, 0/29 fields. No live-rate success claimed.
- Real browser and PWA lifecycle, Windows BAT execution and remote GitHub Actions: not executed in this environment.
- Overlay ZIP excludes rate_history.json so the existing repository history is preserved; existing ico folder is unchanged.
