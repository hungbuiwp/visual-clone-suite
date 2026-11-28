---
trigger: model_decision
description: "Apply during visual cloning: once a reference baseline is captured and locked, do not modify, replace, regenerate or update it merely because the development target fails comparison."
---

# Reference Immutability

Baseline files are read-only during implementation/repair.

A reference change requires explicit baseline reacquisition and a new lock.
