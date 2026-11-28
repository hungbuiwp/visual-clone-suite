# Source audit and update strategy

## Research scope

This knowledge pack was produced on 2026-09-24 using two source classes:

1. current UX Themes documentation collection at `https://docs.uxthemes.com/collection/1-flatsome`;
2. the user-supplied Flatsome theme archive, identified from `style.css` as **3.20.9**.

The official docs index currently exposes 16 Flatsome categories and 139 articles in
aggregate. The skill distilled the clone-relevant behavior across installation/general,
UX Builder/video tutorials, FAQ, navigation, shortcodes, widgets, custom post types,
how-to guides, troubleshooting, plugin compatibility, WordPress, WooCommerce,
development, support and snippets.

## Source-derived inventory

From the supplied archive this pack indexed:

- **86** UX Builder registrations;
- **106** unique runtime shortcode tags;
- **18** page template files;
- **29** header template/element files.

No parent-theme source files are redistributed in this plugin. Only factual metadata and
summaries are stored.

## Version rule

When the site's Flatsome version differs from 3.20.9:

1. inspect its `style.css` version;
2. run `scripts/extract_flatsome_catalog.py` against the new archive when available;
3. diff the generated element/shortcode inventory;
4. update only the relevant reference notes;
5. add regression examples if behavior changed;
6. bump this skill/plugin version.

Do not grow the main `SKILL.md` with project-specific fixes. Convert recurring lessons
into general rules or focused reference files.
