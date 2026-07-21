#!/usr/bin/env python3
from __future__ import annotations

import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.images: list[str] = []
        self.ids: list[str] = []
        self.h1_count = 0
        self.ctas: list[str] = []
        self.classes: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "a" and values.get("href"):
            self.links.append(values["href"] or "")
        if tag == "img" and values.get("src"):
            self.images.append(values["src"] or "")
        if values.get("id"):
            self.ids.append(values["id"] or "")
        if tag == "h1":
            self.h1_count += 1
        if values.get("data-cta"):
            self.ctas.append(values["data-cta"] or "")
        if values.get("class"):
            self.classes.extend((values["class"] or "").split())


def target_exists(href: str) -> bool:
    parsed = urlparse(href)
    if parsed.scheme or parsed.netloc or href.startswith(("mailto:", "tel:", "#")):
        return True
    path = parsed.path
    if not path:
        return True
    candidate = DIST / path.lstrip("/")
    if path.endswith("/"):
        candidate = candidate / "index.html"
    elif candidate.is_dir():
        candidate = candidate / "index.html"
    return candidate.exists()


def main() -> None:
    subprocess.run([sys.executable, str(ROOT / "builder" / "build.py")], check=True)
    expected = [
        "de", "ru"
    ]
    pages = ["", "dance", "flow", "schedule", "studio", "trainers", "rent", "privacy", "imprint", "terms"]
    expected_paths = [DIST / lang / page / "index.html" if page else DIST / lang / "index.html" for lang in expected for page in pages]
    missing = [str(path.relative_to(DIST)) for path in expected_paths if not path.exists()]
    assert not missing, f"Missing route files: {missing}"

    failures: list[str] = []
    for page in DIST.rglob("*.html"):
        parser = PageParser()
        text = page.read_text(encoding="utf-8")
        parser.feed(text)
        rel = str(page.relative_to(DIST))
        duplicates = {item for item in parser.ids if parser.ids.count(item) > 1}
        if duplicates:
            failures.append(f"{rel}: duplicate ids {sorted(duplicates)}")
        if page.name == "index.html" and rel not in {"index.html"} and parser.h1_count != 1:
            failures.append(f"{rel}: expected one h1, found {parser.h1_count}")
        for link in parser.links:
            if not target_exists(link):
                failures.append(f"{rel}: broken internal link {link}")
        for src in parser.images:
            if src.startswith("/") and not (DIST / src.lstrip("/")).exists():
                failures.append(f"{rel}: missing image {src}")
        if rel in {"ru/index.html", "de/index.html"}:
            if parser.classes.count("trainer-card") < 3:
                failures.append(f"{rel}: fewer than 3 trainer cards")
            if "rental-panel" not in parser.classes:
                failures.append(f"{rel}: rental section missing")
            if len(parser.ctas) < 8:
                failures.append(f"{rel}: insufficient conversion hooks ({len(parser.ctas)})")
            schedule_pos = text.find('id="schedule"')
            trainers_pos = text.find('id="trainers"')
            if schedule_pos < 0 or trainers_pos < 0 or not schedule_pos < trainers_pos:
                failures.append(f"{rel}: trainers must appear after schedule")
            if 'class="hero-logo"' in text:
                failures.append(f"{rel}: decorative hero logo overlay must not be rendered")
        if rel.endswith(("dance/index.html", "flow/index.html")):
            schedule_pos = text.find('id="direction-schedule"')
            trainers_pos = text.find('id="trainers"')
            if schedule_pos < 0 or trainers_pos < 0 or not schedule_pos < trainers_pos:
                failures.append(f"{rel}: trainers must appear after direction schedule")
            if "stream-banner" not in parser.classes or "data-stream-banner" not in text:
                failures.append(f"{rel}: Cloudflare Stream direction banner missing")
            if "direction-page-image" in parser.classes:
                failures.append(f"{rel}: legacy static direction hero still rendered")
        if rel.endswith("trainers/index.html") and parser.classes.count("trainer-card") < 3:
            failures.append(f"{rel}: trainer page does not render 3 profiles")
        if rel.endswith("rent/index.html"):
            if "rental-detail-grid" not in parser.classes or "rental-detail-gallery" not in parser.classes:
                failures.append(f"{rel}: rental detail layout missing")
            if parser.classes.count("rental-detail-photo") != 2:
                failures.append(f"{rel}: rental detail must render two separate photos")
            if "rental-inset" in parser.classes:
                failures.append(f"{rel}: rental photos must not overlap")
        if rel.endswith(("studio/index.html", "rent/index.html")):
            if parser.classes.count("overview-video") < 2:
                failures.append(f"{rel}: studio overview videos missing")
            if 'id="studio-videos"' not in text:
                failures.append(f"{rel}: studio video section missing")
        if 'href="#"' in text:
            failures.append(f"{rel}: empty href placeholder")

    if failures:
        raise AssertionError("\n".join(failures))

    ru_rent = (DIST / "ru" / "rent" / "index.html").read_text(encoding="utf-8")
    de_rent = (DIST / "de" / "rent" / "index.html").read_text(encoding="utf-8")
    assert 'href="/de/rent/"' in ru_rent, "RU rental language switch must preserve page"
    assert 'href="/ru/rent/"' in de_rent, "DE rental language switch must preserve page"
    assert re.search(r'data-course="Аренда студии"', ru_rent), "Rental CTA must prefill inquiry type"
    print(f"Static QA passed: {len(list(DIST.rglob('*.html')))} HTML files checked")


if __name__ == "__main__":
    main()
