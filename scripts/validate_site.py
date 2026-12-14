#!/usr/bin/env python3
"""Validate the static Boîte Blanche site and its generated offline inventory."""
import json
import re
import sys
from pathlib import Path

from build_site import discover_precache_urls

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
assert manifest["start_url"] == "./"
assert manifest["scope"] == "./"
for icon in manifest["icons"]:
    assert (ROOT / icon["src"].removeprefix("./")).is_file(), icon["src"]

service_worker = (ROOT / "sw.js").read_text(encoding="utf-8")
for required in ("index.html", "css/style_v0.css", "sw.js", "manifest.webmanifest",
                "feux_tricolores/indexFeux.html", "vendor/chart.js/chart.umd.min.js",
                "vendor/chart.js/LICENSE.md"):
    assert (ROOT / required).is_file(), required

traffic_lights = (ROOT / "feux_tricolores/indexFeux.html").read_text(encoding="utf-8")
assert "../vendor/chart.js/chart.umd.min.js" in traffic_lights
assert "cdn.jsdelivr.net/npm/chart.js" not in traffic_lights

if ROOT.name == "dist":
    assert "__BUILD_ID__" not in service_worker, "Unexpanded service-worker build ID"
    assert "__PRECACHE_URLS__" not in service_worker, "Unexpanded precache inventory"
    assert re.search(r'const CACHE_NAME = "boite-blanche-[a-zA-Z0-9_-]+";', service_worker)
    match = re.search(r"const PRECACHE_URLS = (\[.*?\]);", service_worker, re.S)
    assert match, "Generated PRECACHE_URLS not found"
    generated = json.loads(match.group(1))
    expected = discover_precache_urls(ROOT)
    assert generated == expected, "Generated precache is stale or not deterministic"
    assert len(generated) == len(set(generated)), "Duplicate precache entries"
    for url in generated:
        if url == ".":
            continue
        path = ROOT / url.removeprefix("./")
        assert path.is_file(), f"Missing generated resource: {url}"
        # Path existence on a case-sensitive filesystem is intentional.
else:
    assert service_worker.count("__BUILD_ID__") == 1
    assert service_worker.count("__PRECACHE_URLS__") == 1

assert 'event.request.mode === "navigate"' in service_worker
assert 'cache: "reload"' in service_worker
assert 'cache.match(event.request)' in service_worker

print(f"Validated manifest, service worker and offline inventory in {ROOT}.")
