#!/usr/bin/env python3
"""Regenerate the five homepage article lists from canonical article HTML.

The article's JSON-LD datePublished and headline are the source of truth.
This runs in all Pages jobs so the rendered homepages stay current on release.
Generated markup is deterministic and can also be committed with --write.
"""
import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

FOLDERS = {"hu": "cikkek", "en": "articles", "de": "artikel", "ru": "cikkek"}
HOMEPAGES = {"root": "en", **{lang: lang for lang in FOLDERS}}
START = "<!-- BK-AUTO-ARTICLES-START -->"
END = "<!-- BK-AUTO-ARTICLES-END -->"
MONTHS = {
    "hu": ("január", "február", "március", "április", "május", "június", "július", "augusztus", "szeptember", "október", "november", "december"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
    "de": ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"),
    "ru": ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"),
}
HEADINGS = {
    "hu": ("LEGFRISSEBB PUBLIKÁCIÓK", "Friss önképzési anyagok", "Gazdasági ismeretek"),
    "en": ("LATEST PUBLICATIONS", "Recent self-study articles", "Financial systems"),
    "de": ("NEUE PUBLIKATIONEN", "Aktuelle Beiträge zum Selbststudium", "Finanzsysteme"),
    "ru": ("НОВЫЕ ПУБЛИКАЦИИ", "Новые материалы для самостоятельного изучения", "Финансовые системы"),
}


def published_date(iso, lang):
    year, month, day = map(int, iso.split("-"))
    date(year, month, day)  # Reject malformed calendar dates.
    month_name = MONTHS[lang][month - 1]
    if lang == "hu":
        return f"{year}. {month_name} {day}."
    if lang == "en":
        return f"{day} {month_name} {year}"
    if lang == "de":
        return f"{day}. {month_name} {year}"
    return f"{day} {month_name} {year} года"


def article_metadata(path, root, lang):
    source = path.read_text(encoding="utf-8")
    match = re.search(r'<script\s+type="application/ld\+json"\s*>(.*?)</script>', source, re.S)
    if not match:
        raise ValueError(f"{path}: missing structured Article metadata")
    obj = json.loads(match.group(1))
    if isinstance(obj, list):
        obj = next((x for x in obj if x.get("@type") == "Article"), {})
    if obj.get("@type") != "Article":
        raise ValueError(f"{path}: JSON-LD @type must be Article")
    title = obj.get("headline")
    when = obj.get("datePublished")
    if not isinstance(title, str) or not title.strip() or not isinstance(when, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", when):
        raise ValueError(f"{path}: invalid article title or publication date")
    desc = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', source)
    url = "/" + path.relative_to(root).as_posix().removesuffix("index.html")
    canonical = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', source)
    if canonical is None or canonical.group(1) != "https://lrn.bitcultur.com" + url:
        raise ValueError(f"{path}: nonmatching canonical URL")
    return {"title": title.strip(), "date": when, "summary": html.unescape(desc.group(1)) if desc else "", "url": url}


def strip_existing_block(source):
    if (START in source) != (END in source):
        raise ValueError("unbalanced generated homepage markers")
    if START not in source:
        return source
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError("duplicate generated homepage markers")
    suffix = source[source.index(END) + len(END):]
    if suffix.startswith("\n"):
        suffix = suffix[1:]
    return source[:source.index(START)] + suffix


def regenerate(root, page):
    lang = HOMEPAGES[page]
    home = root / "index.html" if page == "root" else root / lang / "index.html"
    source = home.read_text(encoding="utf-8")
    static_source = strip_existing_block(source)
    if '<html lang="' + lang + '"' not in static_source:
        raise ValueError(f"{home}: incorrect homepage language")
    folder = root / lang / FOLDERS[lang]
    if not folder.exists():
        raise ValueError(f"{folder}: missing publication folder")
    records = [article_metadata(path, root, lang) for path in folder.glob("*/index.html")]
    urls = [rec["url"] for rec in records]
    if len(set(urls)) != len(urls):
        raise ValueError(f"{lang}: duplicate article URL")
    # Keep manually curated older cards and featured links; generate only missing ones.
    missing = [rec for rec in records if 'href="' + rec["url"] + '"' not in static_source]
    missing.sort(key=lambda rec: (rec["date"], rec["url"]), reverse=True)
    if not missing:
        # Do not render an empty section when all articles are already listed.
        return home, source, static_source, len(records), 0
    tag, heading, category = HEADINGS[lang]
    markup = ['<section class="section bk-auto-articles" aria-label="' + html.escape(heading, quote=True) + '">',
              '<p class="eyebrow">' + html.escape(tag) + '</p>',
              '<h2>' + html.escape(heading) + '</h2>', '<div class="cards">']
    for rec in missing:
        markup += ['<article class="card"><div class="category">' + html.escape(category) + '</div>',
                   '<h3><a href="' + html.escape(rec["url"], quote=True) + '">' + html.escape(rec["title"]) + '</a></h3>',
                   '<p>' + html.escape(rec["summary"]) + '</p>',
                   '<div class="date"><time datetime="' + rec["date"] + '">' + published_date(rec["date"], lang) + '</time></div></article>']
    markup.extend(['</div>', '</section>'])
    block = START + "\n" + "\n".join(markup) + "\n" + END
    anchor = '<section class="section" id="publikaciok">' if lang == "hu" else '<section class="section" id="publications">'
    if anchor not in static_source:
        raise ValueError(f"{home}: missing publication section anchor")
    updated = static_source.replace(anchor, block + "\n" + anchor, 1)
    if updated.count(START) != 1 or updated.count(END) != 1:
        raise AssertionError("incorrect generated marker count")
    for item in records:
        if 'href="' + item["url"] + '"' not in updated:
            raise AssertionError(f"unlisted article: {item['url']}")
    return home, source, updated, len(records), len(missing)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Fail if committed homepages are not synchronized")
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    root = args.root.resolve()
    errors = 0
    for page in HOMEPAGES:
        home, previous, updated, count, generated = regenerate(root, page)
        relative = home.relative_to(root)
        if args.check and previous != updated:
            print(f"STALE {relative}: run python3 scripts/sync_homepages.py", flush=True)
            errors += 1
        elif not args.check and previous != updated:
            home.write_text(updated, encoding="utf-8")
            print(f"UPDATED {relative}: {count} articles, {generated} automatically linked", flush=True)
        else:
            print(f"PASS {relative}: {count} articles, {generated} automatically linked", flush=True)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
