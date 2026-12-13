# Check a weekly batch

Use the [batch guide](../../docs/schedule.md) and the [benchmark policy](../agent_gate/policy.json). Both reports are synthetic.

```sh
python -m omniagent.schedule --policy examples/agent_gate/policy.json --input examples/scheduled/reports --output ../oa-results --period weekly
```

Expect one pass and one refusal. The wrong citation in `wrong.json` is intentional and the process exits 1. Add `--pattern "*.csv"` to check only the valid table. Repeating against the same output directory in the same week reuses unchanged results. To inspect the version chain, start with `../oa-results/latest.json` and follow each relative `result` path from the output directory.
