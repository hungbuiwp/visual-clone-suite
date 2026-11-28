# Micro-component QA 8.2

Small controls are independent critical test units.

Examples:

- hamburger/menu;
- FAQ chevron;
- arrow;
- social icon;
- badge;
- bullet icon;
- checkbox/radio/toggle;
- tiny product action.

## Hamburger fingerprint

Compare:

- outer bbox;
- radius;
- background/opacity/border;
- number of strokes;
- each stroke length;
- each stroke thickness;
- vertical gaps;
- icon center offset;
- icon/container ratio.

"Both have three lines" is not a PASS criterion.

## Expected primitive rule

If REF requires a visible primitive and DEV lacks it:

```text
HARD FAIL
```

A missing 24px icon may occupy <1% of a full screenshot and still be semantically critical.
