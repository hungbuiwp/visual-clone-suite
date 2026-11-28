#!/usr/bin/env python3
"""
UX Builder content linter — Visual Clone Suite v11 (replaces lint_flatsome_builder_v90.py)

Parses Flatsome shortcode content into a tree and fails on the mistakes agents keep making:
  * raw HTML structure (<div>, <section>, <img>, <button>, <form>, <style>, <script>, <iframe>)
  * [ux_html] used as a dumping ground (allowed only with <!-- vcs-exception: reason -->)
  * wrong nesting: [section] inside anything, [row] inside [col] (must be [row_inner]),
    [col] outside a row, content directly inside [row], content loose in [section]
  * hand-built cards where native elements exist:
      image + heading repeated in sibling columns  -> [ux_image_box] / [featured_box]
      <a class="button|btn"> or CTA-looking links   -> [button]
  * "section per item" (many tiny consecutive sections)
  * --blueprint: native element counts must match what ref_to_flatsome.py detected
    (e.g. blueprint expects 4 featured_box, content has 0 -> FAIL)

Usage:
  python lint_ux_builder.py --file page.txt [--blueprint blueprint.json] [--json-out lint.json]
  wp post get 123 --field=post_content > page.txt   (to lint what is really saved)
"""
import argparse
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROWS = {"row", "row_inner", "row_inner_1", "row_inner_2"}
COLS = {"col", "col_inner", "col_inner_1", "col_inner_2"}
SECTIONS = {"section", "section_inner", "background"}
COL_FOR_ROW = {"row": "col", "row_inner": "col_inner", "row_inner_1": "col_inner_1", "row_inner_2": "col_inner_2"}
ROW_DEPTH = {"row": 0, "row_inner": 1, "row_inner_1": 2, "row_inner_2": 3}
SECTION_OK_CHILDREN = ROWS | {"gap", "ux_banner", "ux_slider", "block", "title", "ux_banner_grid", "divider", "ux_products",
                              "ux_html", "scroll_to"}
CTA = re.compile(r"^(xem thêm|xem chi tiết|đặt (vé|hàng|lịch|ngay)|mua ngay|liên hệ|đăng ký|tìm hiểu|read more|learn more|"
                 r"shop now|buy now|contact|sign up|get started|book now|order now)", re.I)
BLUEPRINT_TAGS = {"section": "section", "featured_box": "featured_box", "image_box": "ux_image_box", "button": "button",
                  "banner": "ux_banner", "text_box": "text_box", "accordion_item": "accordion-item", "tabs": "tabgroup",
                  "slider": "ux_slider", "follow": "follow", "stack": None, "image": "ux_image", "col": None, "row": None,
                  "blog_posts": "blog_posts", "products": "ux_products"}


class Node:
    def __init__(self, tag, attrs="", parent=None, pos=0):
        self.tag, self.attrs, self.parent, self.pos = tag, attrs, parent, pos
        self.children = []   # Node or str
        self.closed = False

    def attr(self, k):
        m = re.search(r'\b' + re.escape(k) + r'\s*=\s*"([^"]*)"', self.attrs)
        return m.group(1) if m else None

    def tags(self):
        return [c for c in self.children if isinstance(c, Node)]

    def text(self):
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)


def parse(src):
    enclosing = set(re.findall(r"\[/([\w-]+)\]", src))
    root = Node("#root")
    cur = root
    pos = 0
    for m in re.finditer(r"\[(/?)([\w-]+)((?:[^\]\"]|\"[^\"]*\")*)\]", src):
        if m.start() > pos:
            cur.children.append(src[pos:m.start()])
        pos = m.end()
        close, tag, attrs = m.group(1), m.group(2), m.group(3)
        if close:
            n = cur
            while n is not root and n.tag != tag:
                n = n.parent
            if n is root:
                continue          # stray close tag; reported below
            n.closed = True
            cur = n.parent
            continue
        node = Node(tag, attrs, cur, m.start())
        cur.children.append(node)
        if tag in enclosing and not attrs.rstrip().endswith("/"):
            cur = node
    if pos < len(src):
        cur.children.append(src[pos:])
    return root


def walk(n):
    yield n
    for c in n.tags():
        yield from walk(c)


