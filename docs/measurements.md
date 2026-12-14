# Evidence and performance

## Annual-change regression · 0.11.0

[Inspect individual cases and results](https://longevitywxz.github.io/OmniAgent/benchmark.html) · [Fixed inputs and results](benchmark-results.json)

These 20 Chinese statements were written after observing a failure. They come from one annual revenue table family. The six positive and fourteen negative examples test two directions and ten forms. A correct refusal includes cases sent to manual review. It does not establish full language understanding.

| Studio | Wrongly accepted / 14 | Positive held / 6 | Total allowed / 20 |
|---|---:|---:|---:|
| 0.10.0 | 6 | 2 | 10 |
| 0.11.0 | 0 | 0 | 6 |

In eight additional correction checks, every proposed edit changed the text, corrected the direction or magnitude, passed a fresh check and preserved the current value and reference. Each check used one correct current amount and one erroneous change. No independent customers or human time measurements contributed to these totals.

Run from a fresh checkout with the Studio extra installed. The output directory must be new.

```sh
python -m bench.review_cycle --out runs/annual
```

For comparison, use an isolated environment containing the older wheel and run the same script by its absolute path. The script writes the input digest, actual results and strict decision check. A nonzero exit is expected for earlier failures. Compare results only on the same inputs. The 48 host examples below are counted separately.

## Draft and final decisions

48 constructed reports across API latency and model evaluation were checked again. The expected scope was fixed before the final output. Direct acceptance admitted 38 wrong reports. Reusing the most recent tool result admitted 2 wrong reports and refused 2 correct ones. A strict handwritten join with coverage, the SDK and the final host check all made zero decision errors on these fixtures. [Protocol and reproduction](host-integration.md).

## CPU checks

Windows, CPython 3.12.14. All records valid. The original 0.5 trial found a 15.21 ms median for the strict join and 82.51 ms for the SDK at 2,000 records. These measurements exclude inference and delivery. In a new run of `python -m bench.time_reports measurements.json` the post-change medians were 13.30 ms for the strict join, 20.29 ms with cell receipts and 45.07 ms for the SDK. These are separate local runs with varying machine load. Use them to understand scale.

`python -m bench.gate_profile profile.json` measures a second 2,000-row workload. Each method warms up three times, then alternates for 30 measurements. The profile showed repeated exact numeric parsing. A per-audit cache now avoids recomputing values without retaining data across tasks.

| Prepared verifier | Median ms | P95 ms | Peak Python allocations, bytes |
|---|---:|---:|---:|
| Before | 73.54 | 77.57 | 8,003,695 |
| With per-audit parsing cache | 46.97 | 49.18 | 8,056,678 |
| Cache, rebuilding the verifier each time | 52.08 | 54.69 | 8,803,304 |

The cache uses slightly more peak memory. The SDK builds two-sided citations, checks report coverage, validates value formats, copies data and computes digests. Reuse a verifier only while the source snapshot and expected items remain unchanged. Timing, profiling and Python allocation tracing are separate passes.

## Local generation and correction

A CPU-only Ollama run used an existing course-qwen3:0.6b text model with temperature 0. In an open string schema, the first generation copied the reference format description literally. Subsequent attempts drifted outside the requested scope. No report was released in either of the two unconstrained runs. With numbered source rows and an enumerated reference field, both first drafts matched. In one trial the harness then changed R1 to R2. The host blocked it and a second model call corrected the reference. The change was injected. The input format, prompt and feedback changed together, so this tiny diagnostic cannot identify a causal effect or a production failure rate.

The independent [sample repository](https://github.com/longevitywxz/OmniAgent-Action-Example) and [negative PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1) are maintained by the same author and contain synthetic data. They are evidence of cross-repository CI, not customer adoption.