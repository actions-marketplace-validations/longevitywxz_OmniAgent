# OA-Cross-1 · Cross-domain report checks

[Open the comparison page](https://longevitywxz.github.io/OmniAgent/benchmark.html#cross) · [Submit predictions locally](submissions.md) · [Frozen observations](../bench/observations.json) · [Input generator](../bench/cross_domain.py)

## What is measured

Twelve tables each contribute eight short Chinese statements. The first six tables contain public observations. The other six are constructed period comparisons. **All 96 reports are generated examples.** The task label is whether the entire statement may be automatically accepted. Each table has four supported and four unsupported statements. Families here mean table designs, and several share an upstream publisher and grammar. Do not infer population accuracy, independent samples, customer adoption or model rankings from these counts.

For public data the four positives state values and references. The four controls change a reference, a value, polarity or a unit. For constructed data the statements check a point or a quarterly or monthly change. A distractor has the same value under a different subject. Cases include an incorrect magnitude, an opposite direction, negation and a wrong citation. An exact amount does not establish the direction of a change.

The inputs and binary expectations were fixed before the two versions ran. On the first pass the candidate allowed 32 positives. It held all 16 valid statements that placed the Chinese country name directly before a year. We fixed this parser boundary and repeated the **same** tasks. These are now development regressions. The cases and reference decisions are public, so this collection cannot serve as a secret holdout.

## Reproduce and compare

From the tagged GitHub source, use Python 3.11+ and new output paths. The commands below require no model, network access or additional datasets.

```sh
python -m bench.cross_domain --freeze --out frozen.json
python -m bench.cross_domain --out my-run
python -m bench.submissions export --out exchange
python -m bench.submissions baseline exchange/tasks.json --out number.json
python -m bench.submissions score number.json my-run/predictions.json --out comparison.json
```

The frozen input projection has SHA-256 `dc7ea7cd2a02bf8dc1988198f31d19e0fc8c4c7f7dfe48de65d1217f0d100758` using the generator's UTF-8 LF serialization. Each run saves a manifest, input digest, engine version, decisions and per-item codes. To compare against an installed earlier wheel, use a clean environment containing only that engine and run the absolute path to `bench/cross_domain.py` from outside the checkout.

For a third-party system, give the system only `tasks.json`. Return one decision per ID in a filled template. Do not return the source documents. A decision of `allow` on a supported task or `block` on an unsupported task earns one correct automatic decision. `review` and `error` remain in the denominator, with separate counts. Missing or duplicate tasks are rejected. All imported predictions are processed locally.

| System | Automatic correct / 96 | Wrong allows / 48 | Wrong blocks / 48 | Review | Execution errors |
|---|---:|---:|---:|---:|---:|
| Always allow | 48 | 48 | 0 | 0 | 0 |
| Always block | 48 | 0 | 48 | 0 | 0 |
| Number present in the value column | 53 | 43 | 0 | 0 | 0 |
| Studio 0.11.0 | 49 | 3 | 0 | 44 | 0 |
| Studio 0.12.0 | 78 | 0 | 0 | 18 | 0 |

The literal number rule is an intentionally simple example entrant. It does not evaluate keys, negation or calculations. On the separate [48 host tasks](host-integration.md), a strict handwritten join tied final verification. No comparison here establishes an algorithmic advantage over all deterministic alternatives.

## Data sources and transformations

Retrieved 2026-12-15. The [observation manifest](../bench/observations.json) records each exact public URL, response SHA-256 and small projection. The generator uses the saved projection because source APIs can revise observations and metadata. The English and Chinese captions, unit labels, test statements, ordering and deliberate errors are derived for this exercise. No publisher endorses or evaluates OmniAgent.

The following four series use World Development Indicators distributed through World Bank Open Data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with [World Bank dataset terms](https://data.worldbank.org/summary-terms-of-use). Year labels cover 2020–2023. Numeric values are unchanged apart from removal of insignificant trailing zeros.

- [Population, total](https://data.worldbank.org/indicator/SP.POP.TOTL), Norway. United Nations Population Division and national statistical agencies, via World Bank WDI.
- [Air transport, passengers carried](https://data.worldbank.org/indicator/IS.AIR.PSGR), Japan. International Civil Aviation Organization, via World Bank WDI.
- [Mobile cellular subscriptions per 100 people](https://data.worldbank.org/indicator/IT.CEL.SETS.P2), Germany. International Telecommunication Union, via World Bank WDI.
- [Forest area in square kilometres](https://data.worldbank.org/indicator/AG.LND.FRST.K2), Canada. Food and Agriculture Organization of the United Nations, via World Bank WDI.

[USGS Earthquake Catalog](https://earthquake.usgs.gov/fdsnws/event/1/) provides four global count queries with minimum magnitude 6. Each window uses its month start and the next month start as API boundaries, January–April 2020. The reference is the API count for each specified window.

[PyPI release JSON](https://docs.pypi.org/api/json/) provides the lengths of the release file lists for NumPy 2.0.0, 2.1.0, 2.2.0 and 2.3.0 at capture time. These are file counts, not downloads. No packages or release descriptions are distributed with the benchmark.

The logistics, energy, cloud, retail, manufacturing and transit records are synthetic. Only these six tables are used for the quarter and month rate examples.
