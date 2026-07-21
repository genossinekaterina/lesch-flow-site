#!/usr/bin/env python3
from __future__ import annotations

import base64
import mimetypes
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
CSS = (DIST / "assets" / "styles.css").read_text(encoding="utf-8")
JS = (DIST / "assets" / "app.js").read_text(encoding="utf-8")
ROUTES = [
    "index.html", "dance/index.html", "flow/index.html", "schedule/index.html",
    "studio/index.html", "trainers/index.html", "rent/index.html",
    "privacy/index.html", "imprint/index.html", "terms/index.html",
]


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def inline_page(relative: str) -> str:
    html = (DIST / relative).read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="/assets/styles.css">', f"<style>{CSS}</style>")
    html = html.replace('<script defer src="/assets/app.js"></script>', "")
    html = html.replace("</body>", f"<script>{JS}</script></body>")

    def replace_src(match: re.Match[str]) -> str:
        prefix, source, suffix = match.groups()
        if source.startswith("/media/"):
            return prefix + data_uri(DIST / source.lstrip("/")) + suffix
        return match.group(0)

    return re.sub(r'((?:src|href)=\")([^\"]+)(\")', replace_src, html)


def scroll_for_lazy_images(page) -> None:
    page.evaluate("""async () => {
      for (let y = 0; y < document.body.scrollHeight; y += 600) {
        window.scrollTo(0, y);
        await new Promise(resolve => setTimeout(resolve, 25));
      }
      window.scrollTo(0, 0);
    }""")


def assert_template(page, relative: str) -> None:
    page.set_content(inline_page(relative), wait_until="load")
    assert page.locator("h1").count() == 1, f"{relative}: h1"
    assert page.locator(".site-header").count() == 1, f"{relative}: header"
    assert page.locator(".site-footer").count() == 1, f"{relative}: footer"
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 1, f"{relative}: horizontal overflow {overflow}px"


