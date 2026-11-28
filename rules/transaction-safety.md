---
trigger: model_decision
description: "Apply during clone repairs and WordPress edits: avoid irreversible file/database actions, preserve parent themes and reference baselines, checkpoint significant changes, and prefer reversible scoped patches."
---

# Transaction Safety

Before a significant repair cluster:

```text
identify owned files
→ inspect diff/current state
→ checkpoint when practical
→ patch one causal cluster
→ QA
→ keep or rollback
```

Never use destructive cleanup/reset commands merely to simplify a clone task.
Never edit WordPress core or parent Flatsome as routine implementation.
