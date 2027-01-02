"""
Screw 3D Puzzle Auto Solver - GUI Application
Modern PyQt5 Interface for real-time monitoring, manual testing,
and fully autonomous gameplay.
"""

import sys
import os
import time
import cv2
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QComboBox,
    QSlider, QCheckBox, QTextEdit, QRadioButton, QButtonGroup,
    QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QImage, QPixmap, QFont, QColor

from adb_controller import ADBController, MockADBController
from vision_detector import VisionDetector
from solver_strategy import SolverStrategy


class Communicate(QObject):
    log_signal = pyqtSignal(str)
    step_signal = pyqtSignal(dict)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3D 나사 퍼즐 자동 해결기 (Screw 3D Auto Solver)")
        self.resize(1100, 850)

        # Communications
        self.comm = Communicate()
        self.comm.log_signal.connect(self.append_log)
        self.comm.step_signal.connect(self.on_solver_step)

        # Core Components
        self.detector = VisionDetector()
        self.adb_ctrl = ADBController()
        self.mock_ctrl = MockADBController("d:/game_macro/sample.png")
        self.active_ctrl = self.adb_ctrl if self.adb_ctrl.is_connected else self.mock_ctrl

        self.solver = SolverStrategy(self.active_ctrl, self.detector)
        self.solver.on_log_callback = lambda msg: self.comm.log_signal.emit(msg)
        self.solver.on_step_callback = lambda res: self.comm.step_signal.emit(res)

        # UI Setup
        self._init_ui()
        self._refresh_devices()

        # Update initial frame
        QTimer.singleShot(500, self.action_capture_only)

    def _init_ui(self):
        # Dark Theme Styling
        self.setStyleSheet("""
            QMainWindow { background-color: #1e1e24; color: #ffffff; }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #3a3a48;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 12px;
                color: #e0e0e0;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
            QPushButton {
                background-color: #2e303d;
                border: 1px solid #4a4d61;
                border-radius: 6px;
                padding: 8px;
                font-size: 13px;
                color: #ffffff;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #3f4254; }
            QPushButton:pressed { background-color: #1e2029; }
            QLabel { color: #dcdcdc; font-size: 12px; }
            QTextEdit {
                background-color: #141418;
                border: 1px solid #2e303d;
                border-radius: 6px;
                color: #a0f0a0;
                font-family: Consolas, monospace;
                font-size: 11px;
            }
            QComboBox {
                background-color: #2e303d;
                border: 1px solid #4a4d61;
                border-radius: 4px;
                padding: 4px;
                color: #ffffff;
            }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)

        # ==========================================
        # LEFT PANEL: Live Preview & Inspection
        # ==========================================
        left_box = QGroupBox("실시간 화면 모니터링 (Detection Overlay)")
        left_layout = QVBoxLayout(left_box)

        self.preview_label = QLabel("화면을 불러오는 중...")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMinimumSize(400, 700)
        self.preview_label.setStyleSheet("background-color: #101014; border-radius: 8px;")
        self.preview_label.mousePressEvent = self._on_preview_click
        left_layout.addWidget(self.preview_label)

        self.preview_info = QLabel("💡 팁: 화면을 클릭하면 해당 위치로 터치 명령이 전송됩니다.")
        self.preview_info.setAlignment(Qt.AlignCenter)
        self.preview_info.setStyleSheet("color: #8888aa; font-size: 11px;")
        left_layout.addWidget(self.preview_info)

        main_layout.addWidget(left_box, stretch=5)

        # ==========================================
        # RIGHT PANEL: Controls, Status, and Logs
        # ==========================================
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)

        # 1. Device Connection Group
        dev_group = QGroupBox("1. 기기 연결 상태")
        dev_layout = QVBoxLayout(dev_group)

        mode_row = QHBoxLayout()
        self.rb_adb = QRadioButton("실제 안드로이드 스마트폰 (ADB)")
        self.rb_mock = QRadioButton("시뮬레이터 모드 (샘플 이미지)")
        self.btn_group_mode = QButtonGroup()
        self.btn_group_mode.addButton(self.rb_adb)
        self.btn_group_mode.addButton(self.rb_mock)

        if self.adb_ctrl.is_connected:
            self.rb_adb.setChecked(True)
        else:
            self.rb_mock.setChecked(True)

        self.rb_adb.toggled.connect(self._on_mode_changed)
        mode_row.addWidget(self.rb_adb)
        mode_row.addWidget(self.rb_mock)
        dev_layout.addLayout(mode_row)

        dev_ctrl_row = QHBoxLayout()
        self.combo_devices = QComboBox()
        self.btn_refresh = QPushButton("🔄 기기 새로고침")
        self.btn_refresh.clicked.connect(self._refresh_devices)
        dev_ctrl_row.addWidget(self.combo_devices, stretch=3)
        dev_ctrl_row.addWidget(self.btn_refresh, stretch=1)
        dev_layout.addLayout(dev_ctrl_row)

        self.lbl_dev_status = QLabel("상태: 확인 중...")
        dev_layout.addWidget(self.lbl_dev_status)
        right_layout.addWidget(dev_group)

        # 2. Main Action Controls Group
        action_group = QGroupBox("2. 매크로 동작 제어")
        action_layout = QVBoxLayout(action_group)

        btn_row_primary = QHBoxLayout()
        self.btn_start = QPushButton("▶ 자동 시작 (Auto Run)")
        self.btn_start.setStyleSheet("background-color: #238636; font-size: 14px; height: 38px;")
        self.btn_start.clicked.connect(self.action_start)

        self.btn_stop = QPushButton("⏸ 일시 정지 (Pause)")
        self.btn_stop.setStyleSheet("background-color: #da3633; font-size: 14px; height: 38px;")
        self.btn_stop.clicked.connect(self.action_stop)
        self.btn_stop.setEnabled(False)

        btn_row_primary.addWidget(self.btn_start)
        btn_row_primary.addWidget(self.btn_stop)
        action_layout.addLayout(btn_row_primary)

        btn_row_secondary = QHBoxLayout()
        self.btn_step = QPushButton("⏭ 1단계씩 실행 (Step)")
        self.btn_step.setStyleSheet("background-color: #1f6feb; height: 32px;")
        self.btn_step.clicked.connect(self.action_step)

        self.btn_capture = QPushButton("📷 현재 화면 분석")
        self.btn_capture.clicked.connect(self.action_capture_only)

        btn_row_secondary.addWidget(self.btn_step)
        btn_row_secondary.addWidget(self.btn_capture)
        action_layout.addLayout(btn_row_secondary)

        # Manual 3D Rotate Buttons
        rotate_row = QHBoxLayout()
        self.btn_rot_left = QPushButton("↺ 좌로 3D 회전")
        self.btn_rot_left.clicked.connect(lambda: self.action_manual_rotate("left"))
        self.btn_rot_right = QPushButton("↻ 우로 3D 회전")
        self.btn_rot_right.clicked.connect(lambda: self.action_manual_rotate("right"))
        rotate_row.addWidget(self.btn_rot_left)
        rotate_row.addWidget(self.btn_rot_right)
        action_layout.addLayout(rotate_row)

        right_layout.addWidget(action_group)

        # 3. Real-time Status Card
        status_group = QGroupBox("3. 현재 게임 상태 판별")
        status_layout = QGridLayout(status_group)

        status_layout.addWidget(QLabel("🎯 타겟 상자 색상:"), 0, 0)
        self.lbl_target_boxes = QLabel("대기 중")
        self.lbl_target_boxes.setStyleSheet("font-weight: bold; font-size: 13px; color: #ffbf00;")
        status_layout.addWidget(self.lbl_target_boxes, 0, 1)

        status_layout.addWidget(QLabel("📦 임시 보관함:"), 1, 0)
        self.lbl_buffer_info = QLabel("5칸 중 5칸 여유")
        status_layout.addWidget(self.lbl_buffer_info, 1, 1)

        status_layout.addWidget(QLabel("🔩 현재 화면 나사:"), 2, 0)
        self.lbl_screw_counts = QLabel("분석 대기")
        status_layout.addWidget(self.lbl_screw_counts, 2, 1)

        status_layout.addWidget(QLabel("📊 총 실행 통계:"), 3, 0)
        self.lbl_stats = QLabel("탭: 0회 | 회전: 0회")
        status_layout.addWidget(self.lbl_stats, 3, 1)

        right_layout.addWidget(status_group)

        # 4. Settings Card
        setting_group = QGroupBox("4. 옵션 설정")
        setting_layout = QGridLayout(setting_group)

        setting_layout.addWidget(QLabel("회전 스와이프 거리:"), 0, 0)
        self.slider_swipe = QSlider(Qt.Horizontal)
        self.slider_swipe.setRange(20, 60)
        self.slider_swipe.setValue(35)
        self.slider_swipe.valueChanged.connect(self._on_settings_changed)
        setting_layout.addWidget(self.slider_swipe, 0, 1)

        setting_layout.addWidget(QLabel("탭 후 대기 시간(ms):"), 1, 0)
        self.slider_delay = QSlider(Qt.Horizontal)
        self.slider_delay.setRange(200, 1000)
        self.slider_delay.setValue(450)
        self.slider_delay.valueChanged.connect(self._on_settings_changed)
        setting_layout.addWidget(self.slider_delay, 1, 1)

        self.chk_buffer = QCheckBox("막혔을 때 임시 보관함 적극 활용")
        self.chk_buffer.setChecked(True)
        self.chk_buffer.stateChanged.connect(self._on_settings_changed)
        setting_layout.addWidget(self.chk_buffer, 2, 0, 1, 2)

        right_layout.addWidget(setting_group)

        # 5. Activity Log Console
        log_group = QGroupBox("5. 실행 로그 (Activity Log)")
        log_layout = QVBoxLayout(log_group)
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        log_layout.addWidget(self.txt_log)
        right_layout.addWidget(log_group, stretch=1)

        main_layout.addWidget(right_panel, stretch=6)

    # ==========================================
    # Logic & Slots
    # ==========================================
    def append_log(self, text):
        timestamp = time.strftime("%H:%M:%S")
        self.txt_log.append(f"[{timestamp}] {text}")
        self.txt_log.moveCursor(self.txt_log.textCursor().End)

    def _refresh_devices(self):
        self.combo_devices.clear()
        if self.rb_adb.isChecked():
            self.adb_ctrl.check_connection()
            devices = self.adb_ctrl.get_devices()
            if devices:
                self.combo_devices.addItems(devices)
                self.lbl_dev_status.setText(f"상태: ✅ 연결됨 ({len(devices)}개 감지)")
                self.lbl_dev_status.setStyleSheet("color: #4ade80;")
                self.active_ctrl = self.adb_ctrl
            else:
                self.combo_devices.addItem("감지된 기기 없음 (USB 디버깅 확인)")
                self.lbl_dev_status.setText("상태: ⚠️ USB 연결 및 디버깅 확인 필요")
                self.lbl_dev_status.setStyleSheet("color: #f87171;")
        else:
            self.combo_devices.addItem("MOCK_SIMULATOR (sample.png)")
            self.lbl_dev_status.setText("상태: 🧪 시뮬레이터 모드 활성화됨")
            self.lbl_dev_status.setStyleSheet("color: #38bdf8;")
            self.active_ctrl = self.mock_ctrl

        self.solver.controller = self.active_ctrl

    def _on_mode_changed(self):
        self._refresh_devices()
        self.action_capture_only()

    def _on_settings_changed(self):
        self.solver.swipe_distance = self.slider_swipe.value() / 100.0
        self.solver.tap_delay = self.slider_delay.value() / 1000.0
        self.solver.allow_buffer_usage = self.chk_buffer.isChecked()

    def update_preview_image(self, bgr_img):
        if bgr_img is None:
            return
        rgb_img = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_img.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb_img.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg)

        # Scale pixmap smoothly to fit container
        scaled_pix = pix.scaled(
            self.preview_label.width() - 10,
            self.preview_label.height() - 10,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.preview_label.setPixmap(scaled_pix)

    def _on_preview_click(self, event):
        # Allow user to tap anywhere on the phone by clicking on the preview
        if not self.preview_label.pixmap():
            return
        pm = self.preview_label.pixmap()
        lbl_w = self.preview_label.width()
        lbl_h = self.preview_label.height()
        pm_w = pm.width()
        pm_h = pm.height()

        offset_x = (lbl_w - pm_w) / 2
        offset_y = (lbl_h - pm_h) / 2

        click_x = event.pos().x() - offset_x
        click_y = event.pos().y() - offset_y

        if 0 <= click_x <= pm_w and 0 <= click_y <= pm_h:
            real_w = self.active_ctrl.screen_width or 459
            real_h = self.active_ctrl.screen_height or 984
            target_x = int(click_x / pm_w * real_w)
            target_y = int(click_y / pm_h * real_h)
            self.append_log(f"수동 탭 클릭: ({target_x}, {target_y})")
            self.active_ctrl.tap(target_x, target_y)
            QTimer.singleShot(400, self.action_capture_only)

    def action_capture_only(self):
        img = self.active_ctrl.capture_screen()
        if img is None:
            self.append_log("화면 캡처 실패.")
            return

        boxes = self.detector.detect_target_boxes(img)
        buffer_info = self.detector.detect_buffer_slots(img)
        screws = self.detector.detect_screws(img)

        target_colors = [b['color'] for b in boxes]
        best_screw = self.detector.find_best_screw(img, target_colors)

        # Update UI labels
        if boxes:
            box_str = " | ".join([f"[{b['color'].upper()}]" for b in boxes])
            self.lbl_target_boxes.setText(box_str)
        else:
            self.lbl_target_boxes.setText("감지 안 됨 (메뉴/클리어)")

        self.lbl_buffer_info.setText(f"여유: {buffer_info['free']}칸 (총 {buffer_info['total']}칸)")
        self.lbl_screw_counts.setText(f"총 {len(screws)}개 감지")

        overlay = self.detector.render_overlay(img, boxes, screws, best_screw)
        self.update_preview_image(overlay)

    def action_step(self):
        self.btn_step.setEnabled(False)
        res = self.solver.step()
        self.on_solver_step(res)
        self.btn_step.setEnabled(True)

    def action_start(self):
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_step.setEnabled(False)
        self.solver.start_loop()

    def action_stop(self):
        self.solver.stop_loop()
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.btn_step.setEnabled(True)

    def action_manual_rotate(self, direction):
        self.append_log(f"수동 3D 회전 실행 ({direction})")
        self.active_ctrl.rotate_3d_object(direction=direction, distance_ratio=self.solver.swipe_distance)
        QTimer.singleShot(400, self.action_capture_only)

    def on_solver_step(self, res):
        if not res:
            return
        if res.get("overlay") is not None:
            self.update_preview_image(res["overlay"])

        self.lbl_stats.setText(f"탭: {self.solver.total_taps}회 | 회전: {self.solver.total_rotations}회")

        if not self.solver.is_running:
            self.btn_start.setEnabled(True)
            self.btn_stop.setEnabled(False)
            self.btn_step.setEnabled(True)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
