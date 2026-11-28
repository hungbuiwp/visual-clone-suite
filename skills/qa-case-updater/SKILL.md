---
name: qa-case-updater
description: Maintains and improves the Visual Clone Suite when a new false-PASS or hard-to-fix clone case is provided. Abstracts project-specific failures into generic detector/repair patterns, adds regression fixtures, updates references/scripts only when justified, runs controls, and prepares a versioned plugin update.
---

# QA Case Updater

Use this skill when a new REF/DEV pair exposes a failure the plugin did not detect or
could not repair reliably.

## Process

1. Reproduce the failure and preserve original evidence.
2. Separate project facts from the reusable failure pattern.
3. Search `../visual-qa-autofix/references/case-registry.json` for an existing pattern.
4. If the pattern exists, strengthen its detector/repair implementation rather than
   adding duplicate prose.
5. If genuinely new, add one concise generic registry entry.
6. Add a known-bad regression fixture whenever executable testing is possible.
7. Add/adjust a detector or repair playbook only if the existing engine cannot cover it.
8. Run known-good controls and known-bad regressions.
9. Do not weaken existing thresholds to make the new case convenient.
10. Bump plugin version/changelog only after regression checks pass.

## Keep the plugin compact

Do not paste whole project histories into skills. Store only:

- generic failure signature;
- detector needed;
- root-cause decision rule;
- repair strategy;
- regression fixture or minimal reproduction.

Project-specific names, URLs and content should stay out of the permanent core unless
they are part of an intentionally retained test fixture.


## V9 field-learning rule

A project lesson may enter the plugin only after abstraction and verification:

```text
project symptom
→ reusable failure pattern
→ source/runtime verification if framework-specific
→ detector or repair rule
→ regression case
```

Do not promote project-specific widths, asset IDs, class names or one-off CSS hacks into
global Flatsome law.
