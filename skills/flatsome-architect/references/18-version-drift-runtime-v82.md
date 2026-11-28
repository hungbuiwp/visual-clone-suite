# Version Drift + Runtime Inspection 8.2

The metadata bundled here was generated from Flatsome 3.20.9, but the target site's actual
version always wins.

Before relying on an old reference:

1. read installed Flatsome version;
2. inspect available UX Builder elements/options;
3. inspect rendered markup;
4. inspect Theme Status for template overrides;
5. compare source metadata if theme archive is available;
6. invalidate assumptions that changed across versions.

Never silently copy a 3.20.9-specific selector/hook/element behavior into a different
version without checking runtime behavior.

After theme updates:
- clear caches;
- re-run visual regression;
- review overridden templates;
- verify custom product layouts and hook behavior.
