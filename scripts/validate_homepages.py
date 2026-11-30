#!/usr/bin/env python3
"""Fail closed when five homepages omit the required DIGITAL BONDS/DOLLAR entries."""
from html.parser import HTMLParser
from pathlib import Path
import sys
from sync_homepages import FOLDERS, HOMEPAGES, article_metadata, published_date

REQUIRED_SLUGS = ("digital-bonds", "digital-dollar-us-debt")


class PublicationCards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.entries = []
        self.level = 0
        self.current = None

    def handle_starttag(self, tag, attrs):
        args = dict(attrs)
        if tag in ("article", "div") and ("card" in args.get("class", "").split()
                                           or "callout" in args.get("class", "").split()):
            if self.current is None:
                self.current = {"hrefs": [], "text": []}
                self.level = 1
            else:
                self.level += 1
        elif self.current is not None and tag in ("article", "div"):
            self.level += 1
        if tag == "a" and self.current is not None:
            self.current["hrefs"].append(args.get("href", ""))

    def handle_endtag(self, tag):
        if self.current is not None and tag in ("article", "div"):
            self.level -= 1
            if self.level == 0:
                self.entries.append(self.current)
                self.current = None

    def handle_data(self, data):
        if self.current is not None:
            self.current["text"].append(data)


def check(root):
    errors = []
    for key, lang in HOMEPAGES.items():
        folder = FOLDERS[lang]
        page = root / "index.html" if key == "root" else root / lang / "index.html"
        content = page.read_text(encoding="utf-8")
        parser = PublicationCards()
        parser.feed(content)
        for slug in REQUIRED_SLUGS:
            article = root / lang / folder / slug / "index.html"
            if not article.is_file():
                errors.append(f"{key}/{slug}: article HTML absent")
                continue
            meta = article_metadata(article, root, lang)
            cards = [c for c in parser.entries if meta["url"] in c["hrefs"]]
            if len(cards) != 1:
                errors.append(f"{key}/{slug}: expected one homepage card, got {len(cards)}")
                continue
            date_label = published_date(meta["date"], lang)
            if date_label not in " ".join(cards[0]["text"]):
                errors.append(f"{key}/{slug}: wrong publication date, expected {date_label}")
            if meta["title"] not in " ".join(cards[0]["text"]):
                errors.append(f"{key}/{slug}: article headline does not match canonical metadata")
    return errors


def main():
    errors = check(Path(".").resolve())
    for issue in errors:
        print("FAIL:", issue)
    print("Homepage content validation:", "FAIL" if errors else "PASS")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
