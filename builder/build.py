#!/usr/bin/env python3
from __future__ import annotations

import html
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content" / "site.json"
DIST = ROOT / "dist"
PUBLIC = ROOT / "public"
STATIC = ROOT / "static"
LANGS = ("de", "ru")


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def load_data() -> dict:
    try:
        data = json.loads(CONTENT.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing content file: {CONTENT}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"Invalid JSON in {CONTENT}: line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc

    required_settings = [
        "brand", "city", "domain", "contact_email", "address",
        "default_language", "logo", "favicon", "rental_image",
    ]
    missing = [key for key in required_settings if not data.get("settings", {}).get(key)]
    if missing:
        raise SystemExit("Missing settings: " + ", ".join(missing))
    if len(data.get("directions", [])) != 2:
        raise SystemExit("Exactly two main directions are required: dance and flow")
    slugs = {item.get("slug") for item in data["directions"]}
    if slugs != {"dance", "flow"}:
        raise SystemExit("Direction slugs must be exactly: dance, flow")
    trainers = data.get("trainers", [])
    if len(trainers) < 3:
        raise SystemExit("At least three trainer profiles are required")
    trainer_ids = [item.get("id") for item in trainers]
    if any(not value for value in trainer_ids) or len(set(trainer_ids)) != len(trainer_ids):
        raise SystemExit("Trainer IDs must be present and unique")
    if not data.get("rental", {}).get("title"):
        raise SystemExit("Missing rental section data")
    for lang in LANGS:
        if lang not in data.get("translations", {}):
            raise SystemExit(f"Missing translations for {lang}")
        for trainer in trainers:
            for field in ("name", "role", "bio"):
                if lang not in trainer.get(field, {}):
                    raise SystemExit(f"Trainer {trainer.get('id')} is missing {field}.{lang}")
    return data

def ensure_media(data: dict) -> None:
    refs: set[str] = set()

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, str) and value.startswith("/media/"):
            refs.add(value.removeprefix("/"))

    walk(data)
    missing = [ref for ref in sorted(refs) if not (PUBLIC / ref).exists()]
    if missing:
        raise SystemExit("Missing referenced media files:\n- " + "\n- ".join(missing))


def loc(value: object, lang: str) -> str:
    if isinstance(value, dict):
        return str(value[lang])
    return str(value)


def direction_by_slug(data: dict, slug: str) -> dict:
    for item in data["directions"]:
        if item["slug"] == slug:
            return item
    raise KeyError(slug)


def page_url(lang: str, page: str = "") -> str:
    return f"/{lang}/" if not page else f"/{lang}/{page}/"


def booking_attrs(
    settings: dict,
    course: str = "",
    class_id: str = "",
    class_date: str = "",
    class_time: str = "",
) -> str:
    url = str(settings.get("booking_url", "")).strip()
    parts = [
        "data-booking-trigger",
        f'data-course="{esc(course)}"',
        f'data-class-id="{esc(class_id)}"',
        f'data-class-date="{esc(class_date)}"',
        f'data-class-time="{esc(class_time)}"',
    ]
    if url:
        parts.append(f'data-booking-url="{esc(url)}"')
    return " ".join(parts)


def inquiry_attrs(course: str = "") -> str:
    return f'data-booking-trigger data-course="{esc(course)}"'


def booking_href(settings: dict) -> str:
    url = str(settings.get("booking_url", "")).strip()
    return esc(url if url else "#booking-dialog")


def external_attrs(settings: dict) -> str:
    return ' target="_blank" rel="noopener"' if str(settings.get("booking_url", "")).strip() else ""


def stream_url(settings: dict, uid: object, *, background: bool = False) -> str:
    code = str(settings.get("cloudflare_stream_customer_code", "")).strip()
    video_uid = str(uid or "").strip()
    if not code or not video_uid:
        return ""
    base = f"https://customer-{code}.cloudflarestream.com/{video_uid}/iframe"
    if background:
        return base + "?autoplay=true&muted=true&loop=true&controls=false&preload=auto&letterboxColor=transparent"
    return base + "?autoplay=true&preload=metadata&letterboxColor=%23050505"


def stream_banner(data: dict, lang: str, item: dict) -> str:
    t = data["translations"][lang]
    settings = data["settings"]
    video = item.get("video", {})
    poster = str(video.get("poster") or item["image"])
    desktop_url = stream_url(settings, video.get("uid_desktop"), background=True)
    mobile_url = stream_url(settings, video.get("uid_mobile") or video.get("uid_desktop"), background=True)
    configured = bool(desktop_url)
    placeholder = "" if configured else f'<div class="stream-placeholder"><span>{esc(t["video_unavailable"])}</span><small>{esc(t["video_unavailable_text"])}</small></div>'
    button = (
        f'<button class="stream-toggle" type="button" data-stream-toggle aria-pressed="false" '
        f'data-label-pause="{esc(t["video_pause"])}" data-label-resume="{esc(t["video_resume"])}" '
        f'aria-label="{esc(t["video_pause"])}"><span aria-hidden="true">Ⅱ</span></button>'
        if configured else ""
    )
    return f'''<div class="direction-page-media stream-banner{" is-configured" if configured else " is-placeholder"}" data-stream-banner data-stream-src-desktop="{esc(desktop_url)}" data-stream-src-mobile="{esc(mobile_url)}"><img class="stream-poster" src="{esc(poster)}" alt="{esc(loc(item["title"],lang))}" width="1080" height="1350"><div class="stream-frame" data-stream-frame></div><div class="stream-shade"></div><div class="stream-code"><small>{esc(t["direction_video_label"])}</small><strong>{esc(item["code"])}</strong></div>{placeholder}{button}</div>'''


