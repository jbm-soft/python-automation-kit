from PySide6.QtWidgets import QWidget, QFrame, QGraphicsDropShadowEffect, QLabel
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QTimer

def apply_drop_shadow(widget, blur=40, dx=0, dy=18, alpha=110):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur); eff.setXOffset(dx); eff.setYOffset(dy)
    eff.setColor(QColor(0,0,0,alpha))
    widget.setGraphicsEffect(eff)

class GlassCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("GlassCard")
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(1,1,-1,-1)
        p.setPen(QPen(QColor(255,255,255,36)))
        p.setBrush(QColor(255,255,255,22))
        p.drawRoundedRect(r, 16, 16)

class Toast(QLabel):
    def __init__(self, text, parent=None, ms=1600):
        super().__init__(text, parent)
        self.setStyleSheet("background: rgba(0,0,0,0.72); color:white; padding:8px 12px; border-radius:10px;")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.ToolTip)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.anim = QPropertyAnimation(self, b"windowOpacity", self)
        self.anim.setDuration(240); self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.hide()
        QTimer.singleShot(ms, self.fade_out)
    def show_at(self, parent):
        self.adjustSize()
        g = parent.geometry()
        self.move(g.center().x()-self.width()//2, g.bottom()-self.height()-24)
        self.setWindowOpacity(0.0); self.show()
        self.anim.stop(); self.anim.setStartValue(0.0); self.anim.setEndValue(1.0); self.anim.start()
    def fade_out(self):
        self.anim.stop(); self.anim.setStartValue(1.0); self.anim.setEndValue(0.0); self.anim.start()
        self.anim.finished.connect(self.close)
