# Evidence Confidence V10

Evidence has provenance and confidence.

Examples:

```text
LIVE computed CSS          → high
LIVE actual platform font  → high
Figma exact node bounds    → high
screenshot measured bbox   → medium/high
AI inference of hidden DOM → forbidden as evidence
```

Low-confidence mapping can suggest a diagnosis but cannot auto-write a patch affecting a
critical component.

A final certificate must not hide unresolved critical unknowns.
