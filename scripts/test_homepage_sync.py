"""Regression tests for deterministic multilingual homepage generation."""
import json
import tempfile
import unittest
from pathlib import Path
from sync_homepages import FOLDERS, HOMEPAGES, START, END, regenerate, published_date
from validate_homepages import check


class HomepageSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for lang, folder in FOLDERS.items():
            (self.root / lang / folder / "digital-bonds").mkdir(parents=True)
            (self.root / lang / folder / "digital-dollar-us-debt").mkdir(parents=True)
            label = "publikaciok" if lang == "hu" else "publications"
            (self.root / lang / "index.html").write_text(
                '<html lang="' + lang + '"><section class="section" id="' + label + '">'
                'Articles</section></html>', encoding="utf-8")
            for slug, day in (("digital-bonds", "30"), ("digital-dollar-us-debt", "29")):
                url = f"/{lang}/{folder}/{slug}/"
                obj = {"@context": "https://schema.org", "@type": "Article",
                       "headline": f"{lang}-{slug}", "datePublished": f"2026-11-{day}"}
                source = ('<html lang="' + lang + '"><head><meta name="description" '
                          'content="A short summary"><link rel="canonical" '
                          'href="https://lrn.bitcultur.com' + url + '">'
                          '<script type="application/ld+json">' + json.dumps(obj) +
                          '</script></head><body><article>Text</article></body></html>')
                (self.root / lang / folder / slug / "index.html").write_text(source, encoding="utf-8")

        (self.root / "index.html").write_text(
            '<html lang="en"><section class="section" id="publications">Articles</section></html>',
            encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_all_languages_regenerate_idempotently(self):
        for lang in HOMEPAGES:
            path, old, updated, count, new = regenerate(self.root, lang)
            self.assertEqual((count, new), (2, 2))
            self.assertEqual(updated.count(START), 1)
            self.assertEqual(updated.count(END), 1)
            path.write_text(updated, encoding="utf-8")
            _, previous, repeated, _, _ = regenerate(self.root, lang)
            self.assertEqual(previous, repeated)
        self.assertEqual(check(self.root), [])

    def test_root_tracks_future_publication(self):
        path, _, updated, _, _ = regenerate(self.root, "root")
        path.write_text(updated, encoding="utf-8")
        folder = self.root / "en/articles/future-article"
        folder.mkdir()
        original = (self.root / "en/articles/digital-bonds/index.html").read_text(encoding="utf-8")
        (folder / "index.html").write_text(original.replace("digital-bonds", "future-article").replace("2026-11-30", "2026-12-01"), encoding="utf-8")
        _, _, updated, count, new = regenerate(self.root, "root")
        self.assertEqual((count, new), (3, 3))
        self.assertIn('/en/articles/future-article/', updated)
        self.assertLess(updated.index('/en/articles/future-article/'), updated.index('/en/articles/digital-bonds/'))

    def test_localized_dates(self):
        self.assertEqual(published_date("2026-11-30", "hu"), "2026. november 30.")
        self.assertEqual(published_date("2026-11-30", "en"), "30 November 2026")
        self.assertEqual(published_date("2026-11-30", "de"), "30. November 2026")
        self.assertEqual(published_date("2026-11-30", "ru"), "30 ноября 2026 года")

    def test_catches_missing_article_link(self):
        for lang in HOMEPAGES:
            path, _, updated, _, _ = regenerate(self.root, lang)
            path.write_text(updated, encoding="utf-8")
        page = self.root / "hu/index.html"
        page.write_text(page.read_text(encoding="utf-8").replace(
            '/hu/cikkek/digital-dollar-us-debt/', '/hu/cikkek/missing/'), encoding="utf-8")
        self.assertTrue(any("hu/digital-dollar-us-debt" in error for error in check(self.root)))


if __name__ == "__main__":
    unittest.main()