def studio_video_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    settings = data["settings"]
    cards: list[str] = []
    for video in data.get("studio_videos", []):
        url = stream_url(settings, video.get("uid"), background=False)
        configured = bool(url)
        placeholder = "" if configured else f'<div class="overview-video-placeholder"><span>{esc(t["video_unavailable"])}</span><small>{esc(t["video_unavailable_text"])}</small></div>'
        play = (
            f'<button class="overview-video-play" type="button" data-stream-play aria-label="{esc(t["video_play"])}"><span aria-hidden="true">▶</span><b>{esc(t["video_play"])}</b></button>'
            if configured else ""
        )
        cards.append(f'''<article class="overview-video{" is-configured" if configured else " is-placeholder"}" data-stream-overview data-stream-src="{esc(url)}"><div class="overview-video-stage"><img src="{esc(video["poster"])}" alt="" width="1280" height="720" loading="lazy"><div class="stream-frame" data-stream-frame></div><div class="overview-video-shade"></div>{placeholder}{play}</div><div class="overview-video-copy"><h3>{esc(loc(video["title"],lang))}</h3><p>{esc(loc(video["text"],lang))}</p><small>{esc(t["video_external_notice"])}</small></div></article>''')
    if not cards:
        return ""
    return f'''<section class="section studio-video-section" id="studio-videos"><div class="container"><div class="section-heading"><div><p class="kicker">{esc(t["studio_video_kicker"])}</p><h2 class="h2">{esc(t["studio_video_title"])}</h2></div><p class="lede">{esc(t["studio_video_text"])}</p></div><div class="overview-video-grid">{"".join(cards)}</div></div></section>'''


def alternate_path(path: str, target_lang: str) -> str:
    parts = path.split("/")
    if len(parts) > 1 and parts[1] in LANGS:
        parts[1] = target_lang
    return "/".join(parts)


def meta_tags(data: dict, lang: str, title: str, description: str, path: str, image: str | None = None) -> str:
    settings = data["settings"]
    domain = str(settings.get("domain", "")).rstrip("/")
    indexable = bool(settings.get("indexable")) and "example.com" not in domain
    canonical = f"{domain}{path}" if domain.startswith("http") else ""
    image_url = f"{domain}{image}" if image and canonical else ""
    robots = "index,follow" if indexable else "noindex,nofollow"
    tags = [
        f'<meta name="description" content="{esc(description)}">',
        f'<meta name="robots" content="{robots}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:locale" content="{esc(data["translations"][lang]["locale"].replace("-", "_"))}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(description)}">',
    ]
    if canonical:
        tags.extend(
            [
                f'<link rel="canonical" href="{esc(canonical)}">',
                f'<meta property="og:url" content="{esc(canonical)}">',
                f'<link rel="alternate" hreflang="de" href="{esc(domain + alternate_path(path, "de"))}">',
                f'<link rel="alternate" hreflang="ru" href="{esc(domain + alternate_path(path, "ru"))}">',
                f'<link rel="alternate" hreflang="x-default" href="{esc(domain + alternate_path(path, data["settings"]["default_language"]))}">',
            ]
        )
    if image_url:
        tags.append(f'<meta property="og:image" content="{esc(image_url)}">')
    return "\n    ".join(tags)


def header(data: dict, lang: str, current: str) -> str:
    t = data["translations"][lang]
    settings = data["settings"]
    other = "ru" if lang == "de" else "de"
    page_keys = {"dance", "flow", "schedule", "trainers", "rent", "studio", "privacy", "imprint", "terms"}
    switch_page = current if current in page_keys else ""
    switch_url = page_url(other, switch_page)
    nav = [
        ("dance", t["nav_dance"], page_url(lang, "dance")),
        ("flow", t["nav_flow"], page_url(lang, "flow")),
        ("schedule", t["nav_schedule"], page_url(lang, "schedule")),
        ("trainers", t["nav_trainers"], page_url(lang, "trainers")),
        ("rent", t["nav_rent"], page_url(lang, "rent")),
        ("studio", t["nav_studio"], page_url(lang, "studio")),
    ]
    nav_links = "".join(
        f'<a href="{url}"{(" aria-current=\"page\"" if current == key else "")}>{esc(label)}</a>'
        for key, label, url in nav
    )
    mobile_links = f'<a href="{page_url(lang)}">{esc(t["nav_home"])}</a>' + nav_links
    logo = f'<img src="{esc(settings["logo"])}" alt="{esc(settings["brand"])}" width="166" height="98">'
    return f'''
<a class="skip-link" href="#main">{esc(t["skip"])}</a>
<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="{page_url(lang)}" aria-label="{esc(settings["brand"])}">{logo}</a>
    <nav class="nav" aria-label="{esc(t["nav_home"])}">{nav_links}</nav>
    <div class="header-actions">
      <a class="lang-link" href="{switch_url}" hreflang="{other}" aria-label="{esc(data["translations"][other]["language_name"])}">{esc(t["switch_label"])}</a>
      <a class="button button-small" href="{booking_href(settings)}" {booking_attrs(settings)}{external_attrs(settings)} data-cta="header-booking">{esc(t["book"])}</a>
      <details class="mobile-menu">
        <summary aria-label="Menu"><span></span><span></span><span></span></summary>
        <nav class="mobile-menu-panel" aria-label="Mobile">{mobile_links}<a class="button" href="{booking_href(settings)}" {booking_attrs(settings)}{external_attrs(settings)} data-cta="mobile-menu-booking">{esc(t["book"])}</a></nav>
      </details>
    </div>
  </div>
</header>'''

