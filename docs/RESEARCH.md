# Research and differentiation

Research was refreshed on 2026-07-30 before implementation. The goal was not to predict stars from
a slogan; it was to find a recurring game-development pain with a useful command-line wedge,
shareable evidence, and room for contributors.

## Signals

GitHub's own survey of open-source game tooling argues that important work increasingly sits
outside engines—in pipelines, infrastructure, and collaboration tools. That supports a
cross-engine quality tool rather than another small engine demo:
[Beyond the engine: 10 open source projects shaping how games actually get made](https://github.blog/open-source/gaming/beyond-the-engine-10-open-source-projects-shaping-how-games-actually-get-made/).

A Unity community proposal for a loot-table validator received a concrete integration objection:
teams already have custom schemas, so mapping arbitrary data into a generic validator may cost more
than writing an in-house check. LootLint treats that criticism as a design constraint and ships a
versioned data contract plus reference runtime instead of promising universal reflection:
[Would a Unity Loot Table Validator + Simulator be useful?](https://www.reddit.com/r/unity/comments/1sorhqp/would_a_unity_loot_table_validator_simulator_be/).

Developers discussing economy simulation compare new tools with spreadsheets and Machinations,
which suggests that “another visual simulator” has a high replacement bar:
[Game economy simulator discussion](https://www.reddit.com/r/gamedev/comments/1n8julu/im_building_a_game_economy_simulator_would_this/).
Other current discussions repeatedly ask how to reason about tiers, drop rates, and balancing
resources:
[item tiers and drop rates](https://www.reddit.com/r/gamedev/comments/1rqvfdk/how_do_you_balance_item_tiers_and_drop_rates_in/),
[game balancing resources](https://www.reddit.com/r/gamedev/comments/1rkxz4s/are_there_any_resources_for_game_balancing/).

Chinese-language material also demonstrates active interest in loot probability and pity
simulation:
[GameRes loot-system article](https://www.gameres.com/314248.html),
[Bilibili Monte Carlo and pity example](https://www.bilibili.com/video/BV1vc5Z6ZEBi/).

## Repository and product scan

The GitHub searches included `loot table`, `pity system`, `game balance simulator`, and related
topics. Representative alternatives:

| Project/tool | Strength | Gap LootLint targets |
| --- | --- | --- |
| [gloot](https://github.com/peter-kish/gloot) | Mature Godot inventory and item system | Engine-specific inventory domain, not deterministic CI loot evidence |
| [loot-table-advanced](https://github.com/NimaiMalle/loot-table-advanced) | JavaScript nested weighted selection and no-replacement support | Selection library rather than a standard, audit gate, tail report, and replay workflow |
| [Puida Loot Table Designer](https://tools.puida.com/creative/gamedesign/loot-table-designer/) | Visual table construction, pity controls, Monte Carlo output | Hosted calculator rather than local versioned data, CI, paired diff, or trace receipt |
| [ArcadeOn seeded-loot guidance](https://arcadeonstudios.co.uk/blog/procedural-loot-without-pain-seeded-rng-loot-tables-and-tests) | Explains why seeded tests make procedural loot debuggable | Guidance rather than a reusable contract and release gate |

Observed stars are intentionally not frozen into this document because they change; the product
comparison is about scope and behavior.

The local `D:\我的\GitHub` inventory was also checked before naming and implementation. Existing
or previously discussed work included game-feel tuning, promo capture, shader curation, desync
diagnostics, transparency inspection, and repository guessing. LootLint does not repeat those
problems and does not reuse their implementation.

## Rejected concepts

| Concept | Reason rejected |
| --- | --- |
| Unity loot-table inspector | Repeats the integration objection and excludes other engines |
| Browser-only loot calculator | Crowded, difficult to automate, and too close to an interface-only project |
| Full game economy simulator | Too broad for a trustworthy first release and directly competes with spreadsheets/Machinations |
| Generic random-number visualizer | Demonstration value without a shipping workflow |
| Gacha revenue optimizer | Encourages opaque product judgments and narrows the contributor community |

## Chosen wedge

LootLint combines five behaviors that reinforce one workflow:

1. a versioned cross-engine specification;
2. one dependency-free reference runtime;
3. project-declared player-experience tail gates;
4. paired-seed configuration regression;
5. a counterexample seed with exact weighted-choice and pity-state replay.

This makes output useful in design review, pull requests, QA tickets, and release gates. The
self-contained HTML report is a result of real simulation, not the product's only functionality.

## Distribution hypothesis

High visibility cannot be guaranteed. The project is designed to improve its odds through:

- a one-minute positive and negative proof;
- a copy-paste composite GitHub Action;
- engine-neutral data and no backend;
- deterministic demo artifacts that can be shared without installing a UI;
- stable diagnostics and SARIF for PR discoverability;
- small contribution surfaces such as presets, adapters, rules, and report formats;
- bilingual entry documentation.

Success should be measured by real downstream specs audited, replay receipts reproduced, adapter
contributions, repeat visitors, and release downloads—not stars alone.
