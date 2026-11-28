# QA → Flatsome Repair Integration 8.2

Map failure classes to the native Flatsome layer that can actually fix them.

| QA failure | First Flatsome repair target |
|---|---|
| section background/height | Section settings |
| major width/columns/gap | Row + Column |
| small inline group direction/gap | Stack |
| hero background + positioned overlay | Banner + Text Box |
| image + text card architecture | Image Box or Row/Col card |
| reusable/global injected block | UX Block |
| header/nav/mobile menu | Header Builder / WP Menu / UX Block mega menu |
| product listing | Products/Product Categories/product loop settings |
| custom product page | custom Product Page UX Block + Product Page elements |
| shop header | UX Block inserted into Shop header setting |
| FAQ | Accordion / Accordion Panel |
| tabs | Tabs / Tab Panel |
| slider/carousel | Slider + slide children |
| team cards | Team Member only if its generated structure matches; otherwise native Row/Col/Image/Text composition |
| unsupported persistent PHP behavior | child theme/plugin/hook, never parent theme |
| visual detail unsupported natively | small scoped custom CSS |

Wrong data or missing markup must be fixed before spacing/color polish.
