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


def inline_page(relative: str, embed_media: bool = True) -> str:
    html = (DIST / relative).read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="/assets/styles.css">', f"<style>{CSS}</style>")
    html = html.replace('<script defer src="/assets/app.js"></script>', "")
    html = html.replace("</body>", f"<script>{JS}</script></body>")

    if not embed_media:
        return html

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
    page.set_content(inline_page(relative, embed_media=False), wait_until="load")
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
        page = browser.new_page(viewport={"width": 1536, "height": 960}, device_scale_factor=1)
        errors: list[str] = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        for lang in ("ru", "de"):
            for route in ROUTES:
                assert_template(page, f"{lang}/{route}")

        laptop = browser.new_page(viewport={"width": 1366, "height": 768}, device_scale_factor=1)
        laptop_errors: list[str] = []
        laptop.on("console", lambda msg: laptop_errors.append(msg.text) if msg.type == "error" else None)
        laptop.on("pageerror", lambda exc: laptop_errors.append(str(exc)))
        for lang in ("ru", "de"):
            for route in ROUTES:
                assert_template(laptop, f"{lang}/{route}")

        # Viewport-aware hero and reusable studio/rental layout checks.
        for target, width, height in ((page, 1536, 960), (laptop, 1366, 768)):
            target.set_content(inline_page("ru/index.html"), wait_until="load")
            home_metrics = target.evaluate("""() => {
              const rect = selector => {
                const r = document.querySelector(selector).getBoundingClientRect();
                return {top:r.top,bottom:r.bottom,left:r.left,right:r.right,width:r.width,height:r.height};
              };
              return {header:rect('.site-header'), hero:rect('.hero'), shell:rect('.hero-shell'), copy:rect('.hero-copy'), media:rect('.hero-media')};
            }""")
            assert home_metrics["hero"]["top"] >= home_metrics["header"]["bottom"] - 1, f"{width}x{height}: hero starts under header {home_metrics}"
            assert home_metrics["hero"]["bottom"] <= height + 1, f"{width}x{height}: homepage hero exceeds first viewport {home_metrics}"
            assert abs(home_metrics["copy"]["height"] - home_metrics["media"]["height"]) <= 1, f"{width}x{height}: homepage hero cards differ {home_metrics}"

            studio_home_height = target.locator('.studio-section .studio-grid').evaluate('el => el.getBoundingClientRect().height')
            rental_home_height = target.locator('.rental-section .rental-panel').evaluate('el => el.getBoundingClientRect().height')
            header_height = home_metrics["header"]["height"]
            assert rental_home_height <= height - header_height + 1, f"{width}x{height}: home rental panel too tall {rental_home_height}"

            target.set_content(inline_page("ru/studio/index.html"), wait_until="load")
            studio_page_height = target.locator('.studio-page-gallery .studio-grid').evaluate('el => el.getBoundingClientRect().height')
            rental_studio_height = target.locator('.rental-section .rental-panel').evaluate('el => el.getBoundingClientRect().height')
            assert abs(studio_home_height - studio_page_height) <= 1, f"{width}x{height}: Studio grids use different height logic"
            assert abs(rental_home_height - rental_studio_height) <= 1, f"{width}x{height}: reusable Studio rental panels mismatch"

            for route in ("dance", "flow"):
                target.set_content(inline_page(f"ru/{route}/index.html"), wait_until="load")
                direction_metrics = target.evaluate("""() => {
                  const h = document.querySelector('.site-header').getBoundingClientRect();
                  const hero = document.querySelector('.direction-page-hero').getBoundingClientRect();
                  const copy = document.querySelector('.direction-page-copy').getBoundingClientRect();
                  const media = document.querySelector('.direction-page-media').getBoundingClientRect();
                  return {headerBottom:h.bottom,heroTop:hero.top,heroBottom:hero.bottom,copyHeight:copy.height,mediaHeight:media.height};
                }""")
                assert direction_metrics["heroTop"] >= direction_metrics["headerBottom"] - 1, f"{width}x{height} {route}: hero under header"
                assert direction_metrics["heroBottom"] <= height + 1, f"{width}x{height} {route}: hero exceeds first viewport {direction_metrics}"
                assert abs(direction_metrics["copyHeight"] - direction_metrics["mediaHeight"]) <= 1, f"{width}x{height} {route}: hero cards mismatch"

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
        for photo in rental_photos:
            ratio = photo["width"] / photo["height"]
            assert .79 <= ratio <= .81, f"Rental desktop photo ratio is not 4:5: {rental_photos}"
        rental_fit = page.locator('.rental-detail-photo img').evaluate_all("els => els.map(el => getComputedStyle(el).objectFit)")
        assert rental_fit == ["cover", "cover"], f"Rental images are not cover-fitted: {rental_fit}"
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
        for lang in ("ru", "de"):
            for route in ROUTES:
                assert_template(mobile, f"{lang}/{route}")
        mobile.set_content(inline_page("ru/index.html"), wait_until="load")
        assert mobile.locator(".mobile-booking").is_visible()
        assert mobile.locator(".hero-logo").count() == 0
        mobile_hero = mobile.evaluate("""() => {
          const header = document.querySelector('.site-header').getBoundingClientRect();
          const hero = document.querySelector('.hero').getBoundingClientRect();
          const copy = document.querySelector('.hero-copy').getBoundingClientRect();
          const media = document.querySelector('.hero-media').getBoundingClientRect();
          return {headerBottom:header.bottom,heroTop:hero.top,heroBottom:hero.bottom,copy,media};
        }""")
        assert mobile_hero["heroTop"] >= mobile_hero["headerBottom"] - 1, f"Mobile hero under header: {mobile_hero}"
        assert mobile_hero["heroBottom"] <= 845, f"Mobile hero exceeds first viewport: {mobile_hero}"
        assert abs(mobile_hero["copy"]["top"] - mobile_hero["media"]["top"]) <= 1
        assert abs(mobile_hero["copy"]["height"] - mobile_hero["media"]["height"]) <= 1
        mobile_order = mobile.locator("#schedule, #trainers").evaluate_all("els => els.map(el => el.id)")
        assert mobile_order == ["schedule", "trainers"], f"Mobile homepage section order: {mobile_order}"
        mobile.locator(".mobile-menu summary").click()
        assert mobile.locator(".mobile-menu-panel").is_visible()
        mobile.locator(".mobile-menu summary").click()
        mobile.set_content(inline_page("ru/rent/index.html"), wait_until="load")
        mobile_rental = mobile.locator('.rental-detail-photo').evaluate_all("els => els.map(el => { const r=el.getBoundingClientRect(); return {width:r.width,height:r.height}; })")
        for photo in mobile_rental:
            ratio = photo["width"] / photo["height"]
            assert 1.32 <= ratio <= 1.34, f"Rental mobile photo ratio is not 4:3: {mobile_rental}"
        mobile.set_content(inline_page("ru/index.html"), wait_until="load")
        scroll_for_lazy_images(mobile)
        mobile.add_style_tag(content=".site-header{position:relative!important}.skip-link,.mobile-booking{display:none!important}")
        mobile.screenshot(path=str(ROOT / "PREVIEW-MOBILE.png"), full_page=True)
        laptop.close()
        browser.close()
        assert not errors, f"Desktop browser errors: {errors}"
        assert not laptop_errors, f"Laptop browser errors: {laptop_errors}"
        assert not mobile_errors, f"Mobile browser errors: {mobile_errors}"
    print("Browser QA passed: 60 localized viewport checks + desktop/laptop/mobile layout and interactions")


if __name__ == "__main__":
    run()
