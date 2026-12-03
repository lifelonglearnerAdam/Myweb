#!/usr/bin/env python3
"""Stage an allowlisted static site, never .git, local photos, configs, or backend secrets."""
from pathlib import Path
import argparse
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("destination")
parser.add_argument("--site-url", default="https://zengzimo.cn", help="Canonical HTTPS root for this deployment; GitHub source remains a mirror.")
args = parser.parse_args()
site = urlsplit(args.site_url)
if site.scheme != "https" or not site.hostname or site.username or site.password or site.port or site.path not in ("", "/") or site.query or site.fragment:
    raise SystemExit("--site-url must be an HTTPS website root without credentials, port, query, or fragment.")
site_url = f"https://{site.hostname}/"
out = Path(args.destination).resolve()
if out == ROOT or ROOT.is_relative_to(out) or (out.is_relative_to(ROOT) and out != ROOT / ".public-site"):
    raise SystemExit("Use the reserved .public-site output or a separate build destination outside the repository.")
out.mkdir(parents=True, exist_ok=True)
# This is a dedicated build output; do not reuse it for personal files.
for child in out.iterdir():
    if child.is_dir(): shutil.rmtree(child)
    else: child.unlink()
subprocess.run([sys.executable, str(ROOT / "scripts/build_posts.py")], check=True)
# Explicit public entry points and resource types: local documents never enter the upload.
pages = ('index', '404', 'archive', 'credits', 'winter', 'project', 'note', 'about', 'contact', 'photo', 'hobby', 'myessay')
for name in [*(p + '.html' for p in pages), '.nojekyll', 'robots.txt', 'sitemap.xml', 'indexnow-key.txt']:
    shutil.copy2(ROOT / name, out / name)
for name in ('about', 'contact', 'photo', 'hobby', 'myessay'):
    (out / 'web').mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'web' / (name + '.html'), out / 'web' / (name + '.html'))
public_js = 'app companion-chat companion-lines content effects legacy-redirect mascot music navigation posts theme-init visual-story winter-content'.split()
for folder, patterns in {'js': [name + '.js' for name in public_js], 'css': ['site.css', 'blog.css', 'visual-story.css'],
                         'audio': ['canon-in-d-lee-galloway.ogg', 'ATTRIBUTION.md'],
                         'images': ['*.webp', '*.svg', 'social-preview.png', 'ATTRIBUTION.md', 'posts/*/*.webp', 'posts/*/*.svg']}.items():
    for pattern in patterns:
        for asset in (ROOT / 'assets' / folder).glob(pattern):
            if asset.is_symlink() or not asset.is_file() or asset.resolve() != asset:
                raise SystemExit(f'Unexpected resource: {asset.name}')
            target = out / asset.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(asset, target)
# The GitHub mirror uses /Myweb/; the custom domain and free fallback serve from root.
# Rewrite only this site's own absolute URLs, never other project links.
for p in out.rglob("*"):
    if p.is_file() and p.suffix in {".html", ".js", ".xml", ".txt"}:
        text = p.read_text(encoding="utf-8")
        # Cloudflare serves these pages without .html; the suffixed URLs return a 307.
        text = re.sub(r'https://lifelonglearneradam\.github\.io/Myweb/(archive|winter|credits|project|note)\.html(?=[?"<#])',
                      lambda match: site_url + match[1], text)
        text = text.replace("https://lifelonglearneradam.github.io/Myweb/", site_url)
        text = text.replace("lifelonglearneradam.github.io/Myweb/", site.hostname + "/")
        if p.name == "404.html": text = text.replace('<base href="/Myweb/">', '<base href="/">')
        p.write_text(text, encoding="utf-8")
print(f"Staged {len(list(out.rglob('*')))} site files and folders; local photos and backend configuration excluded.")
