# yesfile_window_probe.py

# Windows only

# pip install pywinauto pillow pyautogui

import os

import re

import json

import time

import ctypes

from datetime import datetime

from pathlib import Path

import pyautogui

from pywinauto import Desktop, Application

from pywinauto.findwindows import ElementNotFoundError

try:

    import win32gui

    import win32process

except Exception:

    win32gui = None

    win32process = None

def ts():

    return datetime.now().strftime("%Y%m%d_%H%M%S")

def set_dpi_aware():

    try:

        ctypes.windll.user32.SetProcessDPIAware()

    except Exception:

        pass

def ensure_dir(p: Path):

    p.mkdir(parents=True, exist_ok=True)

    return p

def get_foreground_window_info():

    info = {"ok": False}

    if win32gui is None:

        return info

    try:

        hwnd = win32gui.GetForegroundWindow()

        title = win32gui.GetWindowText(hwnd)

        cls = win32gui.GetClassName(hwnd)

        rect = win32gui.GetWindowRect(hwnd)

        info.update(

            {

                "ok": True,

                "hwnd": int(hwnd),

                "title": title,

                "class": cls,

                "rect": rect,

            }

        )

        if win32process is not None:

            _, pid = win32process.GetWindowThreadProcessId(hwnd)

            info["pid"] = int(pid)

    except Exception as e:

        info["error"] = str(e)

    return info

def list_top_windows(limit=200):

    results = []

    if win32gui is None:

        return results

    def enum_handler(hwnd, _):

        try:

            if not win32gui.IsWindowVisible(hwnd):

                return

            title = win32gui.GetWindowText(hwnd)

            if not title.strip():

                return

            cls = win32gui.GetClassName(hwnd)

            rect = win32gui.GetWindowRect(hwnd)

            item = {"hwnd": int(hwnd), "title": title, "class": cls, "rect": rect}

            if win32process is not None:

                _, pid = win32process.GetWindowThreadProcessId(hwnd)

                item["pid"] = int(pid)

            results.append(item)

        except Exception:

            pass

    win32gui.EnumWindows(enum_handler, None)

    return results[:limit]

def save_json(path: Path, data):

    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def save_text(path: Path, text: str):

    path.write_text(text, encoding="utf-8")

def screenshot_window_rect(rect, out_path: Path):

    left, top, right, bottom = rect

    w = max(1, right - left)

    h = max(1, bottom - top)

    img = pyautogui.screenshot(region=(left, top, w, h))

    img.save(str(out_path))

def try_connect_and_dump(backend: str, hwnd: int, out_dir: Path):

    """

    backend: 'win32' or 'uia'

    """

    result = {

        "backend": backend,

        "hwnd": int(hwnd),

        "connect_ok": False,

        "wrapper_ok": False,

        "dump_file": None,

        "descendants_file": None,

        "error": None,

        "window_text": None,

    }

    try:

        app = Application(backend=backend).connect(handle=hwnd)

        dlg = app.window(handle=hwnd)

        result["connect_ok"] = True

        # wrapper_object()가 핵심

        w = dlg.wrapper_object()

        result["wrapper_ok"] = True

        result["window_text"] = w.window_text()

        dump_path = out_dir / f"control_identifiers_{backend}.txt"

        with open(dump_path, "w", encoding="utf-8") as f:

            # print_control_identifiers는 stdout으로 찍는 걸 file로 리다이렉트

            # pywinauto는 stream 인자를 직접 받지 않아서, 텍스트를 캡처하기 위해 workaround로

            # descendants를 별도 저장하고 identifiers는 try/except로 호출 결과를 안내만 남김

            pass

        # identifiers는 호출 자체를 시도하고, 실패/성공 여부만 기록

        # (일부 커스텀 UI는 여기서 예외가 날 수 있음)

        try:

            # 콘솔로 출력되는 걸 그대로 두되, 성공 여부 기록

            w.print_control_identifiers()

            save_text(dump_path, "print_control_identifiers() 호출 성공 (출력은 콘솔에 표시됨)\n")

            result["dump_file"] = str(dump_path)

        except Exception as e:

            save_text(dump_path, f"print_control_identifiers() 실패: {type(e).__name__}: {e}\n")

            result["dump_file"] = str(dump_path)

        # descendants를 파일로 저장 (이게 제일 유용함)

        desc_path = out_dir / f"descendants_{backend}.json"

        descendants = []

        try:

            # uia에서는 control_type이 잘 나오고, win32에서는 class_name이 잘 나오는 편

            for el in w.descendants():

                try:

                    item = {

                        "text": (el.window_text() or "").strip(),

                        "class_name": getattr(el, "friendly_class_name", lambda: "")(),

                        "control_type": getattr(getattr(el, "element_info", None), "control_type", None),

                        "rect": str(el.rectangle()),

                        "enabled": bool(el.is_enabled()),

                        "visible": bool(el.is_visible()),

                    }

                    descendants.append(item)

                except Exception:

                    continue

        except Exception as e:

            descendants = [{"error": f"descendants() 실패: {type(e).__name__}: {e}"}]

        save_json(desc_path, descendants)

        result["descendants_file"] = str(desc_path)

        # 창 캡처

        rect = w.rectangle()

        cap_path = out_dir / f"window_capture_{backend}.png"

        try:

            screenshot_window_rect((rect.left, rect.top, rect.right, rect.bottom), cap_path)

            result["capture_file"] = str(cap_path)

        except Exception as e:

            result["capture_file"] = None

            result["capture_error"] = f"{type(e).__name__}: {e}"

    except Exception as e:

        result["error"] = f"{type(e).__name__}: {e}"

    return result

