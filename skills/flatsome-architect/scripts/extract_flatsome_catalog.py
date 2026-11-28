#!/usr/bin/env python3
"""Extract factual Flatsome metadata for maintaining the skill.
Does not copy theme source into the output.
Usage: python extract_flatsome_catalog.py /path/to/flatsome.zip out.json
"""
import sys, zipfile, re, json
from pathlib import Path

src = Path(sys.argv[1])
out = Path(sys.argv[2])

with zipfile.ZipFile(src) as z:
    style = z.read('flatsome/style.css').decode('utf-8', 'replace')
    vm = re.search(r'Version:\s*([^\r\n]+)', style)
    version = vm.group(1).strip() if vm else 'unknown'

    elements = []
    shortcodes = {}

    for n in z.namelist():
        if n.startswith('flatsome/inc/builder/shortcodes/') and n.endswith('.php'):
            s = z.read(n).decode('utf-8', 'replace')
            for m in re.finditer(r"add_ux_builder_shortcode\(\s*['\"]([^'\"]+)['\"]\s*,\s*array\(", s):
                tag = m.group(1)
                chunk = s[m.start():m.start() + 3500]
                nm = re.search(r"['\"]name['\"]\s*=>\s*(?:__\(\s*)?['\"]([^'\"]+)['\"]", chunk)
                cat = re.search(r"['\"]category['\"]\s*=>\s*(?:__\(\s*)?['\"]([^'\"]+)['\"]", chunk)
                elements.append({
                    'tag': tag,
                    'name': nm.group(1) if nm else '',
                    'category': cat.group(1) if cat else '',
                    'file': n,
                })

        if n.startswith('flatsome/') and n.endswith('.php'):
            s = z.read(n).decode('utf-8', 'replace')
            for m in re.finditer(r"add_shortcode\(\s*['\"]([^'\"]+)['\"]", s):
                shortcodes.setdefault(m.group(1), []).append(n)

    data = {
        'version': version,
        'builder_element_count': len(elements),
        'builder_elements': elements,
        'runtime_shortcode_count': len(shortcodes),
        'runtime_shortcodes': shortcodes,
        'page_templates': sorted(
            n for n in z.namelist()
            if n.startswith('flatsome/page-') and n.endswith('.php')
        ),
        'header_parts': sorted(
            n for n in z.namelist()
            if n.startswith('flatsome/template-parts/header/') and n.endswith('.php')
        ),
    }

out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
print(f"Wrote {out} for Flatsome {version}")
