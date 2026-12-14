# OmniAgent Evidence Check

[Use the Action on GitHub Marketplace](https://github.com/marketplace/actions/omniagent-evidence-check)

Use the root action after checking out your repository. It checks structured Markdown, CSV or TSV tables and annotates the original claim line. [Working repository](https://github.com/longevitywxz/OmniAgent-Action-Example) · [Intentional failing PR](https://github.com/longevitywxz/OmniAgent-Action-Example/pull/1).

```yaml
name: Verify benchmark
on: [pull_request]
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: longevitywxz/OmniAgent@v0.10.0
        with:
          source: results.csv
          claims: README.md
          keys: service:service,build:build
          value: p95:p95
          unit: unit:unit
          citation: ref
```

Inputs use pairs of source and claim column names separated by a colon. Use commas to require several identity fields. Supply source and keys and value. The default claims file is README.md. The default reference field is ref. Omit unit for dimensionless claims. Set an explicit reference column when validating attribution. R1 identifies the first data row, excluding headers. Exit 0 means all submitted rows match, 1 indicates a mismatch and 2 indicates invalid input. The action does not freeze an expected list for you. To require complete coverage or multiple linked sources, use the [policy CLI](gate.md) with trusted inputs in your own job.

The example PR changes only R1 to R2. Its check must fail on line 7 even though the values are both 73 ms. Keep host policies and source snapshots under maintainer control. The check runs on GitHub's hosted runner with no model credentials.