def run() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        errors: list[str] = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        for lang in ("ru", "de"):
            for route in ROUTES:
                assert_template(page, f"{lang}/{route}")

        page.set_content(inline_page("ru/index.html"), wait_until="load")
        assert page.locator(".trainer-card").count() >= 3
        assert page.locator(".rental-panel").count() == 1
        assert page.locator(".hero-logo").count() == 0
        section_order = page.locator("#schedule, #trainers").evaluate_all("els => els.map(el => el.id)")
        assert section_order == ["schedule", "trainers"], f"Homepage section order: {section_order}"
        hero_boxes = page.evaluate("""() => {
          const copy = document.querySelector('.hero-copy').getBoundingClientRect();
          const media = document.querySelector('.hero-media').getBoundingClientRect();
          return {copyRight: copy.right, mediaLeft: media.left, copyBottom: copy.bottom, mediaTop: media.top};
        }""")
        assert hero_boxes["copyRight"] <= hero_boxes["mediaLeft"] + 1, f"Hero columns overlap: {hero_boxes}"
        assert page.locator('[data-cta="hero-schedule"]').is_visible()
        assert page.locator('[data-cta="final-booking"]').is_visible()
        page.locator(".schedule-row:not([hidden]) [data-booking-trigger]").first.click()
        assert page.locator("#booking-dialog").evaluate("el => el.open")
        assert page.locator("#booking-course").input_value().strip()
        page.locator("[data-dialog-close]").first.click()
        page.locator('[data-filter-kind="direction"][data-filter-value="flow"]').click()
        visible_directions = page.locator(".schedule-row:not([hidden])").evaluate_all("rows => [...rows].map(row => row.dataset.direction)")
        assert visible_directions and set(visible_directions) == {"flow"}

        direction_metrics: dict[str, dict[str, float]] = {}
        for lang in ("ru", "de"):
            for direction, expected_programs in (("dance", 3), ("flow", 2)):
                relative = f"{lang}/{direction}/index.html"
                page.set_content(inline_page(relative), wait_until="load")
                assert page.locator('[data-cta="program-booking"]').count() == expected_programs
                assert page.locator('[data-stream-banner]').count() == 1
                assert page.locator('.stream-placeholder').count() == 1
                direction_order = page.locator("#direction-schedule, #trainers").evaluate_all("els => els.map(el => el.id)")
                assert direction_order == ["direction-schedule", "trainers"], f"{relative}: section order {direction_order}"
                metrics = page.evaluate("""() => {
                  const box = selector => {
                    const r = document.querySelector(selector).getBoundingClientRect();
                    return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};
                  };
                  return {
                    copy: box('.direction-page-copy'),
                    media: box('.direction-page-media'),
                    title: box('.direction-page-copy .display')
                  };
                }""")
                assert abs(metrics["copy"]["height"] - metrics["media"]["height"]) <= 1, f"{relative}: hero heights differ {metrics}"
                assert abs(metrics["copy"]["y"] - metrics["media"]["y"]) <= 1, f"{relative}: hero tops differ {metrics}"
                assert metrics["title"]["right"] <= metrics["copy"]["right"] - 20, f"{relative}: title escapes copy card {metrics}"
                assert metrics["copy"]["right"] <= metrics["media"]["x"] + 1, f"{relative}: direction cards overlap {metrics}"
                direction_metrics[f"{lang}-{direction}"] = {
                    "copy_width": metrics["copy"]["width"],
                    "media_width": metrics["media"]["width"],
                    "height": metrics["copy"]["height"],
                }
        for lang in ("ru", "de"):
            dance = direction_metrics[f"{lang}-dance"]
            flow = direction_metrics[f"{lang}-flow"]
            for key in ("copy_width", "media_width", "height"):
                assert abs(dance[key] - flow[key]) <= 1, f"{lang}: Dance/Flow hero mismatch in {key}: {dance} vs {flow}"
        page.set_content(inline_page("ru/trainers/index.html"), wait_until="load")
        assert page.locator(".trainer-card").count() >= 3
        page.set_content(inline_page("ru/studio/index.html"), wait_until="load")
        assert page.locator(".overview-video").count() == 2
        page.set_content(inline_page("ru/rent/index.html"), wait_until="load")
        assert page.locator(".overview-video").count() == 2
        assert page.locator(".rental-detail-photo").count() == 2
        rental_photos = page.locator(".rental-detail-photo").evaluate_all("""els => els.map(el => {
          const r = el.getBoundingClientRect();
          return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height};
        })""")
        first, second = rental_photos
        horizontal_gap = second["left"] - first["right"]
        vertical_gap = second["top"] - first["bottom"]
        assert horizontal_gap >= -1 or vertical_gap >= -1, f"Rental photos overlap: {rental_photos}"
        assert first["width"] > 100 and second["width"] > 100, f"Rental photos collapsed: {rental_photos}"
        page.locator('[data-cta="rental-detail-inquiry"]').click()
        assert page.locator("#booking-course").input_value() == "Аренда студии"
        page.locator("[data-dialog-close]").first.click()

        page.set_content(inline_page("ru/index.html"), wait_until="load")
        scroll_for_lazy_images(page)
        page.add_style_tag(content=".site-header{position:relative!important}.skip-link{display:none!important}")
        page.screenshot(path=str(ROOT / "PREVIEW-DESKTOP.png"), full_page=True)

        mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        mobile_errors: list[str] = []
        mobile.on("console", lambda msg: mobile_errors.append(msg.text) if msg.type == "error" else None)
        mobile.on("pageerror", lambda exc: mobile_errors.append(str(exc)))
        for route in ("index.html", "dance/index.html", "flow/index.html", "schedule/index.html", "studio/index.html", "trainers/index.html", "rent/index.html"):
            assert_template(mobile, f"ru/{route}")
        mobile.set_content(inline_page("ru/index.html"), wait_until="load")
        assert mobile.locator(".mobile-booking").is_visible()
        assert mobile.locator(".hero-logo").count() == 0
        mobile_order = mobile.locator("#schedule, #trainers").evaluate_all("els => els.map(el => el.id)")
        assert mobile_order == ["schedule", "trainers"], f"Mobile homepage section order: {mobile_order}"
        mobile.locator(".mobile-menu summary").click()
        assert mobile.locator(".mobile-menu-panel").is_visible()
        mobile.locator(".mobile-menu summary").click()
        scroll_for_lazy_images(mobile)
        mobile.add_style_tag(content=".site-header{position:relative!important}.skip-link,.mobile-booking{display:none!important}")
        mobile.screenshot(path=str(ROOT / "PREVIEW-MOBILE.png"), full_page=True)
        browser.close()
        assert not errors, f"Desktop browser errors: {errors}"
        assert not mobile_errors, f"Mobile browser errors: {mobile_errors}"
    print("Browser QA passed: 20 localized templates + desktop/mobile interaction checks")


if __name__ == "__main__":
    run()
