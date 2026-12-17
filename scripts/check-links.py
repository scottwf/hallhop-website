#!/usr/bin/env python3
"""Check that internal links, #fragments and referenced local assets exist.

Stdlib only. External (http/https/mailto/tel) URLs are not fetched.
"""
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
REF_ATTRS = {("a", "href"), ("link", "href"), ("script", "src"), ("img", "src"),
             ("source", "src"), ("source", "srcset"), ("video", "src"),
             ("video", "poster"), ("audio", "src"), ("iframe", "src")}
META_PROPS = {"og:image", "twitter:image", "og:url"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs = set(), []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("name"):
            self.ids.add(a["name"])
        for (t, attr) in REF_ATTRS:
            if t == tag and a.get(attr):
                vals = a[attr].split(",") if attr == "srcset" else [a[attr]]
                self.refs += [v.split()[0] for v in vals if v.strip()]
        if tag == "meta" and (a.get("property") in META_PROPS or a.get("name") in META_PROPS) and a.get("content"):
            self.refs.append(a["content"])


def parse(path):
    p = Page()
    p.feed(path.read_text(encoding="utf-8"))
    return p


pages = {f: parse(f) for f in sorted(ROOT.rglob("*.html")) if ".git" not in f.parts}
errors = []

for f, page in pages.items():
    rel = f.relative_to(ROOT)
    for ref in page.refs:
        u = urlsplit(ref)
        if u.scheme in ("http", "https"):
            # Absolute links to our own domain must still resolve locally.
            if u.netloc not in ("hallhop.ca", "www.hallhop.ca"):
                continue
            target = ROOT / unquote(u.path.lstrip("/"))
        elif u.scheme or ref.startswith("//"):
            continue  # mailto:, tel:, etc.
        elif u.path == "":
            target = f
        elif u.path.startswith("/"):
            target = ROOT / unquote(u.path.lstrip("/"))
        else:
            target = (f.parent / unquote(u.path)).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            errors.append(f"{rel}: missing target for '{ref}'")
            continue
        if u.fragment and target.suffix == ".html":
            tp = pages.get(target) or parse(target)
            if u.fragment not in tp.ids:
                errors.append(f"{rel}: no #{u.fragment} in {target.relative_to(ROOT)} (from '{ref}')")

print(f"Checked {len(pages)} pages, {sum(len(p.refs) for p in pages.values())} references.")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print("OK")
