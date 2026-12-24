# The Punjab Index

*Roots. Realities. Revelations.*

The Punjab Index is an independent English and Punjabi public information platform about Punjab, India. It brings together electoral records, governance, historical research, public issues and data visualisation.

**Website:** [The Punjab Index](https://the-punjab-index.cg1.workers.dev/).
Punjab 360 was the previously selected name which was amended due to pre-existing organizations or accounts with the same name.
## Origin and vision

The project began as an effort to make information about Punjab easier to find and understand. The 2027 Assembly elections are an initial focus. Its longer-term ambition is a public resource for citizens, researchers, journalists, students and the Punjabi diaspora.

## Products and current status

- **Punjab briefing** brings together issue indicators, explainers and a sourced news snapshot.
- **Understanding Punjab · Punjab & Its People** is an English and Punjabi reference guide with seven chapters, a 23-district map, a historical timeline, dated comparisons and credited photography.
- **Election Intelligence Centre** includes an interactive atlas, constituency pages for all 117 Assembly seats and election results. Boundary vintage and regional overlaps are disclosed.
- **Know Your Politician** provides searchable candidate and politician records with dated source references. Profile detail and current representation require ongoing verification.
- **Punjab in Numbers**, **Punjab Through Time**, **Punjab Explained** and the **Voter Help Centre** provide statistics, historical context, issue research and voting guidance.
- **The Punjab Index newsroom** checks sources every two hours on Cloudflare. Scheduled GitHub runs also check Assembly bulletins, food prices and selected political and campaign events. Political briefs need matching, separately bylined English and Punjabi reports. Sensitive stories, discrepancies and unsupported claims stay in private review.
- **Accountability tools**, including legislative activity, expenditure and manifesto tracking, remain in development. The project does not provide political endorsements or candidate scores.

The site is under development. Some briefings await editorial approval, and coverage, freshness, translations and source rights vary by subject.

## Principles

The Punjab Index aims for political independence, neutral reporting, evidence-based information, transparent sourcing and human editorial oversight. It supports English and Punjabi, respects privacy and intellectual property, and presents information without recommending political choices.

## Technology and architecture

The source project uses Python and standard-library tooling to build static HTML, CSS, JavaScript, SVG maps and data visualisations. A local Python and SQLite newsroom monitors permitted sources and keeps editorial review records. Research intake accepts CSV and JSON. The provider interface is an offline design; paid AI services are not enabled.

The name, tagline, palette and sharing metadata are defined in `brand.py`. The `assets/` directory contains the Version C river mark, light and dark wordmarks, monochrome mark, icons and sharing artwork. Source Serif 4, Manrope and Noto Sans Gurmukhi are served locally with their SIL Open Font License files.

The approved static release is held in a separate private GitHub repository and deployed through Cloudflare Workers Static Assets. The release contains reviewed website assets rather than the full local source history, private drafts, restricted datasets or editorial administration. A reviewed list of public pages is eligible for search indexing, with other pages excluded. The source project and release repository have separate Git histories.

## Setup and checks

For the **local source project**, run from its root:

    python -B build.py
    python -B -m http.server 8000 --bind 127.0.0.1 --directory dist

Open http://127.0.0.1:8000. Run checks with:

    python -B tests/smoke.py
    python -B -m unittest discover -s tests
    node tests/search.cjs

The local pilot instructions are in newsroom/README.md in the source project. The pilot keeps evidence, drafts, decisions and image licensing records in the private workspace.

The source project includes research intake instructions in research/README.md, the backlog in docs/BACKLOG.md, source notes in docs/SOURCES.md, and operating instructions in AGENTS.md.

For the **GitHub static release repository**, serve the committed dist/ directory and verify its inventory and links:

    python -B verify_release.py
    python -B -m http.server 8000 --bind 127.0.0.1 --directory dist

Building the website and running the local studio require the separately maintained source project. The private release repository includes a separate cloud desk in `desk/`. The [newsroom workflow](https://github.com/chandangarg3/punjab360/actions/workflows/newsroom.yml) lists recent checks and holds source links for editorial review in each run summary. Only the bulletin and release inventory are updated by the scheduled job.

## Licensing and sources

No project-wide software or content licence is currently specified. Third-party data, maps and images have their own terms and attributions. The review release uses TCPD election data under attributed noncommercial terms, includes separately attributed OpenStreetMap district data, and credits applicable image licences beside photographs. Review the individual sources and reuse terms before redistribution or commercial use.
