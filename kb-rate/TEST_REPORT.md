# Test report (2026-12-31 KST)
- Python unit/integration: 13/13 passed on synthetic fixture tables (not actual KB rates).
- Node syntax: script.js and sw.js passed.
- Node DOM simulation with original values: 21 rate cards, 9 summary items, first rate 4.96%, original formula, and manual status passed.
- Original CSS/manifest (4 files) byte-identical; original 29 values byte-identical.
- Live check-api: blocked; 0/4 products and 0/24 fields. mort/hf/hug have no confirmed URL; SGI candidate robots.txt returned 503.
- Real browser rendering / PWA lifecycle: not tested; local Chromium binary unavailable.
- GitHub Actions and actual repository deployment: not executed. Installation ZIP only; user must merge it and validate sources before enabling automatic writes.
