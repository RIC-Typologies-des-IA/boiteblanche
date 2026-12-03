#!/usr/bin/env python3
"""Build the static site and derive its offline precache from local dependencies."""
from __future__ import annotations

import json
import os
import posixpath
import re
import shutil
import subprocess
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist"
EXCLUDED_DIRS = {".git", ".github", "dist", "node_modules", "__pycache__", ".venv"}
RESOURCE_ATTRS = {"src", "poster", "data", "href"}
LINK_REL_RESOURCES = {"stylesheet", "icon", "manifest", "preload", "modulepreload", "apple-touch-icon"}
JS_REFERENCE_PATTERNS = (
    re.compile(r"""\bimport\s*(?:[^'"]*?\sfrom\s*)?['"]([^'"]+)['"]"""),
    re.compile(r"""\bimport\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\bimportScripts\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\bnew\s+URL\s*\(\s*['"]([^'"]+)['"]\s*,\s*import\.meta\.url\s*\)"""),
    re.compile(r"""\bfetch\s*\(\s*['"]([^'"]+)['"]"""),
)
CSS_URL = re.compile(r"""url\(\s*['"]?([^)'"]+)['"]?\s*\)""", re.I)
CSS_IMPORT = re.compile(r"""@import\s+(?:url\()?\s*['"]([^'"]+)['"]""", re.I)


def build_identifier() -> str:
    """Use the published commit SHA, with safe local fallbacks for previews."""
    identifier = os.environ.get("GITHUB_SHA")
    if not identifier:
        try:
            identifier = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                stderr=subprocess.DEVNULL
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            identifier = f"local-{time.time_ns()}"
    identifier = re.sub(r"[^a-zA-Z0-9_-]", "-", identifier)[:64]
    if not identifier:
        raise SystemExit("Impossible de déterminer un identifiant de build.")
    return identifier


def _is_external(reference: str) -> bool:
    return reference.startswith(("#", "//")) or bool(
        re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", reference)
    )


def _resolve(reference: str, source_file: str) -> str | None:
    """Resolve a local URL against its referring file; return a site path."""
    reference = unquote(reference.strip())
    if not reference or _is_external(reference):
        return None
    parsed = urlsplit(reference)
    path = parsed.path
    if not path:
        return None
    if path.startswith("/"):
        resolved = posixpath.normpath(path.lstrip("/"))
    else:
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source_file), path))
    if resolved in ("", "."):
        resolved = "index.html"
    if resolved.endswith("/"):
        resolved += "index.html"
    if resolved == ".." or resolved.startswith("../"):
        raise ValueError(f"Référence locale hors du site : {reference!r} depuis {source_file}")
    return resolved


class PageParser(HTMLParser):
    def __init__(self, source_file: str):
        super().__init__(convert_charrefs=True)
        self.source_file = source_file
        self.required_resources: set[str] = set()
        self.navigation: set[str] = set()
        self.inline_scripts: list[str] = []
        self.inline_styles: list[str] = []
        self._script = False
        self._style = False

    def handle_starttag(self, tag, attrs):
        values = {key.lower(): value for key, value in attrs if value is not None}
        rels = set(values.get("rel", "").lower().split())
        for attr in ("src", "poster", "data"):
            if values.get(attr):
                self.required_resources.add(values[attr])
        if tag == "link" and rels.intersection(LINK_REL_RESOURCES) and values.get("href"):
            self.required_resources.add(values["href"])
        if tag == "a" and values.get("href"):
            self.navigation.add(values["href"])
        if values.get("srcset"):
            for candidate in values["srcset"].split(","):
                candidate = candidate.strip().split()
                if candidate:
                    self.required_resources.add(candidate[0])
        if values.get("style"):
            self.inline_styles.append(values["style"])
        if tag == "script" and not values.get("src"):
            self._script = True
        if tag == "style":
            self._style = True

    def handle_endtag(self, tag):
        if tag == "script":
            self._script = False
        elif tag == "style":
            self._style = False

    def handle_data(self, data):
        if self._script:
            self.inline_scripts.append(data)
        if self._style:
            self.inline_styles.append(data)


