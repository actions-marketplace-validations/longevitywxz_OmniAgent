# Architecture and boundaries

```mermaid
flowchart LR
  H[Host policy and expected keys] --> G[Gate]
  S[Source files] --> J[Join and original locations]
  J --> G
  A[Agent draft] --> T[Optional tool check]
  T --> F[Final submission]
  F --> G
  G -->|confirmed| L[Local SQLite artifact]
  G -->|repairable| R[Bounded retrieval and repair]
  R --> F
  G -->|ambiguous or exhausted| U[Human review]
  U --> G
  G --> O[Trace and Studio]
```

The trusted application fixes the data and output channel. A model may propose a draft or corrected records. Only the output attached to a successful final decision may leave this boundary. Record IDs alone do not establish a relationship across tables. Each file must satisfy the explicit join contract.

**Evidence** includes values, locations and source digests. A **claim** is a typed-by-contract row of exact strings. **Policy** loads the host's identity, metrics, joining rules and expected scope. **EvidenceVerifier** checks one measurement, while **Gate** combines multiple checks and host plugins. **Decision** carries issues or an independent output. **Trace** events have task, run and step identities, decisions and cumulative time and cost.

The flow reserves work before a callback, stops on a repeated error or exhausted budget and supports explicit review and resume. SQLite records one local artifact for a task. Callbacks must cooperate with cancellation. External systems require their own deduplication and recovery. The Studio playground is an isolated verifier, distinct from production task execution.

[Cookbook](cookbook.md) · [Implementation](../omniagent/flow.py) · [Measurements](measurements.md) · [Host integration](host-integration.md)
