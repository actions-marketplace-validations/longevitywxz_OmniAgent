# Contributing to OmniAgent

Start with a [good first issue](https://github.com/longevitywxz/OmniAgent/issues?q=is%3Aopen+label%3A%22good+first+issue%22) or a small reproducible case.

1. Create a branch and use Python 3.11 or later. Install `python -m pip install ".[studio,policy]"` for local files. The core SDK has no runtime dependencies.
2. Add synthetic source rows and the expected decision. Include both a correct record and a plausible counterexample. Keep real customer documents, credentials, run databases and third-party PDFs out of commits.
3. Run `python scripts/check_docs.py` and `python -m unittest discover -v`. State which optional packages, services or fixtures were unavailable. For framework changes also run the relevant [example](examples/README.md).
4. Explain the affected contract and migration path. Keep the host in control of sources, rules and delivery. Any new validator must preserve core rejections.

Contributions are made under the repository [license](LICENSE). Keep third-party attribution and permissions explicit.