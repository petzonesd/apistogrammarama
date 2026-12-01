#!/usr/bin/env python3
"""Full health-check script for apistogrammarama.com static site."""
import os, re, json, sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.abspath(__file__))
errors = []
warnings = []

html_files = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    if '.git' in dirpath:
        continue
    for f in filenames:
        if f.endswith('.html'):
            html_files.append(os.path.relpath(os.path.join(dirpath, f), ROOT))

html_files.sort()

class LinkImgExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.imgs = []
        self.title = None
        self.meta_desc = None
        self._in_title = False
        self.jsonld_blocks = []
        self._in_jsonld = False
        self._jsonld_buf = ""
        self.footer_hrefs = []
        self._in_footer = False
        self.h1 = None
        self._in_h1 = False

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'a' and 'href' in d:
            self.links.append(d['href'])
            if self._in_footer:
                self.footer_hrefs.append(d['href'])
        if tag == 'img':
            self.imgs.append(d.get('src',''))
        if tag == 'title':
            self._in_title = True
        if tag == 'meta' and d.get('name') == 'description':
            self.meta_desc = d.get('content','')
        if tag == 'script' and d.get('type') == 'application/ld+json':
            self._in_jsonld = True
            self._jsonld_buf = ""
        if tag == 'footer':
            self._in_footer = True
        if tag == 'h1':
            self._in_h1 = True

    def handle_endtag(self, tag):
        if tag == 'title':
            self._in_title = False
        if tag == 'script' and self._in_jsonld:
            self.jsonld_blocks.append(self._jsonld_buf)
            self._in_jsonld = False
        if tag == 'footer':
            self._in_footer = False
        if tag == 'h1':
            self._in_h1 = False

    def handle_data(self, data):
        if self._in_title:
            self.title = (self.title or '') + data
        if self._in_jsonld:
            self._jsonld_buf += data
        if self._in_h1:
            self.h1 = (self.h1 or '') + data

footer_profiles = {}
meta_report = []

for rel in html_files:
    full = os.path.join(ROOT, rel)
    with open(full, encoding='utf-8', errors='replace') as fh:
        content = fh.read()
    p = LinkImgExtractor()
    try:
        p.feed(content)
    except Exception as e:
        errors.append(f"{rel}: HTML parse error {e}")
        continue

    base_dir = os.path.dirname(full)

    # Check internal links
    for href in p.links:
        if href.startswith('#') or href.startswith('mailto:') or href.startswith('tel:'):
            continue
        parts = urlsplit(href)
        if parts.scheme or parts.netloc:
            continue  # external, skip resolution check (sibling spokes checked separately)
        path_part = parts.path
        if not path_part:
            continue
        if path_part.startswith('/'):
            target = os.path.normpath(os.path.join(ROOT, path_part.lstrip('/')))
        else:
            target = os.path.normpath(os.path.join(base_dir, path_part))
        if not os.path.exists(target):
            # try index.html inside dir
            if os.path.exists(os.path.join(target, 'index.html')):
                continue
            errors.append(f"{rel}: broken internal link -> {href}")

    # Check images
    for src in p.imgs:
        parts = urlsplit(src)
        if parts.scheme or parts.netloc:
            continue
        if parts.path.startswith('/'):
            target = os.path.normpath(os.path.join(ROOT, parts.path.lstrip('/')))
        else:
            target = os.path.normpath(os.path.join(base_dir, parts.path))
        if not os.path.exists(target):
            errors.append(f"{rel}: broken image src -> {src}")

    # JSON-LD validity
    for block in p.jsonld_blocks:
        block_stripped = block.strip()
        if not block_stripped:
            continue
        try:
            json.loads(block_stripped)
        except Exception as e:
            errors.append(f"{rel}: invalid JSON-LD: {e}")

    # Meta title/desc lengths
    title_len = len(p.title.strip()) if p.title else 0
    desc_len = len(p.meta_desc.strip()) if p.meta_desc else 0
    if title_len == 0:
        warnings.append(f"{rel}: missing <title>")
    elif title_len > 60:
        warnings.append(f"{rel}: title {title_len} chars (>60): {p.title.strip()[:80]}")
    if desc_len == 0:
        warnings.append(f"{rel}: missing meta description")
    elif desc_len > 160:
        warnings.append(f"{rel}: meta description {desc_len} chars (>160)")

    # Footer siblings
    sib_domains = ['petzonesd.com', 'masterscaper.com', 'flowerhornhobby.com', 'discusguides.com', 'aquascapesupply.co', 'fishandcoffee.com', 'thescapegallery.com', 'freshwaterguides.com']
    found = [d for d in sib_domains if any(d in h for h in p.footer_hrefs)]
    footer_profiles[rel] = found

    meta_report.append((rel, title_len, desc_len, len(p.jsonld_blocks)))

print(f"Total HTML files: {len(html_files)}")
print(f"Errors: {len(errors)}")
for e in errors[:100]:
    print("  ERROR:", e)
print(f"Warnings: {len(warnings)}")
for w in warnings[:100]:
    print("  WARN:", w)

print("\n--- Footer sibling-link profile (species pages only, sample) ---")
species_pages = [r for r in footer_profiles if r.startswith('species/') and r != 'species/index.html']
from collections import Counter
cnt = Counter(tuple(sorted(v)) for k,v in footer_profiles.items() if k in species_pages)
for combo, n in cnt.most_common():
    print(f"  {n} pages with siblings: {combo}")

print("\n--- Non-species pages missing >=1 of the 4 standard siblings (petzonesd/masterscaper/flowerhornhobby/discusguides) ---")
std4 = {'petzonesd.com','masterscaper.com','flowerhornhobby.com','discusguides.com'}
for k,v in footer_profiles.items():
    if k.startswith('species/'):
        continue
    present = std4 & set(v)
    if present != std4:
        print(f"  {k}: has {sorted(present)}")
