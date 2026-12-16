"""Shared parser for dated public Assembly notice links."""
from html.parser import HTMLParser
from datetime import datetime
import re

PDF = re.compile(r"https://cms\.neva\.gov\.in/NeVA/PB/FileStructures/+Notices/([\w-]+\.pdf)$", re.I)

class NoticeLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.url = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            match = PDF.fullmatch(dict(attrs).get("href", ""))
            self.url = ("https://cms.neva.gov.in/NeVA/PB/FileStructures/Notices/" + match[1]) if match else None
            self.parts = []

    def handle_data(self, data):
        if self.url:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.url:
            text = " ".join(" ".join(self.parts).split())
            match = re.fullmatch(r"(.+?)\s*-\s*\(\s*(\d\d/\d\d/\d{4})\s*\)", text)
            if match:
                self.links.append((self.url, match[1], datetime.strptime(match[2], "%d/%m/%Y").date().isoformat()))
            self.url = None
