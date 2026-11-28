# Native Element Selection 8.2

Use the element whose generated architecture best matches the design.

| Reference pattern | Preferred starting point |
|---|---|
| full-width color/image band | Section |
| major content grid | Row + Columns |
| icon/text inline cluster | Stack |
| background hero with overlay | Banner + Text Box |
| image + title + text card | Image Box or Row/Col card |
| reusable global fragment | UX Block |
| logo row | Row/Stack/Image or Logo elements depending behavior |
| FAQ | Accordion |
| tabbed content | Tabs |
| process row | Row + repeated Columns; connectors via safe CSS/SVG only if needed |
| product grid | Products |
| category grid | Product Categories |
| custom product detail layout | custom Product Page UX Block |
| shop header/banner | UX Block in Shop header |
| navigation/mega menu | Header Builder + WP Menu + UX Block design |
| simple CTA | Section/Row/Stack/Button |
| team cards | Team Member only if its markup matches; otherwise compose natively |

### Decision test

Before choosing an element ask:

1. Does its DOM topology match?
2. Can it match responsive behavior?
3. Can it expose required state/controls?
4. Does it add wrappers/styles that fight the reference?
5. Will QA repair remain understandable?

If not, choose another native composition before resorting to raw HTML.
