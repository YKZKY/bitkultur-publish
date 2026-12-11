"""Fail-closed structural and evidence gate. Semantic judgments remain editorial."""
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote

LANG = {"hu": "hu/cikkek", "en": "en/articles", "ru": "ru/cikkek", "de": "de/artikel"}
HOST = "lrn.bitcultur.com"
BASELINE_BLOB = "7cbc5447348d67c8616e19fae7d03666514ae370"
VOID = set("area base br col embed hr img input link meta param source track wbr".split())
BLOCK = set("article section div p h1 h2 h3 h4 h5 h6 li ul ol blockquote br hr td th table".split())

def norm(text):
    return " ".join(text.split())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()

def text_hash(text):
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()

def article_path(lang, value):
    return isinstance(value, str) and bool(re.fullmatch(
        re.escape(LANG[lang]) + r"/[a-z0-9][a-z0-9_-]*/index\.html", value))

def public_path(path):
    return "/" + path.removesuffix("index.html")

def nonempty(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip().lower() not in {
        "todo", "tbd", "pending", "placeholder", "n/a", "pass"
    }

def timestamp(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is not None
    except (ValueError, TypeError, AttributeError):
        return False

class Page(HTMLParser):
    def __init__(self, path=None, html=None):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.id_text = {}
        self.links = []
        self.references = []
        self.article_links = []
        self.sections = []
        self.lang = None
        self.canonical = None
        self.alternates = {}
        self.article_depth = 0
        self.article_count = 0
        self.current = None
        self.stack = []
        self.visible = []
        self.feed(html if html is not None else path.read_text(encoding="utf-8"))
        self.close()

    def add_text(self, text):
        if any(tag in ("script", "style", "template") for tag, _ in self.stack):
            return
        self.visible.append(text)
        if self.article_depth and self.current is not None:
            self.current["text"] += text
        for _, ident in self.stack:
            if ident:
                self.id_text[ident] = self.id_text.get(ident, "") + text

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        ident = a.get("id")
        if ident:
            self.ids.append(ident)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "article":
            self.article_depth += 1
            self.article_count += 1
        if tag == "h2" and self.article_depth:
            self.current = {"id": ident, "text": "", "links": []}
            self.sections.append(self.current)
        if tag not in VOID:
            self.stack.append((tag, ident))
        if tag in BLOCK:
            self.add_text(" ")
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
            self.references.append(a["href"])
            if self.article_depth:
                self.article_links.append(a["href"])
                if self.current is not None:
                    self.current["links"].append(a["href"])
        if tag == "link" and a.get("href"):
            self.references.append(a["href"])
            rel = (a.get("rel") or "").split()
            if "canonical" in rel:
                self.canonical = a["href"]
            if "alternate" in rel and a.get("hreflang"):
                self.alternates[a["hreflang"]] = a["href"]
        if tag in ("img", "script", "source", "iframe") and a.get("src"):
            self.references.append(a["src"])

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in BLOCK:
            self.add_text(" ")
        if tag == "article" and self.article_depth:
            self.article_depth -= 1
            if not self.article_depth:
                self.current = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.add_text(data)

    def fingerprint(self):
        return (self.lang, self.canonical, self.alternates, self.ids, self.links,
                self.references, norm("".join(self.visible)))

def glossary_anchor(href, lang):
    u = urlsplit(href)
    if u.scheme and (u.scheme != "https" or u.hostname != HOST):
        return None
    if u.netloc and u.hostname != HOST:
        return None
    if u.path.rstrip("/") == "/" + lang + "/lexikon" and u.fragment:
        return unquote(u.fragment)
    return None

def local_target(root, page_path, href):
    u = urlsplit(href)
    if u.scheme and (u.scheme != "https" or u.hostname != HOST):
        return None
    if u.netloc and u.hostname != HOST:
        return None
    if not u.path:
        return page_path, unquote(u.fragment)
    p = root / unquote(u.path).lstrip("/") if u.path.startswith("/") else page_path.parent / unquote(u.path)
    p = p.resolve()
    if not p.is_relative_to(root):
        raise ValueError("link escapes repository: " + href)
    if p.is_dir():
        p = p / "index.html"
    return p, unquote(u.fragment)

def check(root, expected_baseline_blob=BASELINE_BLOB):
    root = root.resolve()
    errors = []
    def require(ok, message):
        if not ok:
            errors.append(message)
    baseline_file = root / "editorial/legacy-baseline.json"
    try:
        require(expected_baseline_blob is None or blob(baseline_file) == expected_baseline_blob,
                "Legacy baseline modified without approved gate revision")
        baseline = json.loads(baseline_file.read_text(encoding="utf-8"))["files"]
        if not isinstance(baseline, dict):
            raise ValueError("baseline files must be an object")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return ["Invalid legacy baseline: " + str(exc)]

    current = {}
    for lang, folder in LANG.items():
        for p in (root / lang).rglob("*.html"):
            name = p.relative_to(root).as_posix()
            if name in {lang + "/index.html", lang + "/lexikon/index.html"}:
                continue
            if not article_path(lang, name):
                errors.append("Unregistered publication path: " + name)
            else:
                current[name] = p
    for name in baseline:
        require(name in current, "Existing publication removed: " + name)
    changed = {name for name, path in current.items() if baseline.get(name) != blob(path)}
    glossary_pages = {}
    for lang in LANG:
        try:
            p = Page(root / lang / "lexikon/index.html")
            glossary_pages[lang] = p
            require(p.lang == lang, "Wrong glossary language: " + lang)
            duplicates = [i for i, count in Counter(p.ids).items() if count > 1]
            require(not duplicates, "Duplicate glossary IDs " + lang + ": " + ", ".join(duplicates))
        except (OSError, ValueError) as exc:
            errors.append("Glossary unavailable " + lang + ": " + str(exc))

    claimed = {}
    cache = {}
    def local_links(page, path, label):
        for href in page.references:
            try:
                target = local_target(root, path, href)
                if target is None:
                    continue
                dest, fragment = target
                require(dest.is_file(), label + ": broken local reference " + href)
                if dest.is_file() and fragment and dest.suffix == ".html":
                    if dest not in cache:
                        cache[dest] = Page(dest)
                    require(fragment in cache[dest].ids, label + ": missing anchor " + href)
            except (OSError, ValueError) as exc:
                errors.append(label + ": " + str(exc))

    # Simple signed text approval: semantic judgment is editorial, not generated by CI.
    for reviewfile in sorted((root / "editorial/reviews").glob("*.txt")):
        name = reviewfile.stem
        try:
            fields = {}
            for line in reviewfile.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                key, value = line.split(":", 1)
                if key in fields:
                    raise ValueError("Duplicate approval field: " + key)
                fields[key] = value.strip()
            require(fields.get("publication") == name and fields.get("decision") == "PASS"
                    and nonempty(fields.get("reviewer")) and timestamp(fields.get("reviewed_at")),
                    name + ": identified professional reviewer, timestamp and PASS required")
            for key in ("content_review", "source_review", "lexicon_review"):
                require(nonempty(fields.get(key)), name + ": missing " + key)
            require(bool(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name)), name + ": invalid publication ID")
            sections_ref = sources_ref = glossary_count = None
            paths = {lang: folder + "/" + name + "/index.html" for lang, folder in LANG.items()}
            for lang, path_name in paths.items():
                label = name + "/" + lang
                require(path_name not in claimed, label + ": article claimed by multiple reviews")
                claimed[path_name] = name
                if path_name not in current:
                    errors.append(name + ": missing " + lang + " article: " + path_name)
                    continue
                path = current[path_name]
                page = Page(path)
                require(sha(path) == fields.get("sha256_" + lang), label + ": stale review hash")
                require(page.lang == lang and page.article_count == 1, label + ": wrong language or article structure")
                ids = [s["id"] for s in page.sections]
                require(bool(ids) and all(isinstance(i, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", i) for i in ids)
                        and len(ids) == len(set(ids)) and ids[-1] == "sources",
                        label + ": ordered unique section IDs ending in sources required")
                require(all(norm(s["text"]) for s in page.sections), label + ": empty section")
                require(len(page.ids) == len(set(page.ids)), label + ": duplicate HTML IDs")
                require(page.canonical == "https://" + HOST + public_path(path_name), label + ": canonical URL mismatch")
                for other, otherpath in paths.items():
                    url = public_path(otherpath)
                    require(url in page.links or "https://" + HOST + url in page.links,
                            label + ": missing language navigation " + other)
                    require(page.alternates.get(other) == "https://" + HOST + url, label + ": wrong hreflang " + other)
                source_section = next((s for s in page.sections if s["id"] == "sources"), None)
                sources = [h for h in source_section["links"] if urlsplit(h).scheme in ("http", "https")] if source_section else []
                require(bool(sources) and len(sources) == len(set(sources))
                        and all(urlsplit(s).scheme == "https" and urlsplit(s).hostname for s in sources),
                        label + ": unique HTTPS primary sources required")
                local_links(page, path, label)
                anchors = {anchor for h in page.article_links if (anchor := glossary_anchor(h, lang))}
                glossary = glossary_pages.get(lang)
                require(bool(anchors) or nonempty(fields.get("no_terms_reason")), label + ": glossary references required")
                for anchor in anchors:
                    require(glossary is not None and anchor in glossary.ids and bool(norm(glossary.id_text.get(anchor, ""))),
                            label + ": missing glossary definition " + anchor)
                glossary_text = "\n".join(anchor + ":" + text_hash(glossary.id_text.get(anchor, ""))
                                           for anchor in sorted(anchors)) if glossary is not None else ""
                require(hashlib.sha256(glossary_text.encode("utf-8")).hexdigest() == fields.get("lexicon_sha256_" + lang),
                        label + ": stale glossary review hash")
                if sections_ref is None:
                    sections_ref, sources_ref, glossary_count = ids, sources, len(anchors)
                else:
                    require(ids == sections_ref, label + ": section sequence mismatch")
                    require(sources == sources_ref, label + ": source list mismatch")
                    require(len(anchors) == glossary_count, label + ": glossary concept count mismatch")
        except (KeyError, TypeError, ValueError, OSError, AttributeError) as exc:
            errors.append(name + ": invalid simple review: " + str(exc))

    for reviewfile in sorted((root / "editorial/reviews").glob("*.json")):
        name = reviewfile.stem
        try:
            rev = json.loads(reviewfile.read_text(encoding="utf-8"))
            require(rev["publication_id"] == name, name + ": review identifier mismatch")
            require(rev["reference_language"] == "hu", name + ": Hungarian reference required")
            require(rev["decision"] == "PASS" and nonempty(rev["reviewer"]) and timestamp(rev["reviewed_at"]),
                    name + ": identified professional reviewer, timestamp and PASS required")
            require(nonempty(rev["review_method"]), name + ": actual professional review method required")
            paths = rev["paths"]
            require(set(paths) == set(LANG), name + ": exactly four language paths required")
            if set(paths) != set(LANG):
                continue
            if not all(article_path(lang, paths[lang]) for lang in LANG):
                errors.append(name + ": invalid language-specific paths")
                continue
            for lang, path in paths.items():
                require(path not in claimed, name + ": article claimed by multiple reviews: " + path)
                claimed[path] = name
            require(set(rev["sha256"]) == set(LANG), name + ": four document hashes required")
            sections = rev["sections"]
            ids = [s["id"] for s in sections]
            require(bool(ids) and all(isinstance(i, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", i) for i in ids)
                    and len(ids) == len(set(ids)) and ids[-1] == "sources",
                    name + ": ordered unique section IDs ending in sources required")
            source_records = rev["sources"]
            sources = [s["url"] for s in source_records]
            require(bool(sources) and len(sources) == len(set(sources))
                    and all(urlsplit(s).scheme == "https" and urlsplit(s).hostname for s in sources),
                    name + ": unique HTTPS primary sources required")
            for src in source_records:
                require(all(nonempty(src.get(k)) for k in ("institution", "title", "date", "verification"))
                        and timestamp(src.get("verified_at")), name + ": source verification record incomplete")
            terms = rev["lexicon"]
            require(set(terms) == set(LANG), name + ": four glossary mappings required")
            concept_sets = [set(terms[lang]) for lang in LANG]
            require(all(s == concept_sets[0] for s in concept_sets), name + ": glossary concept parity mismatch")
            require(bool(concept_sets[0]) or nonempty(rev.get("no_terms_reason")),
                    name + ": glossary review or explicit no-terms reason required")
            require(nonempty(rev["lexicon_review"]), name + ": semantic duplicate review required")
            for section in sections:
                units = section["coverage"]
                unit_ids = [u["id"] for u in units]
                require(bool(units) and len(unit_ids) == len(set(unit_ids))
                        and all(nonempty(i) for i in unit_ids),
                        name + ": content units required for " + section["id"])
                for unit in units:
                    require(nonempty(unit["claim"]) and set(unit["languages"]) == set(LANG),
                            name + ": four-language content evidence required for " + unit["id"])

            for lang, path_name in paths.items():
                label = name + "/" + lang
                if path_name not in current:
                    errors.append(name + ": missing " + lang + " article: " + path_name)
                    continue
                path = current[path_name]
                page = Page(path)
                require(page.lang == lang and page.article_count == 1, label + ": wrong language or article structure")
                require(sha(path) == rev["sha256"][lang], label + ": stale review hash")
                require([s["id"] for s in page.sections] == ids, label + ": section sequence mismatch")
                require(len(page.ids) == len(set(page.ids)), label + ": duplicate HTML IDs")
                require(page.canonical == "https://" + HOST + public_path(path_name), label + ": canonical URL mismatch")
                for other, otherpath in paths.items():
                    url = public_path(otherpath)
                    require(url in page.links or "https://" + HOST + url in page.links,
                            label + ": missing language navigation " + other)
                    require(page.alternates.get(other) == "https://" + HOST + url,
                            label + ": wrong hreflang " + other)
                source_section = next((s for s in page.sections if s["id"] == "sources"), None)
                actual_sources = [h for h in source_section["links"] if urlsplit(h).scheme in ("http", "https")] if source_section else []
                require(actual_sources == sources, label + ": source list mismatch (missing, additional or reordered source)")
                local_links(page, path, label)

                glossary = glossary_pages.get(lang)
                mapped_ids = [entry["id"] for entry in terms[lang].values()]
                require(len(mapped_ids) == len(set(mapped_ids)), label + ": duplicate glossary mapping")
                used_anchors = {anchor for h in page.article_links if (anchor := glossary_anchor(h, lang))}
                require(set(mapped_ids) == used_anchors, label + ": glossary anchors do not match review")
                for concept, entry in terms[lang].items():
                    ident = entry["id"]
                    require(glossary is not None and ident in glossary.ids
                            and bool(norm(glossary.id_text.get(ident, ""))),
                            label + ": missing glossary definition " + ident)
                    if glossary is not None:
                        require(text_hash(glossary.id_text.get(ident, "")) == entry["sha256"],
                                label + ": stale glossary definition " + ident)
                    require(nonempty(entry["review_note"]), label + ": glossary review missing " + concept)
                actual_by_id = {s["id"]: s for s in page.sections}
                for section in sections:
                    actual = actual_by_id.get(section["id"], {"text": ""})
                    for unit in section["coverage"]:
                        proof = unit["languages"][lang]
                        excerpt = proof.get("excerpt", "")
                        require(proof.get("decision") == "PASS" and nonempty(proof.get("notes")),
                                label + ": missing semantic review " + section["id"] + "/" + unit["id"])
                        require(nonempty(excerpt) and norm(excerpt) in norm(actual["text"]),
                                label + ": evidence missing from section " + section["id"] + "/" + unit["id"])
        except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError) as exc:
            errors.append(name + ": invalid review: " + str(exc))
    # Owner-approved publication: no separate signoff file required.
    # Retain technical validation for every new or modified article.
    # Explicit staged-release manifests declare the exact currently published languages.
    staged = {}
    for manifest in sorted((root / "editorial/releases").glob("*.json")):
        try:
            record = json.loads(manifest.read_text(encoding="utf-8"))
            name = manifest.stem
            langs = record["languages"]
            if (not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) or not isinstance(langs, list)
                    or not langs or len(langs) != len(set(langs)) or not set(langs) <= set(LANG)
                    or "hu" not in langs or record.get("publication_id") != name):
                raise ValueError("invalid publication ID or language declaration")
            actual = {lang for lang, folder in LANG.items() if folder + "/" + name + "/index.html" in current}
            if actual != set(langs):
                raise ValueError("declared languages differ from actual article files")
            staged[name] = langs
        except (OSError, ValueError, TypeError, KeyError) as exc:
            errors.append(manifest.stem + ": invalid staged release: " + str(exc))
    pending = changed - set(claimed)
    slugs = {Path(path).parent.name for path in pending}
    for name in sorted(slugs):
        paths = {lang: LANG[lang] + "/" + name + "/index.html" for lang in staged.get(name, LANG)}
        reference_ids = reference_sources = None
        for lang, path_name in paths.items():
            label = name + "/" + lang
            if path_name not in current:
                errors.append(name + ": missing " + lang + " article: " + path_name)
                continue
            path = current[path_name]
            page = Page(path)
            require(page.lang == lang and page.article_count == 1, label + ": wrong language or article structure")
            ids = [s["id"] for s in page.sections]
            require(bool(ids) and all(isinstance(i, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", i) for i in ids)
                    and len(ids) == len(set(ids)) and ids[-1] == "sources",
                    label + ": ordered unique section IDs ending in sources required")
            require(all(norm(s["text"]) for s in page.sections), label + ": empty section")
            require(len(page.ids) == len(set(page.ids)), label + ": duplicate HTML IDs")
            require(page.canonical == "https://" + HOST + public_path(path_name), label + ": canonical URL mismatch")
            require(set(page.alternates) == set(paths), label + ": hreflang must match released languages")
            for other, otherpath in paths.items():
                url = public_path(otherpath)
                require(url in page.links or "https://" + HOST + url in page.links,
                        label + ": missing language navigation " + other)
                require(page.alternates.get(other) == "https://" + HOST + url, label + ": wrong hreflang " + other)
            source_section = next((s for s in page.sections if s["id"] == "sources"), None)
            sources = [h for h in source_section["links"] if urlsplit(h).scheme in ("http", "https")] if source_section else []
            require(bool(sources) and len(sources) == len(set(sources))
                    and all(urlsplit(s).scheme == "https" and urlsplit(s).hostname for s in sources),
                    label + ": unique HTTPS sources required")
            local_links(page, path, label)
            if reference_ids is None:
                reference_ids, reference_sources = ids, sources
            else:
                require(ids == reference_ids, label + ": section sequence mismatch")
                require(sources == reference_sources, label + ": source list mismatch")

    return errors

if __name__ == "__main__":
    errors = check(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
    for error in errors:
        print("FAIL:", error)
    print("Editorial gate:", "FAIL" if errors else "PASS")
    sys.exit(bool(errors))
