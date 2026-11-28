# Visual Clone Suite V10 — Evidence-Driven Clone Compiler

V10 introduces a strict separation:

```text
REFERENCE PLANE
    source adapters
    reference lock
    contracts
    assets/fonts/state/breakpoints
            ↓
IMPLEMENTATION PLANE
    Flatsome architecture
    data/content
    scoped CSS
            ↓
VERIFICATION PLANE
    contract diff
    visual QA
    semantic/state/topology
    regression
            ↓
REPAIR PLANE
    ownership
    transactional patch
    rollback
```

The key change is that the agent no longer moves directly from "look at REF" to "write CSS".

It first compiles REF into evidence that can be audited independently.
