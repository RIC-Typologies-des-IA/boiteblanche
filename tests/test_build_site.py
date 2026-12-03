import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_site.py"
SPEC = importlib.util.spec_from_file_location("build_site", SCRIPT)
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)


class PrecacheDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "index.html").write_text(
            '<link rel="stylesheet" href="css/site.css">'
            '<img src="images/first.png"><script src="js/app.js"></script>'
            '<a href="lesson/page.html">Lesson</a>', encoding="utf-8"
        )
        (self.root / "css").mkdir()
        (self.root / "css/site.css").write_text(
            '@import "nested/theme.css"; body{background:url("../images/bg.svg")}', encoding="utf-8"
        )
        (self.root / "css/nested").mkdir()
        (self.root / "css/nested/theme.css").write_text(
            '.x{background-image:url("../../images/theme.png")}', encoding="utf-8"
        )
        (self.root / "js").mkdir()
        (self.root / "js/app.js").write_text(
            'import "./module.js"; fetch("../data.json");', encoding="utf-8"
        )
        (self.root / "js/module.js").write_text("export const ready = true;", encoding="utf-8")
        (self.root / "lesson").mkdir()
        (self.root / "lesson/page.html").write_text(
            '<img src="../images/lesson.png">', encoding="utf-8"
        )
        (self.root / "images").mkdir()
        for name in ("first.png", "bg.svg", "theme.png", "lesson.png"):
            (self.root / "images" / name).write_bytes(b"fixture")
        (self.root / "data.json").write_text("{}", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_discovers_transitive_html_css_and_js_dependencies(self):
        urls = BUILD.discover_precache_urls(self.root)
        for expected in (
            "./index.html", "./lesson/page.html", "./css/site.css",
            "./css/nested/theme.css", "./images/first.png", "./images/bg.svg",
            "./images/theme.png", "./images/lesson.png", "./js/app.js",
            "./js/module.js", "./data.json"
        ):
            self.assertIn(expected, urls)

    def test_removed_reference_removes_asset_from_inventory(self):
        (self.root / "index.html").write_text("<h1>Empty</h1>", encoding="utf-8")
        urls = BUILD.discover_precache_urls(self.root)
        self.assertNotIn("./images/first.png", urls)

    def test_missing_required_resource_fails_closed(self):
        (self.root / "index.html").write_text('<img src="images/missing.png">', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "introuvable"):
            BUILD.discover_precache_urls(self.root)

    def test_wrong_case_fails_on_case_sensitive_paths(self):
        (self.root / "index.html").write_text('<img src="images/FIRST.png">', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "casse incorrecte"):
            BUILD.discover_precache_urls(self.root)

    def test_external_resources_are_not_precached(self):
        (self.root / "index.html").write_text(
            '<script src="https://cdn.example.test/app.js"></script>'
            '<img src="data:image/png;base64,AAAA">', encoding="utf-8"
        )
        urls = BUILD.discover_precache_urls(self.root)
        self.assertFalse(any("cdn.example" in url or "data:" in url for url in urls))

    def test_duplicate_references_are_deduplicated(self):
        (self.root / "index.html").write_text(
            '<img src="images/first.png"><img src="images/first.png">', encoding="utf-8"
        )
        urls = BUILD.discover_precache_urls(self.root)
        self.assertEqual(len(urls), len(set(urls)))


if __name__ == "__main__":
    unittest.main()
