# Repair Loop 8.2

## Failure is an instruction to continue

```text
FAIL → structured issue → root cause → fix plan → patch → recapture → re-QA
```

## Root-cause order

1. wrong reference/crop/state;
2. parent section/container;
3. layout topology;
4. component/data inventory;
5. repeated-item template;
6. component geometry;
7. typography/wrapping;
8. image asset/crop;
9. cosmetic styling.

## Transaction rules

Each iteration should target one causal cluster.

Keep the patch only when:

- target failures improve; and
- no critical previously-passing gate regresses.

Otherwise rollback.

## Escalation

Two failed high-confidence CSS attempts on a structural mismatch:

```text
stop patching CSS → rebuild markup/component
```

Three low-improvement loops:

```text
recovery mode
```

Recovery rechecks reference frame, selector, fonts, assets, state, archetype and parent architecture.
