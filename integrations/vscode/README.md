# OmniAgent VS Code extension

Run `node build.mjs` then `vsce package --allow-missing-repository --skip-license` to build a VSIX. Install with VS Code's **Install from VSIX…** when you choose; no installation is performed by the build.

Open a CSV/TSV or single structured Markdown table, run **OmniAgent: Verify current report against CSV**, select a local source file, and confirm field mappings. Incorrect references/values become Problems diagnostics on the real document lines, with valid source-record suggestions. No Python process, model, file rewrite, telemetry or upload is used. Multiple Markdown tables must be narrowed to one; prose is explicitly unverified. Complete-source coverage is opt-in in the mapping JSON.
