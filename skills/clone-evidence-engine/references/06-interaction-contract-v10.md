# Interaction Contract V10

Visual parity includes visible state transitions.

For each critical control define:

```text
initial state
action
expected next state
expected visual/semantic changes
```

Examples:

```text
mobile menu button → click → menu expanded
FAQ row            → click → aria-expanded=true + answer visible
tab                → click → selected state + panel changes
slider next        → click → active index changes
```

Do not run arbitrary interactions while capturing baseline. Use an explicit state manifest
and restore the intended state before screenshots.
