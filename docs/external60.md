# TabFact · where English claims need a second look

**Keep English free-text approval under review.** On the full validation split, the experimental adapter and OmniAgent answered 1,202 of 12,792 claims. They accepted 727, including **92 refuted claims**. The benchmark adapter stays outside the product API.

[Machine-readable results](../bench/external60/summary.json) · [Frozen protocol](../bench/external60/protocol.md) · [Adapter](../bench/external60/adapter.py)

## What was measured

[TabFact](https://arxiv.org/abs/1909.02164) is an ICLR 2020 table fact verification benchmark. We used the [authors' repository at a pinned revision](https://github.com/wenhuchen/Table-Fact-Checking/tree/2ab782ba42b5808076ac91fec846473aa5315a79), specifically `tokenized_data/val_examples.json`, `data/val_id.json` and the corresponding 1,696 tables in `data/all_csv`. Labels comprise 6,478 entailed and 6,314 refuted statements. Statements sharing a table are correlated.

The original task requires binary classification. This replay permits abstention and uses validation data. It gives no leaderboard score, held-out test estimate or measure of whole-document quality. The adapter used the tokenized claims and table cells, omitted captions and used no model, training or tuning against these scores. Two unlabelled validation example groups were inspected for format before the protocol was frozen. Predictions run in a separate process given the unlabelled input path and the output path. The files share a directory. Process separation here documents data flow without providing access control.

## Coverage matters

| Path | Answered | Correct | False allows | False blocks | Abstained | Correct / answered | Correct / all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Adapter + OmniAgent audit | 1,202 | 1,068 | 92 | 42 | 11,590 | 88.85% | 8.35% |
| Same adapter + strict lookup | 1,205 | 1,071 | 92 | 42 | 11,587 | 88.88% | 8.37% |

OmniAgent made decisions on 544 tables. Statement coverage was **9.40%**. Of the 727 approvals, 92 were false (12.65%). Across all 6,314 refuted statements this fraction is 1.46%, which includes 5,789 refuted statements sent to review. The remaining 5,801 abstentions were entailed. Automatic rejection of every abstention would throw away these 5,801 positives. Accuracy among answered claims alone hides this cost.

### Where the errors arise

1. A fixed qualifier filter deferred 8,675 statements. Another 2,911 lacked the required literal bindings or had ambiguous columns or counts. This filter is heuristic and misses some semantic qualifications.
2. For a two-mention claim, the adapter seeks a unique textual anchor and a destination column. It constructs a two-column table and a claim for `omniagent.audit`. Of 1,143 projections, the component answered 1,139 with 90 false allows and 30 false blocks. A correct cell comparison can still represent the wrong column. An example is validation ID `1-1242447-2.html.csv/6`, where a numeric ID was chosen instead of the requested compound field.
3. For a narrow count pattern, the adapter computes category frequency before the component compares the count. The 63 projections yielded two false allows and 12 false blocks. In `1-18703133-6.html.csv/6`, counting rows for a team failed to measure its losses. IDs use zero-based offsets within each table.
4. The independent comparator receives exactly the same projections and uses strict text or Decimal comparison. It answered three additional claims correctly. These involved spaced signs, such as `+ 10`, which the component flagged as unsupported and the comparator treated as text. Both paths deferred one missing source value. The replay shows no benefit over the strict comparator. It does not compare alternative English parsers.

**Decision.** The zero-observed-false-allow criterion failed. A future experiment would need separate binding of predicates to columns and of aggregates to their operands, followed by an evaluation on previously unseen data. The 92 observed errors are diagnostics for development only.

## Reproduce from a repository checkout

Use Python 3.10+ from the repository root. Download the authors' archive outside the repository, without unzipping or running any of its code. The runner reads only the pinned validation files and relevant tables, validates content hashes and writes a unique local run directory.

```sh
curl -fL https://codeload.github.com/wenhuchen/Table-Fact-Checking/zip/2ab782ba42b5808076ac91fec846473aa5315a79 -o ../tabfact.zip
python -B -m unittest -v tests.test_external60
python -B -m bench.external60.run ../tabfact.zip ../tabfact-runs
```

Keep the archive and per-statement records local. Inspect `manifest.prepared.json`, `frozen.json`, `predictions.jsonl`, `summary.json` and `manifest.json`. Compare parsed summary values with the checked-in results. Line endings can affect file hashes across platforms. The reference CPU run `20261219T144557Z-34e36a39` used Python 3.12.14 on Windows and component 0.16.0. The SHA-256 of its prediction file with CRLF endings was `1d72180c9de20c987a95cb6f3c16810515b972b18ebfec8d3567a5f46fb7d8e7`.
