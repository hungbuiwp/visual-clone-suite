# Section Contract V10

A section contract is the machine-readable truth model for one reference section.

Minimum structure:

```text
identity
source
provenance
viewport/environment
state
root geometry
semantic nodes
typography
assets
repeated groups
responsive signatures
volatile regions
evidence references
confidence
```

## Why

A screenshot alone answers "what pixels appeared".
A contract also answers:

- what text/control/asset should exist;
- in what order;
- which font actually rendered;
- which state was active;
- which layout relationship is required;
- where a value came from.

## Contract rule

A value must be one of:

```text
observed
declared
derived
unknown
```

Never silently convert `unknown` into an assumed value.

## Contract coverage gate

Critical domains required by the archetype must be present before PASS.
Missing evidence is `BLOCKED` or `FAIL`, not a reason to lower thresholds.
