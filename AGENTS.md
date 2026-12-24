# The Punjab Index • Release repository

These instructions apply to the `approved-preview` checkout. This repository contains the served site, newsroom code, tests and release verifier. The separate local site builder is outside this checkout.

## Reproduce a release check

Use Python 3.12 and Node.js 24 from the repository root. The offline checks require no accounts, credentials or paid services.

```sh
python -B -m unittest discover -s desk -p "test_*.py"
python -B -m unittest discover -s tests -v
node desk/test_edge.mjs
python -B verify_release.py
python -B -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open http://127.0.0.1:8000/ after starting the server. The static preview serves the committed bulletin. Cloudflare alarms and the live feed endpoint run separately.

## Editing and testing

- Match English and Punjabi page IDs, dates, numeric values, units, source links and attribution. Keep historical election winners distinct from later Assembly directory entries.
- When changing the atlas or election pages, check seat 103 in both languages. On the 2022 majority chart, check that excluding NOTA changes only seat 53 and leaves the winner unchanged.
- Use synthetic fixtures for newsroom changes. Keep distinct bylines, conflicting figures, corrections, publication holds and withdrawal behaviour covered by tests.
- After changing shared publication rules, compare the Python and Worker versions. Review generated changes to `desk/edge-rules.json` before committing.
- Keep `release.json`, `indexable.json` and the sitemap consistent with the files in `dist/`. Investigate a failed check before updating any inventory.
- Keep credentials, private editorial material, local chat logs, account exports and restricted data out of the repository. Do not post private leads to public issues.
- Keep the repository-visibility check in the newsroom workflow. Do not trigger publication, change visibility or deploy as part of testing.
