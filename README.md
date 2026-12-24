# The Punjab Index

*Roots. Realities. Revelations.*

[Open in English](https://the-punjab-index.cg1.workers.dev/en/) · [ਪੰਜਾਬੀ](https://the-punjab-index.cg1.workers.dev/pa/) · [Political atlas](https://the-punjab-index.cg1.workers.dev/en/atlas)

The Punjab Index brings election results, public finance, local reporting and historical records together in English and Punjabi. A reader can start with a statewide claim, find their own constituency and check the figures behind it.

## Try two questions

1. **How many winners received more than half the vote in 2022?** Open the [majority chart](https://the-punjab-index.cg1.workers.dev/en/opinion-punjab-majority) and select **Exclude NOTA**. The count changes from 28 to 29 across 117 seats. Only seat 53, S.A.S. Nagar, crosses 50%. The winner still has 77,134 votes. Removing 1,192 NOTA votes from the denominator changes the share from 49.70% to 50.09%.
2. **Who won in Barnala, and what does the later Assembly directory show?** Find seat 103 on the atlas. Compare its [English](https://the-punjab-index.cg1.workers.dev/en/ac-103) and [Punjabi](https://the-punjab-index.cg1.workers.dev/pa/ac-103) records. Check the dates on the result and the directory before treating either as current.

## Run the site locally

Clone this repository and run the following command from its root. The static pages and their assets are already in `dist/`.

```sh
python -B -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [the local preview](http://127.0.0.1:8000/) and follow the page links. It shows the committed bulletin. Live updates run separately on Cloudflare. Stop the server with Ctrl+C.

## Check the release

Use Python 3.12 and Node.js 24 in a complete checkout. These checks run offline without credentials or package installation. Use `python3` in place of `python` if needed.

```sh
python -B -m unittest discover -s desk -p "test_*.py"
python -B -m unittest discover -s tests -v
node desk/test_edge.mjs
python -B verify_release.py
```

- [Newsroom tests](desk/test_operations.py) and [Worker checks](desk/test_edge.mjs) exercise publication rules with fictional reports, including disagreements and byline checks.
- [Chart tests](tests/test_majority.py) compare all 117 seat links, percentages and threshold classes across both editions, check accessible labels and recalculate the result for seat 53.
- [Release verifier](verify_release.py) checks the published inventory and links. See [AGENTS.md](AGENTS.md) for editing and review instructions.

## What this repository contains

This is the release repository for The Punjab Index, built with Codex. It includes the [Python and JavaScript newsroom source](desk/), its tests, the release verifier, Cloudflare configuration and the static site. The local Python site generator has a separate Git history. The generator, private working files and restricted datasets are outside this checkout.

Cloudflare Workers serves the static assets and runs the newsroom alarm. The [GitHub newsroom workflow](.github/workflows/newsroom.yml) has a private-repository guard. Its scheduled job skips runs while this repository is public. The Cloudflare schedule is separate.

The project originally used the name **Punjab 360**. Other organisations and accounts already used that name, so the project became **The Punjab Index**. The repository retains its original name.

## Origin and vision

The project began as an effort to make information about Punjab easier to find and understand. The 2027 Assembly elections are an initial focus. Its longer-term ambition is a public resource for citizens, researchers, journalists, students and the Punjabi diaspora.

## Products and current status

- **Punjab briefing** brings together issue indicators, explainers and a sourced news snapshot.
- **Understanding Punjab · Punjab & Its People** is an English and Punjabi reference guide with seven chapters, a 23-district map, a historical timeline, dated comparisons and credited photography.
- **Election Intelligence Centre** includes an interactive atlas, constituency pages for all 117 Assembly seats and election results. Boundary vintage and regional overlaps are disclosed.
- **Know Your Politician** provides searchable candidate and politician records with dated source references. Profile detail and current representation require ongoing verification.
- **Punjab in Numbers**, **Punjab Through Time**, **Punjab Explained** and the **Voter Help Centre** provide statistics, historical context, issue research and voting guidance.
- **The Punjab Index newsroom** checks sources every two hours on Cloudflare. When enabled, scheduled GitHub runs also check Assembly bulletins, food prices and selected political and campaign events. Political briefs need matching, separately bylined English and Punjabi reports. Sensitive stories, discrepancies and unsupported claims stay in private review.
- **Accountability tools**, including legislative activity, expenditure and manifesto tracking, remain in development. The project does not provide political endorsements or candidate scores.

The site is under development. Some briefings await editorial approval, and coverage, freshness, translations and source rights vary by subject.

## Principles

The Punjab Index aims for political independence, neutral reporting, evidence-based information, transparent sourcing and human editorial oversight. It supports English and Punjabi, respects privacy and intellectual property, and presents information without recommending political choices.

Source Serif 4, Manrope and Noto Sans Gurmukhi are served locally with their SIL Open Font License files.

## Licensing and sources

No project-wide software or content licence is currently specified. Third-party data, maps and images have their own terms and attributions. The review release uses TCPD election data under attributed noncommercial terms, includes separately attributed OpenStreetMap district data, and credits applicable image licences beside photographs. Review the individual sources and reuse terms before redistribution or commercial use.
