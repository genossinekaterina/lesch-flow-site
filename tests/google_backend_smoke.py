#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import mimetypes
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Route, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
ENDPOINT = "https://script.google.com/macros/s/test-deployment/exec"


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def inline_page(relative: str) -> str:
    css = (DIST / "assets" / "styles.css").read_text(encoding="utf-8")
    js = (DIST / "assets" / "app.js").read_text(encoding="utf-8")
    html = (DIST / relative).read_text(encoding="utf-8")
    html = html.replace('data-backend-endpoint=""', f'data-backend-endpoint="{ENDPOINT}"')
    html = html.replace('<link rel="stylesheet" href="/assets/styles.css">', f"<style>{css}</style>")
    html = html.replace('<script defer src="/assets/app.js"></script>', "")

    def replace_src(match: re.Match[str]) -> str:
        prefix, source, suffix = match.groups()
        if source.startswith("/media/"):
            return prefix + data_uri(DIST / source.lstrip("/")) + suffix
        return match.group(0)

    html = re.sub(r'((?:src|href)=\")([^\"]+)(\")', replace_src, html)
    return html.replace("</body>", f"<script>{js}</script></body>")


def route_backend(route: Route) -> None:
    request = route.request
    if request.method == "GET":
        query = parse_qs(urlparse(request.url).query)
        callback = query.get("callback", ["leschFlowScheduleCallback"])[0]
        payload = {
            "ok": True,
            "schedule": [
                {
                    "id": "test-dance-mo",
                    "active": True,
                    "sort": 10,
                    "day": "mo",
                    "time": "17:45",
                    "direction": "dance",
                    "title_ru": "Тестовый Dance",
                    "title_de": "Test Dance",
                    "duration": 60,
                    "level_ru": "Начинающие",
                    "level_de": "Anfänger",
                    "spots": "",
                },
                {
                    "id": "test-flow-we",
                    "active": True,
                    "sort": 20,
                    "day": "we",
                    "time": "19:30",
                    "direction": "flow",
                    "title_ru": "Тестовый Flow",
                    "title_de": "Test Flow",
                    "duration": 75,
                    "level_ru": "Все уровни",
                    "level_de": "Alle Levels",
                    "spots": 4,
                },
            ],
        }
        body = f"{callback}({json.dumps(payload, ensure_ascii=False)});"
        route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=body)
        return

    fields = parse_qs(request.post_data or "")
    nonce = fields.get("nonce", [""])[0]
    payload = json.dumps({"ok": True, "bookingId": "LF-TEST-001", "duplicate": False, "nonce": nonce})
    body = f"<!doctype html><script>window.parent.postMessage({payload}, '*');</script>"
    route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body)


def run() -> None:
    subprocess.run([sys.executable, str(ROOT / "builder" / "build.py")], check=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.set_default_timeout(7000)
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route(f"{ENDPOINT}**", route_backend)
        page.set_content(inline_page("ru/schedule/index.html"), wait_until="load")

        page.wait_for_function("document.querySelector('[data-schedule]')?.dataset.scheduleSource === 'google'")
        assert page.locator(".schedule-row").count() == 2
        assert page.locator(".schedule-row h3").all_text_contents() == ["Тестовый Dance", "Тестовый Flow"]
        assert page.locator(".schedule-row").first.locator(".schedule-spots").text_content() == ""

        page.locator(".schedule-row").first.locator("[data-booking-trigger]").click()
        assert page.locator("#booking-dialog").get_attribute("open") is not None
        assert page.locator("#booking-course").input_value() == "Тестовый Dance, Пн 17:45"
        assert page.locator('[name="class_id"]').input_value() == "test-dance-mo"

        page.locator("#booking-name").fill("Test User")
        page.locator("#booking-email").fill("test@example.com")
        page.locator("#booking-phone").fill("+49 123 456")
        page.locator('[name="privacy_accepted"]').check()
        page.locator('[data-booking-form] [type="submit"]').click()
        assert page.locator(".booking-transport-form").count() == 1
        assert page.locator(".booking-hidden-frame").count() == 1
        page.evaluate("""() => {
          const nonce = document.querySelector('.booking-transport-form [name="nonce"]').value;
          window.dispatchEvent(new MessageEvent('message', {
            origin: 'https://script.google.com',
            data: {ok:true, bookingId:'LF-TEST-001', duplicate:false, nonce}
          }));
        }""")
        page.locator("[data-booking-status]").wait_for(state="visible")
        page.wait_for_function("document.querySelector('[data-booking-status]')?.textContent.includes('LF-TEST-001')")
        assert "LF-TEST-001" in page.locator("[data-booking-status]").text_content()
        assert not errors, f"Browser errors: {errors}"
        browser.close()
    print("Google backend smoke passed: schedule JSONP + booking iframe transport")


if __name__ == "__main__":
    run()