def footer(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    phone_href = "tel:" + "".join(ch for ch in s["phone"] if ch.isdigit() or ch == "+")
    return f'''
<footer class="site-footer">
  <div class="container">
    <div class="footer-grid">
      <div class="footer-brand-block"><img class="footer-logo" src="{esc(s.get("logo_footer", s["logo"]))}" alt="{esc(s["brand"])}" width="430" height="385"><p>{esc(t["footer_text"])}</p><p>{esc(s["city"])} · {esc(s["address"])}</p></div>
      <div class="footer-column"><strong>{esc(t["nav_home"])}</strong><a href="{page_url(lang,"dance")}">{esc(t["nav_dance"])}</a><a href="{page_url(lang,"flow")}">{esc(t["nav_flow"])}</a><a href="{page_url(lang,"schedule")}">{esc(t["nav_schedule"])}</a><a href="{page_url(lang,"trainers")}">{esc(t["nav_trainers"])}</a><a href="{page_url(lang,"rent")}">{esc(t["nav_rent"])}</a></div>
      <div class="footer-column"><strong>{esc(t["footer_contact"])}</strong><a href="mailto:{esc(s["contact_email"])}">{esc(s["contact_email"])}</a><a href="{esc(phone_href)}">{esc(s["phone"])}</a><a href="{esc(s["instagram_url"])}" target="_blank" rel="noopener">Instagram ↗</a></div>
      <div class="footer-column"><strong>{esc(t["footer_legal"])}</strong><a href="{page_url(lang, "privacy")}">{esc(t["privacy"])}</a><a href="{page_url(lang, "imprint")}">{esc(t["imprint"])}</a><a href="{page_url(lang, "terms")}">{esc(t["terms"])}</a></div>
    </div>
    <div class="footer-bottom"><span>© {esc(s["brand"])} {date.today().year}</span><span>DANCE · FLOW · STUDIO</span></div>
  </div>
</footer>
<a class="button mobile-booking" href="{booking_href(s)}" {booking_attrs(s)}{external_attrs(s)} data-cta="mobile-sticky-booking">{esc(t["book"])}</a>'''

def booking_dialog(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    endpoint = str(s.get("google_apps_script_url", "")).strip()
    backend_enabled = bool(endpoint)
    dialog_text = t["dialog_text_online"] if backend_enabled else t["dialog_text_offline"]
    send_label = t["send_request_online"] if backend_enabled else t["send_request_offline"]
    return f'''
<dialog id="booking-dialog" aria-labelledby="booking-dialog-title">
  <div class="dialog-inner">
    <div class="dialog-head"><h2 id="booking-dialog-title">{esc(t["dialog_title"])}</h2><button class="close-button" type="button" data-dialog-close aria-label="{esc(t["close"])}">×</button></div>
    <p class="dialog-text">{esc(dialog_text)}</p>
    <form data-booking-form data-email="{esc(s["contact_email"])}" data-brand="{esc(s["brand"])}" data-backend-endpoint="{esc(endpoint)}" data-message-sending="{esc(t["booking_sending"])}" data-message-success="{esc(t["booking_success"])}" data-message-duplicate="{esc(t["booking_duplicate"])}" data-message-error="{esc(t["booking_error"])}" data-message-privacy="{esc(t["booking_privacy_error"])}">
      <input type="hidden" name="class_id">
      <input type="hidden" name="class_title">
      <input type="hidden" name="class_date">
      <input type="hidden" name="class_time">
      <input type="hidden" name="form_started_at">
      <div class="form-grid">
        <div class="field"><label for="booking-name">{esc(t["field_name"])}</label><input id="booking-name" name="name" autocomplete="name" required minlength="2"></div>
        <div class="field"><label for="booking-email">{esc(t["field_email"])}</label><input id="booking-email" name="email" type="email" autocomplete="email" required></div>
        <div class="field field-full"><label for="booking-phone">{esc(t["field_phone"])}</label><input id="booking-phone" name="phone" type="tel" autocomplete="tel"></div>
        <div class="field field-full"><label for="booking-course">{esc(t["field_course"])}</label><input id="booking-course" name="course" required></div>
        <div class="field field-full"><label for="booking-message">{esc(t["field_message"])}</label><textarea id="booking-message" name="message" placeholder="{esc(t["field_message_placeholder"])}"></textarea></div>
        <div class="field field-full booking-consent"><label><input name="privacy_accepted" type="checkbox" value="true" required><span>{esc(t["privacy_consent"])} <a href="{page_url(lang, "privacy")}" target="_blank" rel="noopener">{esc(t["privacy"])}</a>.</span></label></div>
        <div class="booking-honeypot" aria-hidden="true"><label>Website<input name="website" tabindex="-1" autocomplete="off"></label></div>
      </div>
      <p class="booking-status" data-booking-status role="status" aria-live="polite"></p>
      <div class="dialog-actions"><button class="button button-outline" type="button" data-dialog-close>{esc(t["close"])}</button><button class="button" type="submit">{esc(send_label)}</button></div>
    </form>
  </div>
</dialog>'''

def structured_data(data: dict, lang: str) -> str:
    s = data["settings"]
    domain = str(s.get("domain", ""))
    if not bool(s.get("indexable")) or "example.com" in domain:
        return ""
    payload = {
        "@context": "https://schema.org",
        "@type": "SportsActivityLocation",
        "name": s["brand"],
        "url": domain.rstrip("/") + page_url(lang),
        "email": s["contact_email"],
        "telephone": s["phone"],
        "address": s["address"],
        "sameAs": [s["instagram_url"]],
    }
    return '<script type="application/ld+json">' + json.dumps(payload, ensure_ascii=False) + "</script>"


def layout(data: dict, lang: str, current: str, title: str, description: str, body: str, path: str, image: str | None = None) -> str:
    s = data["settings"]
    return f'''<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{esc(title)} · {esc(s["brand"])}</title>
  {meta_tags(data, lang, title, description, path, image or s["hero_image"])}
  <meta name="theme-color" content="#050505">
  <link rel="icon" href="{esc(s["favicon"])}" type="image/png">
  <link rel="stylesheet" href="/assets/styles.css">
  <script defer src="/assets/app.js"></script>
  {structured_data(data, lang)}
</head>
<body>
  <noscript><div class="no-js">JavaScript is only used for filters and the booking dialog. The pages remain readable without it.</div></noscript>
  {header(data, lang, current)}
  <main id="main">{body}</main>
  {footer(data, lang)}
  {booking_dialog(data, lang)}
</body>
</html>'''


def hero_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    booking_badge = t["hero_badge_3_online"] if (str(s.get("booking_url", "")).strip() or str(s.get("google_apps_script_url", "")).strip()) else t["hero_badge_3_offline"]
    badges = "".join(f'<span class="badge">{esc(value)}</span>' for value in (t["hero_badge_1"], t["hero_badge_2"], booking_badge))
    return f'''
<section class="hero">
  <div class="container hero-shell">
    <div class="hero-copy">
      <div class="hero-copy-content"><p class="kicker gold">{esc(t["hero_kicker"])}</p><h1 class="display">{esc(t["hero_title"])}</h1><p class="lede">{esc(t["hero_text"])}</p><div class="hero-actions"><a class="button button-gold" href="{page_url(lang,"schedule")}" data-cta="hero-schedule">{esc(t["hero_primary"])}</a><a class="button button-ghost" href="#directions" data-cta="hero-directions">{esc(t["hero_secondary"])}</a></div></div>
      <div class="hero-bottom">{badges}</div>
    </div>
    <div class="hero-media"><img src="{esc(s["hero_image"])}" alt="" width="900" height="1200" fetchpriority="high"><div class="hero-media-shade"></div><div class="hero-media-label"><strong>DANCE</strong><span>×</span><strong>FLOW</strong></div></div>
  </div>
</section>'''

def direction_card(data: dict, lang: str, item: dict, index: int) -> str:
    t = data["translations"][lang]
    programs = "".join(f'<li><span>{esc(loc(p["name"], lang))}</span><small>{esc(loc(p["level"], lang))}</small></li>' for p in item["programs"])
    return f'''
<article class="direction-card direction-{esc(item["slug"])}">
  <div class="direction-image"><img src="{esc(item["image"])}" alt="{esc(loc(item["title"], lang))}" width="900" height="1050" loading="lazy"><span class="direction-index">0{index}</span></div>
  <div class="direction-content"><p class="direction-code">{esc(item["code"])}</p><h3>{esc(loc(item["title"], lang))}</h3><p class="direction-tagline">{esc(loc(item["tagline"], lang))}</p><p>{esc(loc(item["summary"], lang))}</p><div class="programs"><span>{esc(t["programs_label"])}</span><ul>{programs}</ul></div><a class="text-link" href="{page_url(lang, item["slug"])}">{esc(t["open_direction"])} <span aria-hidden="true">↗</span></a></div>
</article>'''


def directions_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    cards = "".join(direction_card(data, lang, item, i) for i, item in enumerate(data["directions"], 1))
    return f'''
<section class="section directions-section" id="directions"><div class="container"><div class="section-heading"><div><p class="kicker">{esc(t["directions_kicker"])}</p><h2 class="h2">{esc(t["directions_title"])}</h2></div><p class="lede">{esc(t["directions_text"])}</p></div><div class="directions-grid">{cards}</div></div></section>'''


def choice_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    return f'''
<section class="choice-section"><div class="container"><h2>{esc(t["why_title"])}</h2><div class="choice-grid"><a href="{page_url(lang,"dance")}" class="choice-item"><span>DANCE</span><p>{esc(t["why_dance"])}</p><b>↗</b></a><a href="{page_url(lang,"flow")}" class="choice-item"><span>FLOW</span><p>{esc(t["why_flow"])}</p><b>↗</b></a></div></div></section>'''


def schedule_component(data: dict, lang: str, page: bool = False, preset_direction: str | None = None) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    day_chips = "".join(f'<button class="filter-chip" type="button" data-filter-kind="day" data-filter-value="{day}" aria-pressed="false">{esc(label)}</button>' for day, label in t["days"].items())
    direction_chips = ""
    if preset_direction is None:
        direction_chips = '<div class="filter-row direction-filters">' + f'<button class="filter-chip" type="button" data-filter-kind="direction" data-filter-value="all" aria-pressed="false">{esc(t["filter_all"])}</button>' + "".join(f'<button class="filter-chip" type="button" data-filter-kind="direction" data-filter-value="{esc(item["slug"])}" aria-pressed="false">{esc(item["code"])}</button>' for item in data["directions"]) + "</div>"
    rows = []
    for item in data["schedule"]:
        if preset_direction and item["direction"] != preset_direction:
            continue
        direction = direction_by_slug(data, item["direction"])
        title = loc(item["title"], lang)
        spots_text = t["spot"] if item["spots"] == 1 else t["spots"]
        course = f'{title}, {t["days"][item["day"]]} {item["time"]}'
        class_id = str(item.get("id") or f'{item.get("program", item["direction"])}-{item["day"]}-{item["time"].replace(":", "")}')
        rows.append(f'''
<article class="schedule-row" data-day="{esc(item["day"])}" data-direction="{esc(item["direction"])}"><div class="schedule-time">{esc(item["time"])}</div><div class="schedule-main"><div class="schedule-label"><span>{esc(direction["code"])}</span><small>{esc(loc(item["level"],lang))}</small></div><h3>{esc(title)}</h3></div><p class="schedule-meta">{esc(item["duration"])} {esc(t["minutes"])}</p><div class="schedule-action"><div class="schedule-spots">{esc(item["spots"])} {esc(spots_text)}</div><a class="button button-small{' button-light' if not page else ' button-gold'}" href="{booking_href(s)}" {booking_attrs(s, course, class_id, t["days"][item["day"]], item["time"])}{external_attrs(s)}>{esc(t["reserve"])}</a></div></article>''')
    wrapper_class = "page-schedule" if page else ""
    initial = preset_direction or "all"
    return f'''<div class="{wrapper_class}" data-schedule data-initial-direction="{esc(initial)}" data-schedule-loading-text="{esc(t["schedule_loading"])}"><div class="schedule-toolbar">{direction_chips}<div class="filter-row day-filters">{day_chips}</div></div><div class="schedule-list">{"".join(rows)}<p class="schedule-empty" data-schedule-empty hidden>{esc(t["empty_schedule"])}</p></div></div>'''


def schedule_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    return f'''
<section class="section section-dark" id="schedule"><div class="container"><div class="section-heading"><div><p class="kicker gold">{esc(t["schedule_kicker"])}</p><h2 class="h2">{esc(t["schedule_title"])}</h2></div><p class="lede">{esc(t["schedule_text"])}</p></div>{schedule_component(data,lang)}</div></section>'''


def trainer_card(data: dict, lang: str, trainer: dict) -> str:
    t = data["translations"][lang]
    image = str(trainer.get("image", "")).strip()
    if image:
        visual = f'<div class="trainer-visual"><img src="{esc(image)}" alt="{esc(loc(trainer["name"],lang))}" width="760" height="900" loading="lazy"></div>'
    else:
        visual = f'<div class="trainer-visual trainer-placeholder" aria-label="{esc(t["trainer_placeholder"])}"><span>{esc(trainer.get("initials","LF"))}</span><small>LESCH FLOW</small></div>'
    return f'''<article class="trainer-card">{visual}<div class="trainer-copy"><p>{esc(loc(trainer["role"],lang))}</p><h3>{esc(loc(trainer["name"],lang))}</h3><div>{esc(loc(trainer["bio"],lang))}</div></div></article>'''


def trainers_section(data: dict, lang: str, compact: bool = False) -> str:
    t = data["translations"][lang]
    trainers = data["trainers"][:3] if compact else data["trainers"]
    cards = "".join(trainer_card(data, lang, item) for item in trainers)
    cls = " trainers-compact" if compact else ""
    actions = f'<div class="section-actions"><a class="button button-outline" href="{page_url(lang,"trainers")}">{esc(t["team_cta"])}</a><a class="text-link" href="{page_url(lang,"schedule")}">{esc(t["team_schedule"])} ↗</a></div>' if compact else f'<div class="section-actions"><a class="button" href="{page_url(lang,"schedule")}">{esc(t["team_schedule"])}</a></div>'
    return f'''<section class="section trainers-section{cls}" id="trainers"><div class="container"><div class="section-heading"><div><p class="kicker">{esc(t["team_kicker"])}</p><h2 class="h2">{esc(t["team_title"])}</h2></div><p class="lede">{esc(t["team_text"])}</p></div><div class="trainers-grid">{cards}</div>{actions}</div></section>'''


def founder_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    f = data["founder"]
    return f'''
<section class="section founder-section" id="founder"><div class="container founder-grid"><div class="founder-image"><img src="{esc(f["image"])}" alt="" width="800" height="1000" loading="lazy"><div class="founder-mark">L</div></div><div class="founder-copy"><p class="kicker">{esc(t["founder_kicker"])}</p><p class="founder-role">{esc(loc(f["role"],lang))}</p><h2 class="h2">{esc(loc(f["title"],lang))}</h2><p class="lede">{esc(loc(f["text"],lang))}</p><a class="button button-outline" href="{page_url(lang,"studio")}">{esc(t["founder_button"])}</a></div></div></section>'''


def pricing_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    cards = []
    for item in data["prices"]:
        featured = " is-featured" if item.get("featured") else ""
        pill = f'<span class="price-pill">{esc(t["popular"])}</span>' if item.get("featured") else '<span class="price-pill">LESCH</span>'
        cards.append(f'''<article class="price-card{featured}">{pill}<h3>{esc(loc(item["name"],lang))}</h3><div class="price-value">{esc(item["price"])}</div><p>{esc(loc(item["detail"],lang))}</p></article>''')
    return f'''<section class="section pricing-section" id="prices"><div class="container"><div class="section-heading"><div><p class="kicker">{esc(t["prices_kicker"])}</p><h2 class="h2">{esc(t["prices_title"])}</h2></div><p class="lede">{esc(t["prices_text"])}</p></div><div class="pricing-grid">{"".join(cards)}</div><div class="section-actions centered"><a class="button" href="{page_url(lang,"schedule")}" data-cta="pricing-schedule">{esc(t["prices_cta"])}</a></div></div></section>'''

def studio_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    features = "".join(f'<div class="feature">{esc(item)}</div>' for item in t["studio_features"])
    return f'''
<section class="section studio-section"><div class="container"><div class="section-heading"><div><p class="kicker">{esc(t["studio_kicker"])}</p><h2 class="h2">{esc(t["studio_title"])}</h2></div><p class="lede">{esc(t["studio_text"])}</p></div><div class="studio-grid"><div class="studio-photo studio-photo-main"><img src="{esc(s["studio_image"])}" alt="" width="1200" height="820" loading="lazy"></div><div class="studio-photo"><img src="{esc(s["flow_image"])}" alt="" width="1200" height="900" loading="lazy"></div><div class="studio-brand"><img src="{esc(s["logo_primary"])}" alt="{esc(s["brand"])}" width="600" height="600" loading="lazy"></div></div><div class="feature-strip">{features}</div><div class="section-actions"><a class="button button-outline" href="{page_url(lang,"studio")}">{esc(t["founder_button"])}</a><a class="text-link" href="{page_url(lang,"rent")}">{esc(t["rent_secondary"])} ↗</a></div></div></section>'''

def rental_section(data: dict, lang: str, detailed: bool = False) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    rental = data["rental"]
    uses = "".join(f'<li>{esc(item)}</li>' for item in rental["uses"][lang])
    features = "".join(f'<li>{esc(item)}</li>' for item in rental["features"][lang])
    if detailed:
        return f'''<section class="section rental-detail"><div class="container rental-detail-grid"><div class="rental-detail-gallery" aria-label="{esc(loc(rental["title"],lang))}"><figure class="rental-detail-photo rental-detail-photo-main"><img src="{esc(s["rental_image"])}" alt="" width="1200" height="900"></figure><figure class="rental-detail-photo rental-detail-photo-secondary"><img src="{esc(s["rental_detail_image"])}" alt="" width="900" height="1100"></figure></div><div class="rental-detail-copy"><p class="kicker">{esc(t["rent_kicker"])}</p><h2 class="h2">{esc(loc(rental["title"],lang))}</h2><p class="lede">{esc(loc(rental["summary"],lang))}</p><div class="rental-lists"><div><h3>{esc(t["rent_uses_title"])}</h3><ul>{uses}</ul></div><div><h3>{esc(t["rent_features_title"])}</h3><ul>{features}</ul></div></div><div class="rental-note"><strong>{esc(t["rent_note_title"])}</strong><p>{esc(loc(rental["note"],lang))}</p></div><a class="button" href="#booking-dialog" {inquiry_attrs(loc(rental["title"],lang))} data-cta="rental-detail-inquiry">{esc(t["rent_primary"])}</a></div></div></section>'''
    return f'''<section class="section rental-section" id="rent"><div class="container rental-panel"><div class="rental-image"><img src="{esc(s["rental_image"])}" alt="" width="1200" height="900" loading="lazy"><span>STUDIO RENTAL</span></div><div class="rental-copy"><p class="kicker gold">{esc(t["rent_kicker"])}</p><h2 class="h2">{esc(t["rent_title"])}</h2><p class="lede">{esc(t["rent_text"])}</p><ul class="rental-use-list">{uses}</ul><div class="hero-actions"><a class="button button-gold" href="#booking-dialog" {inquiry_attrs(loc(rental["title"],lang))} data-cta="rental-home-inquiry">{esc(t["rent_primary"])}</a><a class="button button-ghost" href="{page_url(lang,"rent")}">{esc(t["rent_secondary"])}</a></div></div></div></section>'''


def faq_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    faqs = "".join(f'<details class="faq"><summary>{esc(item["q"])}</summary><p>{esc(item["a"])}</p></details>' for item in t["faq"])
    return f'''<section class="section faq-section"><div class="container faq-grid"><div><p class="kicker">{esc(t["faq_kicker"])}</p><h2 class="h2">{esc(t["faq_title"])}</h2></div><div class="faq-list">{faqs}</div></div></section>'''


def cta_section(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    return f'''<section class="section cta-section"><div class="container"><div class="cta-panel"><div><p class="kicker gold">DANCE · FLOW</p><h2 class="h2">{esc(t["cta_title"])}</h2><p class="lede">{esc(t["cta_text"])}</p></div><div class="cta-actions"><a class="button button-gold" href="{booking_href(s)}" {booking_attrs(s)}{external_attrs(s)} data-cta="final-booking">{esc(t["cta_primary"])}</a><a class="button button-ghost" href="{page_url(lang,"schedule")}" data-cta="final-schedule">{esc(t["cta_secondary"])}</a></div></div></div></section>'''

def home_page(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    body = (
        hero_section(data, lang)
        + directions_section(data, lang)
        + choice_section(data, lang)
        + schedule_section(data, lang)
        + trainers_section(data, lang, compact=True)
        + pricing_section(data, lang)
        + studio_section(data, lang)
        + rental_section(data, lang)
        + faq_section(data, lang)
        + cta_section(data, lang)
    )
    return layout(data, lang, "home", t["hero_title"], t["hero_text"], body, page_url(lang))

def page_hero(kicker: str, title: str, text: str, code: str | None = None) -> str:
    code_markup = f'<span class="page-code">{esc(code)}</span>' if code else ""
    return f'<section class="page-hero"><div class="container">{code_markup}<p class="kicker gold">{esc(kicker)}</p><h1 class="display">{esc(title)}</h1><p class="lede">{esc(text)}</p></div></section>'


def direction_page(data: dict, lang: str, slug: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    item = direction_by_slug(data, slug)
    programs = "".join(
        f'''<article class="program-card"><span>{esc(loc(p["level"],lang))}</span><h2>{esc(loc(p["name"],lang))}</h2><p>{esc(loc(p["text"],lang))}</p><a class="button button-small" href="{booking_href(s)}" {booking_attrs(s, loc(p["name"],lang))}{external_attrs(s)} data-cta="program-booking">{esc(t["program_book"])}</a></article>'''
        for p in item["programs"]
    )
    benefits = "".join(f'<li>{esc(value)}</li>' for value in item["benefits"][lang])
    title_key = "dance_page_title" if slug == "dance" else "flow_page_title"
    hero = f'''
<section class="direction-page-hero direction-{esc(slug)}"><div class="container direction-page-grid"><div class="direction-page-copy"><p class="kicker gold">{esc(item["code"])}</p><h1 class="display">{esc(t[title_key])}</h1><p class="lede">{esc(loc(item["summary"],lang))}</p><div class="hero-actions"><a class="button button-gold" href="#programs">{esc(t["programs_label"])}</a><a class="button button-ghost" href="#direction-schedule">{esc(t["direction_schedule"])}</a></div></div>{stream_banner(data, lang, item)}</div></section>'''
    program_section = f'''<section class="section" id="programs"><div class="container"><div class="section-heading"><div><p class="kicker">{esc(t["programs_label"])}</p><h2 class="h2">{esc(loc(item["tagline"],lang))}</h2></div><p class="lede">{esc(loc(item["summary"],lang))}</p></div><div class="program-grid">{programs}</div></div></section>'''
    benefit_section = f'''<section class="benefit-section"><div class="container benefit-grid"><h2>{esc(t["direction_benefits"])}</h2><ul>{benefits}</ul></div></section>'''
    schedule = f'''<section class="section section-dark" id="direction-schedule"><div class="container"><div class="section-heading"><div><p class="kicker gold">{esc(t["schedule_kicker"])}</p><h2 class="h2">{esc(t["direction_schedule"])}</h2></div><p class="lede">{esc(t["schedule_text"])}</p></div>{schedule_component(data,lang,preset_direction=slug)}</div></section>'''
    body = hero + program_section + benefit_section + schedule + trainers_section(data, lang, compact=True) + cta_section(data, lang)
    return layout(data, lang, slug, t[title_key], loc(item["summary"],lang), body, page_url(lang,slug), item["image"])

def schedule_page(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    body = page_hero(t["schedule_kicker"], t["schedule_page_title"], t["schedule_text"], "DANCE × FLOW") + f'<section class="page-content"><div class="container">{schedule_component(data,lang,True)}</div></section>' + cta_section(data, lang)
    return layout(data, lang, "schedule", t["schedule_page_title"], t["schedule_text"], body, page_url(lang,"schedule"))


def studio_page(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    f = data["founder"]
    features = "".join(f'<div class="feature">{esc(item)}</div>' for item in t["studio_features"])
    founder = f'''<section class="page-content" id="founder"><div class="container founder-grid"><div class="founder-image"><img src="{esc(f["image"])}" alt="" width="800" height="1000"></div><div class="founder-copy"><p class="kicker">{esc(t["founder_kicker"])}</p><p class="founder-role">{esc(loc(f["role"],lang))}</p><h2 class="h2">{esc(loc(f["title"],lang))}</h2><p class="lede">{esc(loc(f["text"],lang))}</p></div></div></section>'''
    gallery = f'''<section class="section studio-page-gallery"><div class="container"><div class="studio-grid"><div class="studio-photo studio-photo-main"><img src="{esc(s["studio_image"])}" alt="" width="1200" height="820"></div><div class="studio-photo"><img src="{esc(s["flow_image"])}" alt="" width="1200" height="900"></div><div class="studio-brand"><img src="{esc(s["logo_primary"])}" alt="{esc(s["brand"])}" width="600" height="600"></div></div><div class="feature-strip">{features}</div><div class="contact-card"><div><p class="kicker gold">{esc(s["city"])}</p><h2 class="h3">{esc(s["brand"])}</h2><p>{esc(s["address"])}</p></div><div><a class="button button-gold" href="mailto:{esc(s["contact_email"])}">{esc(s["contact_email"])}</a></div></div></div></section>'''
    body = page_hero(t["studio_kicker"], t["studio_page_title"], t["studio_text"], "LESCH") + studio_video_section(data, lang) + founder + trainers_section(data, lang) + gallery + rental_section(data, lang) + cta_section(data, lang)
    return layout(data, lang, "studio", t["studio_page_title"], t["studio_text"], body, page_url(lang,"studio"), s["studio_image"])

def trainers_page(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    body = page_hero(t["team_kicker"], t["trainers_page_title"], t["trainers_page_text"], "TEAM") + trainers_section(data, lang) + cta_section(data, lang)
    return layout(data, lang, "trainers", t["trainers_page_title"], t["trainers_page_text"], body, page_url(lang,"trainers"), data["founder"]["image"])


def rental_page(data: dict, lang: str) -> str:
    t = data["translations"][lang]
    faqs = "".join(f'<details class="faq"><summary>{esc(item["q"])}</summary><p>{esc(item["a"])}</p></details>' for item in t["rental_faq"])
    faq = f'''<section class="section faq-section"><div class="container faq-grid"><div><p class="kicker">{esc(t["rent_kicker"])}</p><h2 class="h2">{esc(t["rental_faq_title"])}</h2></div><div class="faq-list">{faqs}</div></div></section>'''
    body = page_hero(t["rent_kicker"], t["rent_page_title"], t["rent_page_text"], "RENT") + rental_section(data, lang, detailed=True) + studio_video_section(data, lang) + faq + cta_section(data, lang)
    return layout(data, lang, "rent", t["rent_page_title"], t["rent_page_text"], body, page_url(lang,"rent"), data["settings"]["rental_image"])


def legal_page(data: dict, lang: str, kind: str) -> str:
    t = data["translations"][lang]
    s = data["settings"]
    titles = {"privacy": t["privacy"], "imprint": t["imprint"], "terms": t["terms"]}
    title = titles[kind]
    if kind == "imprint":
        content = f'''<div class="legal-warning">{esc(t["legal_placeholder"])}</div><h2>{esc(s["legal_name"])}</h2><p>{esc(s["address"])}</p><p>E-Mail: {esc(s["contact_email"])}<br>Telefon: {esc(s["phone"])}</p><h2>Vertretung</h2><p>{esc(s["legal_representative"])}</p><h2>Steuerangaben</h2><p>{esc(s["legal_tax_id"])}</p>'''
    elif kind == "privacy":
        if lang == "ru":
            content = f'''<div class="legal-warning">{esc(t["legal_placeholder"])}</div><h2>Ответственное лицо</h2><p>{esc(s["legal_name"])}<br>{esc(s["address"])}<br>{esc(s["contact_email"])}</p><h2>Хостинг</h2><p>Сайт размещается на самостоятельно управляемом сервере в Европейском союзе. До запуска необходимо указать провайдера, сроки хранения логов и фактические меры защиты.</p><h2>Заявки на занятия и аренду</h2><p>При активированной онлайн-форме введённые имя, email, телефон, выбранное занятие и сообщение передаются через Google Apps Script и сохраняются в Google Sheets для обработки заявки. Через Brevo отправляется подтверждение клиенту и уведомление студии. До запуска необходимо юридически проверить договоры обработки данных, правовое основание, место обработки и срок удаления записей.</p><h2>Расписание</h2><p>Актуальное расписание может загружаться из Google Sheets через публичный endpoint Google Apps Script. В этом запросе не требуется передавать персональные данные.</p><h2>Видео</h2><p>Видео могут предоставляться через Cloudflare Stream. Сведения о провайдере, основании обработки и передаче данных должны соответствовать фактической настройке.</p><h2>Данные о здоровье</h2><p>Форма не предназначена для медицинских или иных чувствительных данных. Не указывайте сведения о здоровье в свободном сообщении.</p>'''
        else:
            content = f'''<div class="legal-warning">{esc(t["legal_placeholder"])}</div><h2>Verantwortliche Stelle</h2><p>{esc(s["legal_name"])}<br>{esc(s["address"])}<br>{esc(s["contact_email"])}</p><h2>Hosting</h2><p>Die Website wird auf einem selbst verwalteten Server in der Europäischen Union bereitgestellt. Anbieter, Log-Speicherdauer und tatsächliche Schutzmaßnahmen müssen vor dem Livegang konkret ergänzt werden.</p><h2>Kurs- und Mietanfragen</h2><p>Bei aktivierter Online-Anfrage werden Name, E-Mail-Adresse, optionale Telefonnummer, gewählter Termin und Nachricht über Google Apps Script übertragen und zur Bearbeitung in Google Sheets gespeichert. Brevo versendet die Bestätigung an die anfragende Person und eine Benachrichtigung an das Studio. Auftragsverarbeitung, Rechtsgrundlage, Verarbeitungsort und Löschfrist müssen vor dem Livegang rechtlich geprüft und konkret angegeben werden.</p><h2>Kursplan</h2><p>Der aktuelle Kursplan kann über einen öffentlichen Google-Apps-Script-Endpunkt aus Google Sheets geladen werden. Dafür müssen keine personenbezogenen Angaben übermittelt werden.</p><h2>Videos</h2><p>Videos können über Cloudflare Stream bereitgestellt werden. Anbieterangaben, Rechtsgrundlage und Datenübermittlung müssen der tatsächlichen Konfiguration entsprechen.</p><h2>Gesundheitsdaten</h2><p>Das Formular ist nicht für medizinische oder andere sensible Angaben vorgesehen. Bitte keine Gesundheitsdaten in das freie Nachrichtenfeld eintragen.</p>'''
    else:
        content = f'''<div class="legal-warning">{esc(t["legal_placeholder"])}</div><h2>Buchung und Zahlung</h2><p>Preise, Gültigkeit von Karten, Stornierungsfristen, Rückerstattungen und Regeln für Nichterscheinen müssen vom Betreiber festgelegt und rechtlich geprüft werden.</p><h2>Teilnahme</h2><p>Teilnehmerinnen prüfen eigenverantwortlich, ob sie an einem Kurs teilnehmen können. Auf dieser Website werden keine Gesundheitsangaben erhoben.</p><h2>Haftung und Hausordnung</h2><p>Die endgültigen Regelungen müssen zur tatsächlichen Studioorganisation passen und vor dem Livegang ergänzt werden.</p>'''
    body = page_hero(t["footer_legal"], title, t["legal_placeholder"], "LEGAL") + f'<section class="page-content"><div class="container"><article class="legal-card">{content}</article></div></section>'
    return layout(data, lang, kind, title, t["legal_placeholder"], body, page_url(lang,kind))


def root_page(data: dict) -> str:
    default_lang = data["settings"]["default_language"]
    brand = data["settings"]["brand"]
    return f'''<!doctype html><html lang="{default_lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="0;url=/{default_lang}/"><title>{esc(brand)}</title></head><body><p><a href="/{default_lang}/">Continue</a></p></body></html>'''


def not_found_page(data: dict) -> str:
    brand = esc(data["settings"]["brand"])
    return f'''<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><link rel="stylesheet" href="/assets/styles.css"><title>404 · {brand}</title></head><body class="dark-page"><main class="page-content"><div class="container"><p class="kicker gold">404</p><h1 class="display">Seite nicht gefunden</h1><p class="lede">Страница не найдена.</p><div class="hero-actions"><a class="button button-gold" href="/de/">Deutsch</a><a class="button button-ghost" href="/ru/">Русский</a></div></div></main></body></html>'''


def redirect_page(target: str) -> str:
    return f'''<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={esc(target)}"><meta name="robots" content="noindex"></head><body><a href="{esc(target)}">Continue</a></body></html>'''


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build() -> None:
    data = load_data()
    ensure_media(data)
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(PUBLIC / "media", DIST / "media")
    (DIST / "assets").mkdir()
    shutil.copy2(STATIC / "styles.css", DIST / "assets" / "styles.css")
    shutil.copy2(STATIC / "app.js", DIST / "assets" / "app.js")

    write(DIST / "index.html", root_page(data))
    write(DIST / "404.html", not_found_page(data))
    for lang in LANGS:
        write(DIST / lang / "index.html", home_page(data, lang))
        write(DIST / lang / "dance" / "index.html", direction_page(data, lang, "dance"))
        write(DIST / lang / "flow" / "index.html", direction_page(data, lang, "flow"))
        write(DIST / lang / "schedule" / "index.html", schedule_page(data, lang))
        write(DIST / lang / "studio" / "index.html", studio_page(data, lang))
        write(DIST / lang / "trainers" / "index.html", trainers_page(data, lang))
        write(DIST / lang / "rent" / "index.html", rental_page(data, lang))
        for kind in ("privacy", "imprint", "terms"):
            write(DIST / lang / kind / "index.html", legal_page(data, lang, kind))

    indexable = bool(data["settings"].get("indexable")) and "example.com" not in data["settings"]["domain"]
    robots = (
        "User-agent: *\nAllow: /\nSitemap: " + data["settings"]["domain"].rstrip("/") + "/sitemap.xml\n"
        if indexable else "User-agent: *\nDisallow: /\n"
    )
    write(DIST / "robots.txt", robots)
    write(DIST / "healthz", "ok\n")

    if indexable:
        base = data["settings"]["domain"].rstrip("/")
        pages = ("", "dance", "flow", "schedule", "studio", "trainers", "rent", "privacy", "imprint", "terms")
        urls = [page_url(lang, page) for lang in LANGS for page in pages]
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f'<url><loc>{esc(base + url)}</loc></url>' for url in urls) + "</urlset>"
        write(DIST / "sitemap.xml", xml)

    html_files = list(DIST.rglob("*.html"))
    total_kb = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file()) // 1024
    print(f"Build complete: {len(html_files)} HTML pages, {total_kb} KB total")


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        raise
