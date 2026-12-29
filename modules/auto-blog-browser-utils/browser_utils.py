"""Playwright 영속 브라우저 컨텍스트 관련 공용 유틸리티."""

import os
from datetime import datetime

from playwright.sync_api import BrowserContext, Page, Playwright

from app.config import DEBUG_SHOTS_DIR, PROFILES_DIR
from app.publishers.clipboard_win import set_html_clipboard, set_image_clipboard, set_text_clipboard

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def open_persistent_context(playwright: Playwright, profile_name: str, headless: bool) -> BrowserContext:
    profile_dir = PROFILES_DIR / profile_name
    profile_dir.mkdir(parents=True, exist_ok=True)

    args = ["--disable-blink-features=AutomationControlled"]
    # 헤드리스는 네이버 로그인 세션이 풀린다. 게임 화면을 가리지 않으려면 창을 화면 밖에 둔다.
    if not headless and os.environ.get("OFFSCREEN", "").strip().lower() in {"1", "true", "yes", "on"}:
        args.append("--window-position=-32000,-32000")
    context = playwright.chromium.launch_persistent_context(
        str(profile_dir),
        headless=headless,
        viewport={"width": 1440, "height": 1000},
        locale="ko-KR",
        user_agent=USER_AGENT,
        args=args,
    )
    return context


def get_or_create_page(context: BrowserContext) -> Page:
    return context.pages[0] if context.pages else context.new_page()


def paste_html_into(page: Page, html: str, plain_text: str = "", replace: bool = True) -> None:
    """이미 포커스된 영역에 HTML을 붙여넣는다. replace=False면 기존 글을 지우지 않는다."""
    set_html_clipboard(html, plain_text)
    if replace:
        page.keyboard.press("Control+a")
    page.keyboard.press("Control+v")


def paste_image_into(page: Page, path: str) -> None:
    set_image_clipboard(path)
    page.keyboard.press("Control+v")


def paste_text_into(page: Page, text: str) -> None:
    set_text_clipboard(text)
    page.keyboard.press("Control+a")
    page.keyboard.press("Control+v")


def save_debug_screenshot(page: Page, tag: str) -> str:
    DEBUG_SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = DEBUG_SHOTS_DIR / f"{tag}_{ts}.png"
    try:
        page.screenshot(path=str(path), full_page=True)
    except Exception:
        pass
    return str(path)
