
from __future__ import annotations

import os
import time
from typing import Sequence

# pywinauto is Windows-only. We import lazily to avoid errors on other OS.
from pywinauto import Desktop, Application


def _compose_multi(paths: Sequence[str]) -> str:
    # Windows file dialog accepts quoted multi-paths separated by space.
    quoted = [f'"{os.path.abspath(p)}"' for p in paths]
    return " ".join(quoted)


def _find_open_dlg(timeout: float = 10.0):
    # Try common patterns for Korean/English Windows
    deadlines = time.time() + timeout
    while time.time() < deadlines:
        for title in ["열기", "파일/폴더 선택창", "파일/폴더 선택", "이미지 업로드", "Open", "File Upload", "Choose File"]:
            try:
                win = Desktop(backend="uia").window(title_re=f".*{title}.*", control_type="Window")
                if win.exists(timeout=0.1):
                    return win
            except Exception:
                pass
        time.sleep(0.2)
    return None


def pick_files_in_dialog(paths: Sequence[str], timeout: float = 10.0) -> bool:
    """Type paths into native 'Open' dialog and press Open/Select/OK."""
    win = _find_open_dlg(timeout=timeout)
    if not win:
        return False

    try:
        # edit box
        edit = None
        for cid in ["1148", "File name:", "파일 이름:", "파일 이름(&N):"]:
            try:
                edit = win.child_window(auto_id=cid, control_type="Edit")
                if edit.exists():
                    break
            except Exception:
                continue
        if not edit:
            # fallback: first Edit
            edit = win.child_window(control_type="Edit")
        edit.set_edit_text(_compose_multi(paths))

        # find an affirmative button
        btn = None
        for name in ["열기", "Open", "확인", "선택", "열기(O)"]:
            try:
                btn = win.child_window(title_re=f".*{name}.*", control_type="Button")
                if btn.exists():
                    break
            except Exception:
                continue
        if not btn:
            return False
        btn.click_input()
        return True
    except Exception:
        return False
