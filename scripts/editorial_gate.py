import hashlib, json, re, sys, subprocess
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote

LANG = {"hu":"hu/cikkek","en":"en/articles","ru":"ru/cikkek","de":"de/artikel"}
class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids=[]; self.links=[]; self.sections=[]; self.sources=[]; self.lang=None; self.heading=False; self.current=None
        self.feed(path.read_text(encoding="utf-8"))
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if "id" in a: self.ids.append(a["id"])
        if tag=="html": self.lang=a.get("lang")
        if tag=="h2":
            self.current={"id":a.get("id"),"text":""}; self.sections.append(self.current); self.heading=True
        if tag=="a" and "href" in a: self.links.append(a["href"])
    def handle_endtag(self,tag):
        if tag=="h2": self.heading=False
    def handle_data(self,data):
        if self.current is not None: self.current["text"]+=data
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    data=p.read_bytes()
    return hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()
def check(root):
    errors=[]
    def require(ok,msg):
        if not ok: errors.append(msg)
    baseline=json.loads((root/"editorial/legacy-baseline.json").read_text())["files"]
    current={str(p.relative_to(root)):p for folder in LANG.values() for p in (root/folder).glob("*/index.html")}
    for p in baseline: require(p in current,"Existing publication removed: "+p)
    changed={p for p,f in current.items() if baseline.get(p)!=blob(f)}
    slugs={Path(p).parent.name for p in changed}
    for slug in sorted(slugs):
        reviewfile=root/"editorial/reviews"/(slug+".json")
        if not reviewfile.is_file():
            errors.append("Missing documented editorial review: "+slug); continue
        try:
            rev=json.loads(reviewfile.read_text())
            require(rev.get("slug")==slug,slug+": review slug")
            require(rev.get("decision")=="PASS" and bool(rev.get("reviewer","").strip()) and bool(rev.get("reviewed_at","").strip()),slug+": professional reviewer and PASS required")
            sections=rev["sections"]; ids=[x["id"] for x in sections]
            require(bool(ids) and len(ids)==len(set(ids)),slug+": unique section IDs required")
            sources=rev["sources"]; require(bool(sources) and len(sources)==len(set(sources)) and all(urlsplit(s).scheme=="https" for s in sources),slug+": primary sources required")
            require(bool(rev.get("source_review","").strip()),slug+": source review evidence required")
            terms=rev["lexicon"]; require(isinstance(terms,dict) and set(terms)==set(LANG),slug+": four lexicon mappings required")
            for lang,folder in LANG.items():
                p=root/folder/slug/"index.html"; lex=root/lang/"lexikon/index.html"
                if not p.is_file(): errors.append(slug+": missing "+lang); continue
                page=Page(p); glossary=Page(lex)
                require(page.lang==lang,slug+": incorrect language "+lang)
                require(sha(p)==rev["sha256"][lang],slug+": stale review hash "+lang)
                require([x["id"] for x in page.sections]==ids,slug+": section sequence mismatch "+lang)
                require(len(page.ids)==len(set(page.ids)),slug+": duplicate IDs "+lang)
                require(len(glossary.ids)==len(set(glossary.ids)),slug+": duplicate glossary IDs "+lang)
                require(sha(lex)==rev["lexicon_sha256"][lang],slug+": stale glossary review "+lang)
                require(set(sources)=={x for x in page.links if x in sources},slug+": missing sources "+lang)
                for other,otherfolder in LANG.items():
                    require("/"+otherfolder+"/"+slug+"/" in page.links,slug+": missing language link "+other+" on "+lang)
                for term in terms[lang]:
                    require(term in glossary.ids and "/"+lang+"/lexikon/#"+term in page.links,slug+": missing glossary link "+lang+"/"+term)
                require(bool(terms[lang]) or bool(rev.get("no_new_terms_reason","").strip()),slug+": glossary review required "+lang)
                for href in page.links:
                    u=urlsplit(href)
                    if u.scheme or u.netloc: continue
                    dest=(root/unquote(u.path.lstrip("/"))) if u.path.startswith("/") else (p.parent/unquote(u.path)) if u.path else p
                    if dest.is_dir(): dest=dest/"index.html"
                    require(dest.is_file(),slug+": broken internal link "+href)
                    if dest.is_file() and u.fragment and dest.suffix==".html":
                        require(unquote(u.fragment) in Page(dest).ids,slug+": missing anchor "+href)
                for section,actual in zip(sections,page.sections):
                    proof=section["languages"][lang]
                    require(proof.get("decision")=="PASS" and bool(proof.get("notes","").strip()),slug+": missing semantic review "+lang+"/"+section["id"])
                    require(bool(proof.get("excerpt","").strip()) and " ".join(proof["excerpt"].split()) in " ".join(actual["text"].split()),slug+": evidence missing from section "+lang+"/"+section["id"])
                    require(bool(section.get("coverage","").strip()),slug+": missing coverage description "+section["id"])
        except (KeyError,TypeError,ValueError,OSError,AttributeError) as e:
            errors.append(slug+": invalid review: "+str(e))
    return errors
if __name__=="__main__":
    errors=check(Path(sys.argv[1] if len(sys.argv)>1 else ".").resolve())
    for error in errors: print("FAIL:",error)
    print("Editorial gate:", "FAIL" if errors else "PASS")
    sys.exit(bool(errors))