def find_yesfile_windows(top_windows):

    """

    예스파일 관련 창 후보를 고른다.

    """

    patterns = [

        re.compile(r"예스파일", re.I),

        re.compile(r"yesfile", re.I),

        re.compile(r"이미지\s*첨부", re.I),

    ]

    candidates = []

    for w in top_windows:

        title = w.get("title", "")

        if any(p.search(title) for p in patterns):

            candidates.append(w)

    return candidates

def main():

    set_dpi_aware()

    base = ensure_dir(Path("yesfile_probe_logs") / ts())

    ensure_dir(base / "screenshots")

    ensure_dir(base / "dumps")

    summary = {

        "time": datetime.now().isoformat(),

        "foreground": get_foreground_window_info(),

        "top_windows": [],

        "yesfile_candidates": [],

        "targets_analyzed": [],

    }

    top = list_top_windows(limit=300)

    summary["top_windows"] = top

    save_json(base / "top_windows.json", top)

    candidates = find_yesfile_windows(top)

    summary["yesfile_candidates"] = candidates

    save_json(base / "yesfile_candidates.json", candidates)

    # 전체 화면도 한 장 남김

    try:

        pyautogui.screenshot().save(str(base / "screenshots" / "full.png"))

        summary["full_screenshot"] = str(base / "screenshots" / "full.png")

    except Exception as e:

        summary["full_screenshot_error"] = str(e)

    # 후보 창마다 분석

    for c in candidates:

        hwnd = c["hwnd"]

        title = c.get("title", "")

        cls = c.get("class", "")

        rect = c.get("rect", None)

        target_dir = ensure_dir(base / "dumps" / f"hwnd_{hwnd}")

        item = {"hwnd": hwnd, "title": title, "class": cls, "rect": rect}

        # 후보 창 캡처

        if rect:

            try:

                screenshot_window_rect(rect, target_dir / "window_rect.png")

                item["window_rect_capture"] = str(target_dir / "window_rect.png")

            except Exception as e:

                item["window_rect_capture_error"] = str(e)

        # win32/uia 각각 connect 시도

        item["win32"] = try_connect_and_dump("win32", hwnd, target_dir)

        item["uia"] = try_connect_and_dump("uia", hwnd, target_dir)

        summary["targets_analyzed"].append(item)

    save_json(base / "summary.json", summary)

    print("\n완료")

    print(f"로그 폴더: {base}")

    print("확인할 파일:")

    print(" - summary.json")

    print(" - yesfile_candidates.json")

    print(" - dumps/hwnd_*/descendants_win32.json, descendants_uia.json")

    print(" - dumps/hwnd_*/window_capture_*.png, window_rect.png")

if __name__ == "__main__":

    main()

