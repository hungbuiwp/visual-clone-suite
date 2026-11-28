# Zero Raw-DIV Policy V9.0

## Definition

The policy forbids developer-authored raw `<div>` wrapper trees inside UX Builder content
when a native Flatsome element can model the component.

It does **not** forbid `<div>` in final HTML. Source verification shows native shortcodes
themselves emit DIV-based structures.

Examples:

```text
GOOD:
[section]
  [row]
    [col]
      [ux_image_box]...[/ux_image_box]
    [/col]
  [/row]
[/section]
```

```text
BAD by default:
[section]
  <div class="custom-grid">
    <div class="card">...</div>
  </div>
[/section]
```

## Exception protocol

Raw HTML is allowed only if:

1. no native composition reproduces the behavior/structure;
2. accessibility/semantics require custom markup;
3. the exception is scoped and documented;
4. visual QA proves it is necessary;
5. admin editability impact is accepted.

The rule is "native editable structure first", not dogmatic HTML prohibition.
