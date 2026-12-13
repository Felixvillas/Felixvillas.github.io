import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo


PROFILE_ID = "JcxwjJcAAAAJ"
COUNTER = re.compile(
    r'<span data-scholar-id="(?P<id>[\w-]+)" '
    r'title="Google Scholar, (?P<date>[^"]+)">Cited: (?P<count>[0-9]+)</span>'
)


class ScholarProfile(HTMLParser):
    def __init__(self):
        super().__init__()
        self.citations = {}
        self.in_row = False
        self.reading_count = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = attributes.get("class", "").split()
        if tag == "tr" and "gsc_a_tr" in classes:
            self.in_row = True
            self.article_id = None
            self.count_text = None
            self.count_has_link = False
        elif self.in_row and tag == "a":
            href = attributes.get("href", "")
            if "gsc_a_at" in classes:
                query = parse_qs(urlsplit(href).query)
                identity = query.get("citation_for_view", [""])[0]
                profile, _, article_id = identity.partition(":")
                if profile == PROFILE_ID and article_id:
                    self.article_id = article_id
            if "gsc_a_ac" in classes:
                self.count_text = []
                self.count_has_link = bool(href)
                self.reading_count = True

    def handle_data(self, data):
        if self.reading_count:
            self.count_text.append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            self.reading_count = False
        if tag == "tr" and self.in_row:
            self.in_row = False
            if self.article_id and self.count_text is not None:
                count = "".join(self.count_text).strip().replace(",", "")
                if re.fullmatch(r"[0-9]+", count):
                    self.citations[self.article_id] = int(count)
                elif count == "" and not self.count_has_link:
                    self.citations[self.article_id] = 0


def update_counts(homepage, citations, updated_date):
    article_ids = {counter["id"] for counter in COUNTER.finditer(homepage)}
    missing = article_ids.difference(citations)
    if not article_ids or missing:
        raise ValueError("Google Scholar data or homepage counters are incomplete.")

    def replace(match):
        article_id = match["id"]
        count = citations[article_id]
        if count == int(match["count"]) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", match["date"]):
            return match[0]
        return (
            f'<span data-scholar-id="{article_id}" '
            f'title="Google Scholar, {updated_date}">Cited: {count}</span>'
        )

    return COUNTER.sub(replace, homepage)


def main():
    profile_file, index_file = map(Path, sys.argv[1:])
    profile = ScholarProfile()
    profile.feed(profile_file.read_text(encoding="utf-8", errors="replace"))
    profile.close()
    homepage = index_file.read_text(encoding="utf-8")
    updated_date = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
    updated = update_counts(homepage, profile.citations, updated_date)
    if updated != homepage:
        index_file.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
