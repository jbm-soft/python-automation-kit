# -*- coding: utf-8 -*-
"""예약 시각이 된 글 한 편만 네이버에 발행한다.

아이디와 비밀번호는 .env 의 NAVER_ID, NAVER_PW 만 읽는다.
한 번 실행할 때 한 편만 올리고, 성공하면 다음 글부터 6시간 간격을 다시 맞춘다.
"""

from __future__ import annotations

import json
import os
import re
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, r"D:\auto_blog")

from playwright.sync_api import sync_playwright

from app.publishers.browser_utils import paste_html_into, paste_image_into, paste_text_into
from app.publishers.clipboard_win import set_text_clipboard
from app.publishers.naver import NaverPublisher

QUEUE = ROOT / "queue" / "schedule.json"
LOG = ROOT / "data" / "publish.log"
LOCK = ROOT / "data" / "publish.lock"
SHOTS = ROOT / "debug_screenshots"
PROFILE = ROOT / "browser_profiles" / "naver"
KST = timezone(timedelta(hours=9))
ENV = ROOT / ".env"


def log(message: str) -> None:
    line = f"[{datetime.now(KST).strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("cp949", "replace").decode("cp949"), flush=True)


def load_env() -> None:
    if not ENV.exists():
        return
    for raw in ENV.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def load_state() -> dict:
    return json.loads(QUEUE.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    QUEUE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def due_post(state: dict) -> dict | None:
    now = datetime.now(KST)
    waiting = []
    for post in state["posts"]:
        if post.get("status") != "queued":
            continue
        when = datetime.fromisoformat(post["scheduled_at"])
        if when <= now:
            waiting.append(post)
    if not waiting:
        return None
    waiting.sort(key=lambda item: item["scheduled_at"])
    return waiting[0]


def images_ready(post: dict) -> bool:
    folder = ROOT / "queue" / post["slug"] / "images"
    names = ["01-hero.jpg", "02", "03", "04", "05"]
    files = list(folder.glob("*.jpg"))
    return len(files) >= 5 and all(path.stat().st_size > 10000 for path in files)


def shot(page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    try:
        page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=False)
    except Exception as exc:  # noqa: BLE001
        log(f"화면 저장 실패 {name}: {exc}")


def keep_login(page) -> None:
    for selector in ("#keep", "#nvlong", "input[name='nvlong']"):
        box = page.locator(selector)
        try:
            if box.count() > 0 and not box.first.is_checked():
                box.first.check(timeout=2000)
                return
        except Exception:
            continue
    try:
        label = page.get_by_text("로그인 상태 유지", exact=False)
        if label.count() > 0:
            label.first.click(timeout=2000)
    except Exception:
        pass


def solve_captcha(page) -> bool:
    prompt = page.get_by_placeholder("정답을 입력해 주세요")
    if prompt.count() == 0:
        return True
    answer_path = SHOTS / "captcha_answer.txt"
    if answer_path.exists():
        answer_path.unlink()
    SHOTS.mkdir(parents=True, exist_ok=True)
    image_path = SHOTS / "captcha_image.png"
    saved = False
    for selector in ("#captchaimg", "img#captcha", ".captcha_img img", "img[id*='captcha']", "img[src*='captcha']"):
        image = page.locator(selector)
        try:
            if image.count() > 0:
                image.first.screenshot(path=str(image_path))
                saved = True
                break
        except Exception:
            continue
    shot(page, "captcha")
    if not saved:
        image_path = SHOTS / "captcha.png"
    question = ""
    try:
        question = page.locator("#captcha_info, .captcha_message, #captcha").first.inner_text(timeout=1500)
    except Exception:
        pass
    log(f"보안문자 대기. 이미지={image_path} 문구={question}")
    for _ in range(180):
        if answer_path.exists():
            answer = answer_path.read_text(encoding="utf-8").strip()
            answer_path.unlink()
            log("보안문자 답을 입력합니다.")
            page.get_by_placeholder("정답을 입력해 주세요").first.fill(answer, timeout=5000)
            page.wait_for_timeout(300)
            page.get_by_role("button", name="확인").first.click(timeout=5000)
            page.wait_for_timeout(2500)
            shot(page, "captcha_submitted")
            if page.get_by_placeholder("정답을 입력해 주세요").count() == 0:
                return True
            log("보안문자가 맞지 않습니다. 새 화면을 기다립니다.")
            if answer_path.exists():
                answer_path.unlink()
            try:
                question = page.locator("#captcha_info, .captcha_message, #captcha").first.inner_text(timeout=1500)
                log(f"새 보안문자 문구={question}")
            except Exception:
                pass
            for selector in ("#captchaimg", "img#captcha", ".captcha_img img", "img[id*='captcha']", "img[src*='captcha']"):
                image = page.locator(selector)
                try:
                    if image.count() > 0:
                        image.first.screenshot(path=str(SHOTS / "captcha_image.png"))
                        break
                except Exception:
                    continue
            shot(page, "captcha")
        page.wait_for_timeout(1000)
    log("보안문자 답을 받지 못했습니다.")
    return False


def fill_login(page, user_id: str, password: str) -> None:
    page.locator("#id").click(timeout=8000)
    set_text_clipboard(user_id)
    page.keyboard.press("Control+a")
    page.keyboard.press("Control+v")
    page.wait_for_timeout(200)
    page.locator("#pw").click(timeout=8000)
    set_text_clipboard(password)
    page.keyboard.press("Control+a")
    page.keyboard.press("Control+v")
    keep_login(page)
    page.wait_for_timeout(200)
    page.get_by_role("button", name="로그인").first.click(timeout=8000)
    page.wait_for_timeout(2500)


def login_if_needed(page) -> bool:
    page.goto("https://blog.naver.com/GoBlogWrite.naver", wait_until="load", timeout=30000)
    page.wait_for_timeout(1500)
    if "nidlogin" not in page.url:
        log("저장된 로그인으로 글쓰기 화면에 들어갔습니다.")
        return True
    user_id = os.environ.get("NAVER_ID", "").strip()
    password = os.environ.get("NAVER_PW", "").strip()
    if not user_id or not password:
        log("NAVER_ID 또는 NAVER_PW 가 없습니다.")
        return False
    page.goto("https://nid.naver.com/nidlogin.login", wait_until="load", timeout=30000)
    page.wait_for_timeout(800)
    for attempt in range(8):
        log(f"로그인 시도 {attempt + 1}")
        if page.locator("#id").count() == 0:
            page.goto("https://nid.naver.com/nidlogin.login", wait_until="load", timeout=30000)
            page.wait_for_timeout(800)
        fill_login(page, user_id, password)
        if not solve_captcha(page):
            return False
        if "deviceConfirm" in page.url:
            try:
                page.get_by_text("등록", exact=True).click(timeout=5000)
                page.wait_for_timeout(2000)
            except Exception as exc:  # noqa: BLE001
                log(f"기기 등록 클릭 실패: {exc}")
        if "nidlogin" not in page.url:
            log("로그인되었습니다.")
            break
        shot(page, f"login_retry_{attempt + 1}")
        log("비밀번호가 비워져 같은 화면에서 다시 입력합니다.")
    if "nidlogin" in page.url:
        shot(page, "login_failed")
        log("로그인에 머물렀습니다.")
        return False
    page.goto("https://blog.naver.com/GoBlogWrite.naver", wait_until="load", timeout=30000)
    page.wait_for_timeout(1500)
    return "nidlogin" not in page.url


def dismiss_popup(page) -> None:
    frame = page.frame_locator("iframe#mainFrame")
    for _ in range(6):
        clicked = False
        for scope in (frame, page):
            try:
                button = scope.get_by_role("button", name=re.compile("^취소$"))
                if button.count() > 0 and button.first.is_visible():
                    button.first.click(timeout=2000)
                    page.wait_for_timeout(600)
                    log("작성 중 글은 새로 작성합니다.")
                    clicked = True
                    break
            except Exception:
                continue
        if clicked:
            return
        page.wait_for_timeout(500)


def main_frame(page):
    return next((item for item in page.frames if item.name == "mainFrame"), None)


def publish_buttons(raw) -> list[dict]:
    return raw.evaluate(
        """() => [...document.querySelectorAll('button, a')]
          .map((node) => {
            const box = node.getBoundingClientRect();
            return {
              text: (node.innerText || '').replace(/\\s+/g, ' ').trim(),
              top: Math.round(box.top),
              left: Math.round(box.left),
              width: Math.round(box.width),
              height: Math.round(box.height),
            };
          })
          .filter((item) => item.text === '발행' && item.width > 0 && item.height > 0)"""
    )


def click_publish(raw, which: str) -> bool:
    return bool(
        raw.evaluate(
            """(which) => {
              const buttons = [...document.querySelectorAll('button, a')]
                .filter((node) => (node.innerText || '').replace(/\\s+/g, ' ').trim() === '발행')
                .filter((node) => {
                  const box = node.getBoundingClientRect();
                  return box.width > 0 && box.height > 0;
                });
              buttons.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
              const target = which === 'confirm' ? buttons[buttons.length - 1] : buttons[0];
              if (!target) return false;
              target.click();
              return true;
            }""",
            which,
        )
    )


def open_publish_panel(page, frame) -> None:
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    raw = main_frame(page)
    if raw is None:
        raise RuntimeError("글쓰기 프레임이 없습니다.")
    buttons = publish_buttons(raw)
    log(f"발행 버튼 {buttons}")
    if not click_publish(raw, "open"):
        raise RuntimeError("발행 버튼을 찾지 못했습니다.")
    frame.get_by_placeholder(re.compile("태그")).first.wait_for(timeout=8000)
    page.wait_for_timeout(400)


def category_button_label(raw) -> str:
    return raw.evaluate(
        """() => {
          const clean = (text) => (text || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
          const btn = document.querySelector('button.selectbox_button__IxraO, button[aria-label="카테고리 목록 버튼"]');
          if (!btn) {
            const names = ['메뉴 추천', '따뜻한 레시피', '요리팁', '식재료 보관법', '유용한 음식정보', '푸드 리뷰'];
            const labeled = [...document.querySelectorAll('button')].find((node) => names.includes(clean(node.innerText)));
            return labeled ? clean(labeled.innerText) : '';
          }
          return clean(btn.innerText);
        }"""
    )


def choose_category(page, frame, name: str) -> None:
    """발행 패널의 카테고리 셀렉트에서 라디오 label을 눌러 고른다."""
    raw = main_frame(page)
    if raw is None:
        raise RuntimeError("글쓰기 프레임이 없습니다.")
    opened = category_button_label(raw)
    log(f"카테고리 목록을 엽니다. 현재={opened}")
    if opened == name:
        log(f"카테고리 이미 {name}")
        return

    opened_ok = bool(
        raw.evaluate(
            """() => {
              const btn = document.querySelector('button.selectbox_button__IxraO, button[aria-label="카테고리 목록 버튼"]');
              if (!btn) return false;
              btn.click();
              return true;
            }"""
        )
    )
    if not opened_ok:
        raise RuntimeError("카테고리 목록 버튼을 찾지 못했습니다.")
    page.wait_for_timeout(500)

    clicked = bool(
        raw.evaluate(
            """(name) => {
              const clean = (text) => (text || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
              const menu = document.querySelector('.option_list_layer__o54Wx, [role="menu"]');
              const root = menu || document;
              const labels = [...root.querySelectorAll('label.radio_label__zTXH0, label[role="button"]')];
              const match = labels.find((label) => {
                const full = clean(label.innerText);
                const own = [...label.querySelectorAll('span.text__xq3ge')]
                  .map((span) => clean(span.childNodes.length ? [...span.childNodes].filter((c) => c.nodeType === 3).map((c) => c.textContent).join('') : span.textContent))
                  .map(clean)
                  .filter(Boolean);
                if (full === name) return true;
                if (own.includes(name)) return true;
                // 하위 카테고리: '하위 카테고리 요리팁' 형태
                if (full.endsWith(name) && full.replace(name, '').includes('하위')) return true;
                return false;
              });
              if (!match) return false;
              match.click();
              return true;
            }""",
            name,
        )
    )
    if not clicked:
        # Playwright fallback: visible radio label
        labels = frame.locator("label.radio_label__zTXH0")
        count = labels.count()
        for i in range(count):
            label = labels.nth(i)
            try:
                text = (label.inner_text(timeout=1000) or "").replace(" ", " ").strip()
            except Exception:
                continue
            if text == name or text.endswith(name):
                label.click(timeout=3000)
                clicked = True
                break
    page.wait_for_timeout(500)
    if not clicked:
        raise RuntimeError(f"카테고리 {name} 을 선택하지 못했습니다.")
    verified = category_button_label(raw)
    log(f"카테고리 선택 후 표시={verified}")
    if verified != name:
        raise RuntimeError(f"카테고리가 반영되지 않음: 기대={name}, 실제={verified}")
    log(f"카테고리 {name} 선택")


def fill_tags(page, frame, tags: list[str]) -> None:
    box = frame.get_by_placeholder(re.compile("태그"))
    if box.count() == 0:
        box = page.get_by_placeholder(re.compile("태그"))
    if box.count() == 0:
        raise RuntimeError("태그 입력칸을 찾지 못했습니다.")
    box.first.click(timeout=3000)
    for tag in tags:
        set_text_clipboard(tag)
        page.keyboard.press("Control+v")
        page.keyboard.press("Enter")
        page.wait_for_timeout(100)
    log(f"태그 {len(tags)}개 입력")


def bold_off(page) -> None:
    raw = next((item for item in page.frames if item.name == "mainFrame"), None)
    if raw is None:
        return
    try:
        raw.evaluate(
            """() => {
              const button = [...document.querySelectorAll('button')].find((node) => {
                const label = (node.getAttribute('aria-label') || node.title || '').trim();
                return /bold/i.test(String(node.className)) || label === '굵게';
              });
              if (!button) return;
              const on = /active|selected|pressed/i.test(String(button.className)) || button.getAttribute('aria-pressed') === 'true';
              if (on) button.click();
            }"""
        )
    except Exception:
        pass


def write_post(page, post: dict) -> str:
    publisher = NaverPublisher()
    frame = page.frame_locator("iframe#mainFrame")
    publisher._close_help_panel(frame)
    publisher._fill_title(page, frame, post["title"])
    page.wait_for_timeout(300)
    blocks = json.loads((ROOT / "queue" / post["slug"] / "blocks.json").read_text(encoding="utf-8"))
    first = True
    publisher._focus_body(page, frame)
    for block in blocks:
        publisher._focus_body(page, frame)
        if block["type"] == "image":
            paste_image_into(page, block["path"])
            page.wait_for_timeout(2000)
            page.keyboard.press("End")
            page.keyboard.press("Enter")
            continue
        bold_off(page)
        paste_html_into(page, block["html"], re.sub(r"<[^>]+>", " ", block["html"]), replace=first)
        first = False
        page.keyboard.press("End")
        page.keyboard.press("Enter")
        page.wait_for_timeout(200)
    if frame.get_by_text("푸드인덱서", exact=False).count() == 0:
        shot(page, "body_missing")
        raise RuntimeError("본문이 편집기에 보이지 않습니다.")
    open_publish_panel(page, frame)
    choose_category(page, frame, post["category"])
    fill_tags(page, frame, post["tags"])
    shot(page, "before_publish")
    raw = main_frame(page)
    buttons = publish_buttons(raw) if raw is not None else []
    log(f"확인 전 발행 버튼 {buttons}")
    if raw is None or not click_publish(raw, "confirm"):
        raise RuntimeError("발행 확인 버튼을 찾지 못했습니다.")
    page.wait_for_timeout(2500)
    confirm = frame.get_by_role("button", name=re.compile("^확인$"))
    try:
        if confirm.count() > 0 and confirm.first.is_visible():
            confirm.first.click(timeout=3000)
            page.wait_for_timeout(1500)
    except Exception:
        pass
    try:
        page.wait_for_url(re.compile(r"blog\.naver\.com/.+\d+"), timeout=20000)
    except Exception:
        pass
    shot(page, "after_publish")
    return page.url


def rebase(state: dict, published_slug: str, published_at: datetime) -> None:
    hours = int(state.get("interval_hours") or 6)
    later = [post for post in state["posts"] if post.get("status") == "queued"]
    later.sort(key=lambda item: item["scheduled_at"])
    for index, post in enumerate(later, start=1):
        post["scheduled_at"] = (published_at + timedelta(hours=hours * index)).isoformat()
    log(f"{published_slug} 이후 {len(later)}편 간격을 {hours}시간으로 다시 맞췄습니다.")


def acquire_lock() -> bool:
    if LOCK.exists():
        age = datetime.now().timestamp() - LOCK.stat().st_mtime
        if age < 20 * 60:
            log("다른 발행이 진행 중이라 이번 실행은 건너뜁니다.")
            return False
    LOCK.write_text(datetime.now(KST).isoformat(), encoding="utf-8")
    return True


def main() -> int:
    load_env()
    if not acquire_lock():
        return 0
    try:
        state = load_state()
        post = due_post(state)
        if post is None:
            log("아직 발행 시각이 된 글이 없습니다.")
            return 0
        if not images_ready(post):
            log(f"{post['slug']} 이미지가 5장 미만이라 발행하지 않습니다.")
            return 0
        log(f"발행 시작 {post['slug']} {post['title']}")
        with sync_playwright() as playwright:
            PROFILE.mkdir(parents=True, exist_ok=True)
            args = ["--disable-blink-features=AutomationControlled"]
            if os.environ.get("OFFSCREEN", "").strip().lower() in {"1", "true", "yes", "on"}:
                args.append("--window-position=-32000,-32000")
            context = playwright.chromium.launch_persistent_context(
                str(PROFILE),
                headless=False,
                viewport={"width": 1440, "height": 1000},
                locale="ko-KR",
                args=args,
            )
            page = context.pages[0] if context.pages else context.new_page()
            try:
                if not login_if_needed(page):
                    post["last_error"] = "login"
                    save_state(state)
                    return 1
                dismiss_popup(page)
                url = write_post(page, post)
                matched = re.search(r"(?:logNo=|food_index/)(\d{6,})", url)
                if not matched:
                    post["status"] = "needs_review"
                    post["url"] = url
                    post["last_error"] = "url"
                    save_state(state)
                    log(f"발행 주소를 확인하지 못했습니다. {url}")
                    return 1
                post["status"] = "published"
                post["url"] = url
                post["published_at"] = datetime.now(KST).isoformat()
                post.pop("last_error", None)
                rebase(state, post["slug"], datetime.now(KST))
                save_state(state)
                log(f"발행 완료 {url}")
                return 0
            finally:
                context.close()
    except Exception as exc:  # noqa: BLE001
        log(f"발행 실패: {exc}")
        log(traceback.format_exc())
        return 1
    finally:
        if LOCK.exists():
            LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