def ancestors(n):
    p = n.parent
    while p is not None:
        yield p
        p = p.parent


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def lint(src, blueprint=None):
    issues = []

    def add(sev, code, msg, node=None, pos=None):
        p = node.pos if node is not None else pos
        issues.append({"severity": sev, "code": code, "line": line_of(src, p) if p is not None else None, "message": msg})

    tree = parse(src)

    # ---- raw HTML outside [ux_html]
    def html_segments(n, in_ux_html=False):
        for c in n.children:
            if isinstance(c, str):
                yield c, n, in_ux_html
            else:
                yield from html_segments(c, in_ux_html or c.tag == "ux_html")
    raw_rules = [
        (r"<\s*div\b", "RAW_DIV", "raw <div> in Builder content - use Row/Col/Stack/Text Box/Featured Box/Image Box"),
        (r"<\s*section\b", "RAW_SECTION", "raw <section> - use [section]"),
        (r"<\s*img\b", "RAW_IMG", "raw <img> - use [ux_image] (or the img= of [featured_box]/[ux_image_box])"),
        (r"<\s*button\b", "RAW_BUTTON", "raw <button> - use [button]"),
        (r"<\s*(form|input|select|textarea)\b", "RAW_FORM", "raw form markup - use [contact-form-7 id=...]"),
        (r"<\s*style\b", "RAW_STYLE", "<style> in content - put scoped CSS in the child theme / Custom CSS"),
        (r"<\s*script\b", "RAW_SCRIPT", "<script> in content is stripped by KSES - enqueue it from the child theme"),
        (r"<\s*iframe\b", "RAW_IFRAME", "raw <iframe> - use [ux_video] for YouTube/Vimeo, [map] for maps"),
        (r"<\s*(table)\b", "RAW_TABLE", "raw <table> layout - use Row/Col unless it is real tabular data"),
        (r"<\s*svg\b", "RAW_SVG", "inline <svg> - upload the SVG and use [featured_box img=... inline_svg=\"true\"] or [ux_image]"),
    ]
    for seg, owner, in_html in html_segments(tree):
        if not seg.strip():
            continue
        base = src.find(seg)
        if in_html:
            continue
        for pat, code, msg in raw_rules:
            for m in re.finditer(pat, seg, re.I):
                sev = "WARN" if code == "RAW_TABLE" else "ERROR"
                add(sev, code, msg, pos=base + m.start())
        for m in re.finditer(r'<a\b[^>]*class="[^"]*\b(button|btn)\b[^"]*"[^>]*>', seg, re.I):
            add("ERROR", "LINK_AS_BUTTON", "<a class=\"button/btn\"> - use [button text=... link=...]", pos=base + m.start())
        for m in re.finditer(r"<p[^>]*>\s*<a\b[^>]*>([^<]{2,40})</a>\s*</p>", seg, re.I):
            if CTA.match(m.group(1).strip()):
                add("WARN", "CTA_AS_TEXT_LINK", f"call-to-action '{m.group(1).strip()}' is a text link; REF buttons must be [button]",
                    pos=base + m.start())
        for m in re.finditer(r'style="([^"]*)"', seg, re.I):
            decl = [d.split(":")[0].strip().lower() for d in m.group(1).split(";") if d.strip()]
            if any(d not in ("text-align", "color") for d in decl):
                add("WARN", "INLINE_STYLE", f"inline style '{m.group(1)[:60]}' - put it in scoped CSS or element options",
                    pos=base + m.start())

    for n in walk(tree):
        if n.tag == "#root":
            continue
        tags_up = [a.tag for a in ancestors(n)]
        # ---- [ux_html] exceptions
        if n.tag == "ux_html":
            body = n.text()
            if "vcs-exception:" not in body:
                add("ERROR", "UX_HTML_WITHOUT_EXCEPTION",
                    "[ux_html] needs <!-- vcs-exception: reason --> (only when no native element can do it)", n)
            elif re.search(r"<\s*div\b", body, re.I) and body.count("<div") > 3:
                add("WARN", "UX_HTML_DIV_TREE", "documented [ux_html] still contains a div tree - re-check native options", n)
        # ---- nesting
        if n.tag in ("section",) and any(t in SECTIONS | ROWS | COLS | {"ux_banner", "text_box", "tab", "accordion-item"} for t in tags_up):
            add("ERROR", "NESTED_SECTION", "[section] must be top-level (one per full-width band); never inside section/row/col", n)
        if n.tag in ROWS:
            parent = n.parent.tag
            depth_needed = sum(1 for t in tags_up if t in COLS)
            if n.tag != (list(ROW_DEPTH)[min(depth_needed, 3)]):
                add("ERROR", "ROW_NESTING_NAME",
                    f"[{n.tag}] at column depth {depth_needed} must be [{list(ROW_DEPTH)[min(depth_needed, 3)]}] "
                    "(row inside col = row_inner, inside col_inner = row_inner_1...)", n)
            for c in n.children:
                if isinstance(c, str) and c.strip():
                    add("ERROR", "CONTENT_IN_ROW", "text/HTML directly inside a row - put it inside a column", n)
                elif isinstance(c, Node) and c.tag not in COLS:
                    add("ERROR", "NON_COL_IN_ROW", f"[{c.tag}] directly inside [{n.tag}] - rows contain only columns", c)
                elif isinstance(c, Node) and c.tag != COL_FOR_ROW.get(n.tag):
                    add("ERROR", "COL_NAME_MISMATCH", f"[{n.tag}] must contain [{COL_FOR_ROW.get(n.tag)}], found [{c.tag}]", c)
            spans = []
            for c in n.tags():
                try:
                    spans.append(int(c.attr("span") or 12))
                except ValueError:
                    pass
            if spans and sum(spans) % 12 and sum(spans) > 12:
                add("WARN", "SPAN_SUM", f"column spans sum to {sum(spans)} (not a multiple of 12) - last line will be partial", n)
        if n.tag in COLS and (n.parent is None or n.parent.tag not in ROWS):
            add("ERROR", "COL_OUTSIDE_ROW", f"[{n.tag}] must be inside a row", n)
        if n.tag in ("section",):
            for c in n.children:
                if isinstance(c, str) and c.strip():
                    add("WARN", "CONTENT_IN_SECTION", "text directly inside [section] - wrap it in [row][col]", n)
                    break
            for c in n.tags():
                if c.tag not in SECTION_OK_CHILDREN:
                    add("WARN", "ELEMENT_IN_SECTION", f"[{c.tag}] directly inside [section] - wrap it in [row][col]", c)
            if not n.attr("class"):
                add("WARN", "SECTION_WITHOUT_CLASS", "[section] has no class - QA needs a stable selector (class=\"clone-xxx\")", n)
        if n.tag == "ux_banner" and n.text().strip() and not any(c.tag == "text_box" for c in n.tags()):
            add("WARN", "BANNER_WITHOUT_TEXT_BOX", "content inside [ux_banner] should sit in a [text_box] (position/width)", n)
        if n.tag == "accordion_item":
            add("ERROR", "INVALID_ACCORDION_ITEM_TAG", "use [accordion-item] (hyphen), not [accordion_item]", n)
        if n.tag == "blog_posts":
            pm = n.attr("posts")
            if pm and not re.fullmatch(r"\d+", pm):
                add("ERROR", "BLOG_POSTS_POSTS_IS_COUNT", "[blog_posts posts=] is a count, not a post-type slug", n)

    # ---- hand-built cards: sibling columns each holding image + heading
    for n in walk(tree):
        if n.tag not in ROWS:
            continue
        cols = n.tags()
        hand = 0
        for c in cols:
            kids = c.tags()
            has_img = any(k.tag == "ux_image" for k in kids) or re.search(r"<img\b", c.text(), re.I)
            has_head = re.search(r"<h[1-6]\b", "".join(x for x in c.children if isinstance(x, str)), re.I)
            native = any(k.tag in ("featured_box", "ux_image_box", "team_member", "testimonial") for k in walk(c))
            if has_img and has_head and not native:
                hand += 1
        if hand >= 2:
            add("ERROR", "HAND_BUILT_CARDS",
                f"{hand} sibling columns are image + heading built by hand - use [ux_image_box] (photo cards) or "
                "[featured_box] (icon + title + text) so the card is one native, editable element", n)

    # ---- section per item
    secs = [c for c in tree.tags() if c.tag == "section"]
    run = 0
    for s in secs:
        tiny = len([x for x in walk(s) if x.tag in COLS]) <= 1 and len(re.findall(r"<h[1-6]|<p\b|\[button|\[ux_image", s.text() + " ".join(
            "[" + x.tag for x in walk(s)))) <= 2
        run = run + 1 if tiny else 0
        if run == 3:
            add("WARN", "SECTION_PER_ITEM", "3+ consecutive tiny sections - a section is a full-width band; items belong in one Row", s)

    # ---- unclosed enclosing tags
    for n in walk(tree):
        if n.tag in ROWS | COLS | SECTIONS | {"featured_box", "ux_image_box", "ux_banner", "text_box", "accordion", "tabgroup",
                                              "ux_slider", "ux_stack"} and not n.closed and n.tag != "#root":
            add("ERROR", "UNCLOSED_TAG", f"[{n.tag}] is never closed", n)

    # ---- blueprint conformance
    if blueprint:
        exp = blueprint.get("expected_counts", {})
        found = {}
        for n in walk(tree):
            found[n.tag] = found.get(n.tag, 0) + 1
        for k, v in exp.items():
            tag = BLUEPRINT_TAGS.get(k, "-")
            if not tag or tag == "-":
                continue
            got = found.get(tag, 0)
            if got < v:
                add("ERROR", "BLUEPRINT_MISMATCH",
                    f"blueprint expects {v} x [{tag}] ({k}) but content has {got} - do not replace native elements with hand-built markup")
    status = "FAIL" if any(i["severity"] == "ERROR" for i in issues) else "PASS"
    return {"status": status, "errors": sum(i["severity"] == "ERROR" for i in issues),
            "warnings": sum(i["severity"] == "WARN" for i in issues), "issues": issues}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--blueprint")
    ap.add_argument("--json-out")
    a = ap.parse_args()
    src = Path(a.file).read_text(encoding="utf-8", errors="ignore")
    bp = json.loads(Path(a.blueprint).read_text(encoding="utf-8")) if a.blueprint else None
    res = lint(src, bp)
    out = json.dumps(res, indent=2, ensure_ascii=False)
    print(out)
    if a.json_out:
        Path(a.json_out).write_text(out, encoding="utf-8")
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
