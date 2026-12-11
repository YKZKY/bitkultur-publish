import json
import tempfile
import unittest
from pathlib import Path
from editorial_gate import check, LANG, HOST, Page, sha, blob, text_hash

class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "editorial/reviews").mkdir(parents=True)
        self.baseline = self.root / "editorial/legacy-baseline.json"
        self.baseline.write_text(json.dumps({"files": {}}))
        self.paths = {lang: folder + "/sample/index.html" for lang, folder in LANG.items()}
        self.review = {
            "publication_id": "sample", "reference_language": "hu", "decision": "PASS",
            "reviewer": "Fixture reviewer", "reviewed_at": "2026-11-30T06:00:00Z",
            "review_method": "Synthetic test fixture, never published",
            "paths": self.paths, "sha256": {}, "lexicon": {},
            "lexicon_review": "Fixture has one definition per language",
            "sources": [{"url": "https://example.org/source", "institution": "Fixture institution",
                "title": "Fixture source", "date": "2026-11-30", "verification": "Fixture evidence",
                "verified_at": "2026-11-30T06:00:00Z"}],
            "sections": [{"id": ident, "coverage": [{"id": "unit", "claim": "Fixture claim",
                "languages": {l: {"decision": "PASS", "notes": "Fixture check", "excerpt": excerpt} for l in LANG}}]}
                for ident, excerpt in [("s1", "Fixture evidence"), ("sources", "Source")]]
        }
        links = "".join('<a href="/' + f + '/sample/">language</a>' for f in LANG.values())
        alternates = "".join('<link rel="alternate" hreflang="' + l + '" href="https://' + HOST + '/' + f + '/sample/">'
                             for l, f in LANG.items())
        for lang, folder in LANG.items():
            p = self.root / self.paths[lang]
            p.parent.mkdir(parents=True)
            lex = self.root / lang / "lexikon/index.html"
            lex.parent.mkdir(parents=True)
            lex.write_text('<html lang="' + lang + '"><section id="term"><h3>Term</h3><p>Definition</p></section></html>')
            p.write_text('<html lang="' + lang + '"><head><link rel="canonical" href="https://' + HOST + '/' +
                         folder + '/sample/">' + alternates + '</head><body>' + links +
                         '<article><h2 id="s1">Heading</h2><p>Fixture evidence</p><a href="/' + lang +
                         '/lexikon/#term">Term</a><h2 id="sources">Sources</h2><a href="https://example.org/source">Source</a></article></body></html>')
            self.review["sha256"][lang] = sha(p)
            self.review["lexicon"][lang] = {"concept": {"id": "term", "sha256": text_hash(Page(lex).id_text["term"]), "review_note": "Fixture definition"}}
        self.save()

    def save(self):
        (self.root / "editorial/reviews/sample.json").write_text(json.dumps(self.review))

    def result(self):
        return check(self.root, expected_baseline_blob=None)

    def edit(self, lang, old, new, refresh=False):
        p = self.root / self.paths[lang]
        p.write_text(p.read_text().replace(old, new))
        if refresh:
            self.review["sha256"][lang] = sha(p)
            self.save()

    def tearDown(self):
        self.tmp.cleanup()

    def simple_approval(self):
        import hashlib
        (self.root / "editorial/reviews/sample.json").unlink()
        fields = {"publication": "sample", "decision": "PASS", "reviewer": "Fixture reviewer",
                  "reviewed_at": "2026-11-30T06:00:00Z",
                  "content_review": "Fixture only; all language content checked",
                  "source_review": "Fixture source checked",
                  "lexicon_review": "Fixture definition checked"}
        for lang in LANG:
            fields["sha256_" + lang] = sha(self.root / self.paths[lang])
            definition = Page(self.root / lang / "lexikon/index.html").id_text["term"]
            fields["lexicon_sha256_" + lang] = hashlib.sha256(
                ("term:" + text_hash(definition)).encode("utf-8")).hexdigest()
        path = self.root / "editorial/reviews/sample.txt"
        path.write_text("\n".join(k + ": " + v for k, v in fields.items()) + "\n")
        return path

    def test_simple_approval_complete(self):
        self.simple_approval()
        self.assertEqual(self.result(), [])

    def test_simple_approval_stale(self):
        self.simple_approval()
        self.edit("en", "Fixture evidence", "Changed")
        self.assertTrue(any("stale review hash" in x for x in self.result()))

    def test_simple_approval_missing_reviewer(self):
        p = self.simple_approval()
        p.write_text(p.read_text().replace("reviewer: Fixture reviewer", "reviewer:"))
        self.assertTrue(any("identified professional reviewer" in x for x in self.result()))

    def test_simple_approval_stale_definition(self):
        self.simple_approval()
        p = self.root / "de/lexikon/index.html"
        p.write_text(p.read_text().replace("Definition", "Changed"))
        self.assertTrue(any("stale glossary review hash" in x for x in self.result()))

    def test_simple_approval_missing_language(self):
        self.simple_approval()
        (self.root / self.paths["de"]).unlink()
        self.assertTrue(any("missing de article" in x for x in self.result()))

    def test_owner_release_missing_language(self):
        (self.root / "editorial/reviews/sample.json").unlink()
        (self.root / self.paths["de"]).unlink()
        self.assertTrue(any("missing de article" in x for x in self.result()))

    def staged_release(self, languages):
        (self.root / "editorial/reviews/sample.json").unlink()
        folder = self.root / "editorial/releases"
        folder.mkdir()
        (folder / "sample.json").write_text(json.dumps({"publication_id": "sample", "languages": languages}))
        for lang in LANG:
            if lang not in languages:
                (self.root / self.paths[lang]).unlink()
            else:
                p = self.root / self.paths[lang]
                content = p.read_text()
                for other in LANG:
                    if other not in languages:
                        url = "/" + LANG[other] + "/sample/"
                        content = content.replace('<a href="' + url + '">language</a>', '')
                        content = content.replace('<link rel="alternate" hreflang="' + other + '" href="https://' + HOST + url + '">', '')
                p.write_text(content)

    def test_explicit_hungarian_only_release(self):
        self.staged_release(["hu"])
        self.assertEqual(self.result(), [])

    def test_staged_release_missing_declared_file(self):
        self.staged_release(["hu", "en"])
        (self.root / self.paths["en"]).unlink()
        self.assertTrue(any("invalid staged release" in x for x in self.result()))

    def test_staged_release_broken_link(self):
        self.staged_release(["hu"])
        self.edit("hu", "</article>", '<a href="/missing/">Broken</a></article>')
        self.assertTrue(any("broken local reference" in x for x in self.result()))

    def test_staged_release_extra_hreflang(self):
        self.staged_release(["hu"])
        self.edit("hu", "</head>", '<link rel="alternate" hreflang="en" href="https://lrn.bitcultur.com/en/articles/sample/"></head>')
        self.assertTrue(any("hreflang must match" in x for x in self.result()))

    def test_complete(self):
        self.assertEqual(self.result(), [])

    def test_missing_language(self):
        (self.root / self.paths["de"]).unlink()
        self.assertTrue(any("missing de article" in x for x in self.result()))

    def test_owner_release_without_review(self):
        (self.root / "editorial/reviews/sample.json").unlink()
        self.assertEqual(self.result(), [])

    def test_changed_text(self):
        self.edit("en", "Fixture evidence", "Short")
        self.assertTrue(any("stale review hash" in x for x in self.result()))

    def test_missing_source(self):
        self.edit("ru", "https://example.org/source", "https://example.org/other", True)
        self.assertTrue(any("source list mismatch" in x for x in self.result()))

    def test_extra_source(self):
        self.edit("ru", "</article>", '<a href="https://example.org/extra">Extra</a></article>', True)
        self.assertTrue(any("source list mismatch" in x for x in self.result()))

    def test_missing_section(self):
        self.edit("en", 'id="s1"', 'id="wrong"', True)
        self.assertTrue(any("section sequence" in x for x in self.result()))

    def test_missing_lexicon(self):
        p = self.root / "de/lexikon/index.html"
        p.write_text('<html lang="de"></html>')
        self.assertTrue(any("missing glossary definition" in x for x in self.result()))

    def test_duplicate_lexicon_id(self):
        p = self.root / "de/lexikon/index.html"
        p.write_text(p.read_text().replace("</html>", '<section id="term">duplicate</section></html>'))
        self.assertTrue(any("Duplicate glossary IDs" in x for x in self.result()))

    def test_unrelated_lexicon_addition(self):
        p = self.root / "de/lexikon/index.html"
        p.write_text(p.read_text().replace("</html>", '<section id="new">New unrelated definition</section></html>'))
        self.assertEqual(self.result(), [])

    def test_missing_semantic_evidence(self):
        self.review["sections"][0]["coverage"][0]["languages"]["en"]["excerpt"] = "absent"
        self.save()
        self.assertTrue(any("evidence missing" in x for x in self.result()))

    def test_missing_language_evidence(self):
        del self.review["sections"][0]["coverage"][0]["languages"]["ru"]
        self.save()
        self.assertTrue(any("four-language content evidence" in x for x in self.result()))

    def test_broken_internal_link(self):
        self.edit("en", "</article>", '<a href="/missing/">Broken</a></article>', True)
        self.assertTrue(any("broken local reference" in x for x in self.result()))

    def test_missing_approval(self):
        self.review["reviewer"] = ""
        self.save()
        self.assertTrue(any("identified professional reviewer" in x for x in self.result()))

    def test_baseline_unchanged(self):
        files = {path: blob(self.root / path) for path in self.paths.values()}
        self.baseline.write_text(json.dumps({"files": files}))
        (self.root / "editorial/reviews/sample.json").unlink()
        self.assertEqual(self.result(), [])
        self.edit("en", "Fixture evidence", "Changed")
        self.assertEqual(self.result(), [])

    def test_baseline_tamper(self):
        self.assertTrue(any("Legacy baseline modified" in x for x in check(self.root, "invalid")))

    def test_unregistered_html(self):
        p = self.root / "en/unregistered.html"
        p.write_text("<html>Hidden incomplete article</html>")
        self.assertTrue(any("Unregistered publication path" in x for x in self.result()))

if __name__ == "__main__":
    unittest.main()
