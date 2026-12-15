"""
ADB Controller Module for 3D Screw Puzzle Solver
Handles Android device connection, high-speed screenshot capture,
and touch/swipe input injection.
"""

import subprocess
import time
import os
import cv2
import numpy as np


class ADBController:
    def __init__(self, device_id=None, adb_path="adb"):
        self.device_id = device_id
        self.adb_path = adb_path
        self.is_connected = False
        self.screen_width = 0
        self.screen_height = 0
        self.check_connection()

    def _build_cmd(self, cmd_args):
        base = [self.adb_path]
        if self.device_id:
            base.extend(["-s", self.device_id])
        base.extend(cmd_args)
        return base

    def get_devices(self):
        """List all connected ADB devices."""
        try:
            res = subprocess.run(
                [self.adb_path, "devices"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            lines = res.stdout.strip().splitlines()
            devices = []
            for line in lines[1:]:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[1] == "device":
                    devices.append(parts[0])
            return devices
        except Exception as e:
            print(f"[ADB] Failed to list devices: {e}")
            return []

    def check_connection(self):
        """Check if target device or any device is connected."""
        devices = self.get_devices()
        if not devices:
            self.is_connected = False
            return False
        if not self.device_id or self.device_id not in devices:
            self.device_id = devices[0]
        self.is_connected = True
        self._update_screen_size()
        return True

    def _update_screen_size(self):
        """Query device physical screen resolution."""
        try:
            cmd = self._build_cmd(["shell", "wm", "size"])
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            for line in res.stdout.splitlines():
                if "Physical size:" in line or "size:" in line:
                    size_str = line.split(":")[-1].strip()
                    w, h = map(int, size_str.split("x"))
                    self.screen_width = w
                    self.screen_height = h
                    return
        except Exception as e:
            print(f"[ADB] Failed to get screen size: {e}")

    def capture_screen(self):
        """Capture screen as OpenCV BGR numpy array using fast adb exec-out pipeline."""
        if not self.is_connected:
            return None
        try:
            cmd = self._build_cmd(["exec-out", "screencap", "-p"])
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            raw_bytes = res.stdout
            if not raw_bytes:
                return None
            # Fix CRLF issue on Windows if any
            if os.name == "nt":
                raw_bytes = raw_bytes.replace(b"\r\n", b"\n")
            img_arr = np.frombuffer(raw_bytes, dtype=np.uint8)
            img = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)
            if img is not None:
                self.screen_height, self.screen_width = img.shape[:2]
            return img
        except Exception as e:
            print(f"[ADB] Screencap error: {e}")
            return None

    def tap(self, x, y):
        """Send tap input at (x, y)."""
        if not self.is_connected:
            print(f"[ADB Mock] Tap at ({x}, {y})")
            return True
        try:
            cmd = self._build_cmd(["shell", "input", "tap", str(int(x)), str(int(y))])
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            return True
        except Exception as e:
            print(f"[ADB] Tap error: {e}")
            return False

    def swipe(self, x1, y1, x2, y2, duration_ms=250):
        """Send swipe / drag input from (x1, y1) to (x2, y2). Used for 3D model rotation."""
        if not self.is_connected:
            print(f"[ADB Mock] Swipe ({x1}, {y1}) -> ({x2}, {y2}) duration={duration_ms}ms")
            return True
        try:
            cmd = self._build_cmd([
                "shell", "input", "swipe",
                str(int(x1)), str(int(y1)),
                str(int(x2)), str(int(y2)),
                str(int(duration_ms))
            ])
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            return True
        except Exception as e:
            print(f"[ADB] Swipe error: {e}")
            return False

    def rotate_3d_object(self, direction="right", distance_ratio=0.35, duration_ms=300):
        """
        Rotate the 3D model horizontally by swiping across the central object area.
        direction: 'left' or 'right'
        """
        w = self.screen_width or 459
        h = self.screen_height or 984

        center_y = int(h * 0.55)  # middle of 3D grape
        center_x = int(w * 0.50)
        dist = int(w * distance_ratio)

        if direction == "right":  # Swipe right-to-left to rotate model right
            x1 = center_x + dist // 2
            x2 = center_x - dist // 2
        else:  # Swipe left-to-right to rotate model left
            x1 = center_x - dist // 2
            x2 = center_x + dist // 2

        return self.swipe(x1, center_y, x2, center_y, duration_ms)


class MockADBController(ADBController):
    """
    Mock Controller for offline testing with static or simulated image.
    Allows testing full solver logic without a physical device connected.
    """
    def __init__(self, sample_image_path="d:/game_macro/sample.png"):
        self.device_id = "MOCK_DEVICE"
        self.adb_path = "adb"
        self.sample_image_path = sample_image_path
        self.is_connected = True
        self.current_angle = 0
        if os.path.exists(sample_image_path):
            img = cv2.imread(sample_image_path)
            if img is not None:
                self.screen_height, self.screen_width = img.shape[:2]
                self._base_img = img.copy()
            else:
                self.screen_height, self.screen_width = 984, 459
                self._base_img = np.zeros((984, 459, 3), dtype=np.uint8)
        else:
            self.screen_height, self.screen_width = 984, 459
            self._base_img = np.zeros((984, 459, 3), dtype=np.uint8)
        self.screen_img = self._base_img.copy()

    def check_connection(self):
        self.is_connected = True
        return True

    def get_devices(self):
        return ["MOCK_DEVICE (Sample Image)"]

    def capture_screen(self):
        return self.screen_img.copy()

    def tap(self, x, y):
        print(f"[Mock Device] Tap simulated at ({x}, {y})")
        # In mock simulation, draw a small circle where tapped
        cv2.circle(self.screen_img, (int(x), int(y)), 12, (0, 0, 0), -1)
        return True

    def swipe(self, x1, y1, x2, y2, duration_ms=250):
        print(f"[Mock Device] Swipe simulated: ({x1},{y1}) -> ({x2},{y2})")
        # Simulating rotation by wrapping / shifting the 3D grape section horizontally
        h, w = self.screen_img.shape[:2]
        gy1, gy2 = int(0.24 * h), int(0.85 * h)
        shift = int((x2 - x1) * 0.5)
        grape_part = self.screen_img[gy1:gy2, :].copy()
        self.screen_img[gy1:gy2, :] = np.roll(grape_part, shift, axis=1)
        return True

    def reset_screen(self):
        self.screen_img = self._base_img.copy()
