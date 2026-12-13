# -*- coding: utf-8 -*-
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import _hidden

_hidden.relaunch_if_console()

target = datetime.fromisoformat(sys.argv[1])
folder = sys.argv[2]
seconds = max(0, (target - datetime.now()).total_seconds())
print(f"SLEEP {int(seconds)}s UNTIL {target:%Y-%m-%d %H:%M:%S} FOLDER {folder}", flush=True)
time.sleep(seconds)
print(f"POSTING {datetime.now():%Y-%m-%d %H:%M:%S}", flush=True)
root = Path(r"D:\Projects\onul-sejul")
raise SystemExit(
    _hidden.call_logged(
        [_hidden.python_exe(), str(root / "post_to_instagram.py"), folder],
        root,
        root / "_sched_post.log",
    )
)