def discover_precache_urls(site_root: Path) -> list[str]:
    """Collect every HTML page and its statically discoverable local dependencies."""
    site_root = Path(site_root)
    existing = {
        path.relative_to(site_root).as_posix()
        for path in site_root.rglob("*")
        if path.is_file() and not any(part in EXCLUDED_DIRS for part in path.relative_to(site_root).parts)
    }
    html_pages = sorted(path for path in existing if path.lower().endswith((".html", ".htm")))
    included: set[str] = {".", "index.html"}
    pending = list(html_pages)
    css_pending: list[str] = []
    js_pending: list[str] = []
    inline_scripts: list[tuple[str, str]] = []
    inline_styles: list[tuple[str, str]] = []

    def add_reference(reference: str, source: str, *, required: bool) -> None:
        resolved = _resolve(reference, source)
        if resolved is None:
            return
        if resolved not in existing:
            # Navigation links may intentionally point to future or external content.
            if required:
                raise ValueError(f"Ressource locale introuvable ou casse incorrecte : {reference!r} depuis {source}")
            return
        included.add(resolved)
        suffix = Path(resolved).suffix.lower()
        if suffix in (".css",):
            css_pending.append(resolved)
        elif suffix in (".js", ".mjs"):
            js_pending.append(resolved)

    # Every published HTML page remains available offline, including secondary exercises.
    included.update(html_pages)
    for page in html_pages:
        parser = PageParser(page)
        parser.feed((site_root / page).read_text(encoding="utf-8"))
        inline_scripts.extend((page, item) for item in parser.inline_scripts)
        inline_styles.extend((page, item) for item in parser.inline_styles)
        for reference in parser.required_resources:
            add_reference(reference, page, required=True)
        for reference in parser.navigation:
            # Anchor links are navigation, not necessarily a required asset.
            add_reference(reference, page, required=False)

    # Follow local CSS, JS and their transitive static dependencies.
    processed_css: set[str] = set()
    processed_js: set[str] = set()
    while css_pending or js_pending:
        while css_pending:
            css_file = css_pending.pop()
            if css_file in processed_css:
                continue
            processed_css.add(css_file)
            content = (site_root / css_file).read_text(encoding="utf-8")
            refs = [match.group(1) for match in CSS_URL.finditer(content)]
            refs.extend(match.group(1) for match in CSS_IMPORT.finditer(content))
            for reference in refs:
                add_reference(reference, css_file, required=True)
        while js_pending:
            js_file = js_pending.pop()
            if js_file in processed_js:
                continue
            processed_js.add(js_file)
            content = (site_root / js_file).read_text(encoding="utf-8")
            for pattern in JS_REFERENCE_PATTERNS:
                for match in pattern.finditer(content):
                    add_reference(match.group(1), js_file, required=True)

    for source, content in inline_styles:
        for pattern in (CSS_URL, CSS_IMPORT):
            for match in pattern.finditer(content):
                add_reference(match.group(1), source, required=True)
    for source, content in inline_scripts:
        for pattern in JS_REFERENCE_PATTERNS:
            for match in pattern.finditer(content):
                add_reference(match.group(1), source, required=True)

    # The web-app manifest can reference icons independently of HTML markup.
    manifest_path = site_root / "manifest.webmanifest"
    if manifest_path.is_file():
        included.add("manifest.webmanifest")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for icon in manifest.get("icons", []):
            add_reference(icon["src"], "manifest.webmanifest", required=True)

    return ["."] + [f"./{path}" for path in sorted(included - {".", "index.html"}) if path != "index.html"] + ["./index.html"]


def build_site(root: Path = ROOT, output: Path = OUTPUT) -> list[str]:
    root = Path(root)
    output = Path(output)
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    for source in root.rglob("*"):
        if not source.is_file():
            continue
        relative = source.relative_to(root)
        if any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    urls = discover_precache_urls(output)
    worker_path = output / "sw.js"
    worker = worker_path.read_text(encoding="utf-8")
    if worker.count("__BUILD_ID__") != 1 or worker.count("__PRECACHE_URLS__") != 1:
        raise SystemExit("sw.js doit contenir exactement un marqueur __BUILD_ID__ et __PRECACHE_URLS__.")
    worker = worker.replace("__BUILD_ID__", build_identifier())
    worker = worker.replace("__PRECACHE_URLS__", json.dumps(urls, ensure_ascii=False, indent=2))
    worker_path.write_text(worker, encoding="utf-8")
    print(f"Artefact GitHub Pages préparé : {len(urls)} entrées hors connexion.")
    return urls


if __name__ == "__main__":
    build_site()
