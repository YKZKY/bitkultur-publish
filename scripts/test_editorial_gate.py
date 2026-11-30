import unittest, tempfile, json, hashlib
from pathlib import Path
from editorial_gate import check, LANG, sha, blob
class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        (self.root/"editorial/reviews").mkdir(parents=True)
        (self.root/"editorial/legacy-baseline.json").write_text(json.dumps({"files":{}}))
        self.review={"slug":"sample","decision":"PASS","reviewer":"TEST FIXTURE ONLY","reviewed_at":"2026-11-30","source_review":"Fixture source","sources":["https://example.org/source"],"sections":[{"id":"s1","coverage":"Fixture concept","languages":{}}],"sha256":{},"lexicon_sha256":{},"lexicon":{}}
        links="".join('<a href="/'+f+'/sample/">language</a>' for f in LANG.values())
        for lang,folder in LANG.items():
            p=self.root/folder/"sample/index.html"; p.parent.mkdir(parents=True)
            lex=self.root/lang/"lexikon/index.html"; lex.parent.mkdir(parents=True)
            lex.write_text('<html lang="'+lang+'"><section id="term">Term</section></html>')
            p.write_text('<html lang="'+lang+'"><h2 id="s1">Heading</h2><p>Fixture evidence</p>'+links+'<a href="/'+lang+'/lexikon/#term">Term</a><a href="https://example.org/source">Source</a></html>')
            self.review["sha256"][lang]=sha(p); self.review["lexicon_sha256"][lang]=sha(lex); self.review["lexicon"][lang]=["term"]
            self.review["sections"][0]["languages"][lang]={"decision":"PASS","notes":"Fixture only","excerpt":"Fixture evidence"}
        self.save()
    def save(self): (self.root/"editorial/reviews/sample.json").write_text(json.dumps(self.review))
    def tearDown(self): self.tmp.cleanup()
    def test_complete(self): self.assertEqual(check(self.root),[])
    def test_missing_language(self):
        (self.root/"de/artikel/sample/index.html").unlink()
        self.assertTrue(any("missing de" in x for x in check(self.root)))
    def test_missing_review(self):
        (self.root/"editorial/reviews/sample.json").unlink()
        self.assertTrue(check(self.root))
    def test_changed_text(self):
        p=self.root/"en/articles/sample/index.html"; p.write_text(p.read_text().replace("Fixture evidence","Short"))
        self.assertTrue(any("stale review hash" in x for x in check(self.root)))
    def test_missing_source(self):
        p=self.root/"ru/cikkek/sample/index.html"; p.write_text(p.read_text().replace("https://example.org/source","https://example.org/other")); self.review["sha256"]["ru"]=sha(p); self.save()
        self.assertTrue(any("missing sources" in x for x in check(self.root)))
    def test_missing_section(self):
        p=self.root/"en/articles/sample/index.html"; p.write_text(p.read_text().replace('id="s1"','id="wrong"')); self.review["sha256"]["en"]=sha(p); self.save()
        self.assertTrue(any("section sequence" in x for x in check(self.root)))
    def test_missing_lexicon(self):
        p=self.root/"de/lexikon/index.html"; p.write_text('<html lang="de"></html>'); self.review["lexicon_sha256"]["de"]=sha(p); self.save()
        self.assertTrue(any("missing glossary link" in x for x in check(self.root)))
    def test_missing_semantic_evidence(self):
        self.review["sections"][0]["languages"]["en"]["excerpt"]="absent"; self.save()
        self.assertTrue(any("evidence missing" in x for x in check(self.root)))
    def test_baseline_unchanged(self):
        files={str(p.relative_to(self.root)):blob(p) for f in LANG.values() for p in (self.root/f).glob("*/index.html")}
        (self.root/"editorial/legacy-baseline.json").write_text(json.dumps({"files":files}))
        (self.root/"editorial/reviews/sample.json").unlink()
        self.assertEqual(check(self.root),[])
if __name__=="__main__": unittest.main()
