---
trigger: model_decision
description: "Apply when cloning, recreating, visually matching, or converting a website, page, or section from Figma, screenshots, or a live reference."
---

# Visual clone invariants

- Reference fidelity is determined by rendered evidence, not by semantic similarity.
- Do not stop at mismatch reporting; invoke the QA/fix loop until deterministic PASS or
  a genuine BLOCKED condition.
- Do not import assumptions from unrelated previous projects.
- When the current project defines a stack or architecture, preserve it unless the
  reference cannot be represented correctly.
- Structural mismatch should be repaired structurally before cosmetic tuning.
