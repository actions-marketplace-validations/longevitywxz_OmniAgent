# Frequently asked questions

1. **What is OmniAgent?** A local evidence checker and Python component for structured claims.
2. **Does it plan and execute tasks?** Your agent retains planning and execution.
3. **Do I need a key?** Core verification and local rules require none.
4. **Where does data go?** Local Studio uses loopback and browser storage. Optional model calls, exports and external hosts have their own data boundaries.
5. **Why use it alongside SQL or Pandas?** A strict join can be enough. The SDK packages coverage, conflict handling, citation checks and explanations.
6. **How does it relate to Guardrails?** Use it where validation requires a specific source record and a host-owned scope.
7. **Can it verify every sentence?** It checks extracted fields. Inspect skipped passages and the original wording.
8. **What if citations are missing?** A search can find support. The final verifier requires explicit valid references.
9. **Can it read PDFs automatically?** Text, selected tables and optional OCR yield candidates. Confirm the source and units.
10. **Can I keep my agent?** Yes. Register a tool and enforce an independent check at submission.
11. **Does this prevent every hallucination?** No. Source truth, omissions outside the expected scope and arbitrary reasoning remain open.
12. **Before deployment?** Validate the mapping and trusted sources. Review [limits and data retention](studio-guide.md). Local services assume a single operator.

[CPU profile, strict baseline and local model trial](measurements.md) · [Real SDK examples](../examples/README.md)
