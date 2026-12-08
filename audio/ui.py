"""아라리 오디오 - 화면"""
import os
import threading

import numpy as np
from PySide6.QtCore import QLineF, QObject, QPointF, QRectF, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
                               QProgressBar, QPushButton, QScrollBar, QSlider, QSpinBox, QSplitter,
                               QToolBar, QVBoxLayout, QWidget)

from . import engine as E
from .player import Player

APP = "아라리 오디오"
UNDO_BYTES = 800 * 1024 * 1024
BASE_BLOCK = 256


# ====================================================================== 백그라운드 작업
class Task(QObject):
    done = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def start(self):
        def run():
            try:
                self.done.emit(self.fn(lambda a, b: self.progress.emit(a, b)))
            except Exception as e:
                self.failed.emit(f"{type(e).__name__}: {e}")
        threading.Thread(target=run, daemon=True).start()


# ====================================================================== 문서 (열린 파일 하나)
class Doc:
    def __init__(self, clip: E.Clip):
        self.clip = clip
        self.undo, self.redo = [], []
        self.sel = None          # (a, b) 샘플
        self.cursor = 0
        self.v0 = 0
        self.spp = None          # 화면 1픽셀당 샘플 수 (None = 전체 맞춤)
        self.dirty = False
        self.peaks = None
        self.build_peaks()

    def build_peaks(self):
        d = self.clip.data
        n = len(d) // BASE_BLOCK
        if n:
            blk = d[:n * BASE_BLOCK].reshape(n, BASE_BLOCK, d.shape[1])
            self.peaks = (blk.min(axis=1), blk.max(axis=1))
        else:
            self.peaks = None

    def push(self, new_data, label, new_sr=None):
        self.undo.append((self.clip.data, self.clip.sr, label, self.sel, self.cursor))
        total = sum(u[0].nbytes for u in self.undo)
        while len(self.undo) > 1 and total > UNDO_BYTES:
            total -= self.undo.pop(0)[0].nbytes
        self.redo.clear()
        self.clip.data = np.ascontiguousarray(new_data, dtype=np.float32)
        if new_sr:
            self.clip.sr = new_sr
        self.dirty = True
        self.build_peaks()
        self.clamp()

    def clamp(self):
        n = self.clip.n
        if self.sel:
            a, b = max(0, min(n, self.sel[0])), max(0, min(n, self.sel[1]))
            self.sel = (a, b) if b - a > 0 else None
        self.cursor = max(0, min(n, self.cursor))

    def range(self):
        return self.sel if self.sel else (0, self.clip.n)


# ====================================================================== 파형
class WaveView(QWidget):
    changed = Signal()          # 선택·커서·보기 범위 바뀜

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.doc: Doc | None = None
        self.playhead = None
        self._anchor = None
        self.setMinimumHeight(220)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.RULER = 22

    # 좌표
    def spp(self):
        d = self.doc
        if d.spp is None:
            return max(d.clip.n / max(1, self.width()), 1e-3)
        return d.spp

    def x_to_s(self, x):
        return int(round(self.doc.v0 + x * self.spp()))

    def s_to_x(self, s):
        return (s - self.doc.v0) / self.spp()

    def visible(self):
        return self.doc.v0, self.doc.v0 + self.width() * self.spp()

    def set_view(self, v0, spp=None):
        d = self.doc
        if spp is not None:
            d.spp = max(0.02, spp)
            if d.spp * self.width() >= d.clip.n:
                d.spp = None
        span = self.width() * self.spp()
        d.v0 = int(max(0, min(v0, d.clip.n - span))) if d.spp is not None else 0
        self.update()
        self.changed.emit()

    def zoom(self, k, x=None):
        if not self.doc:
            return
        x = self.width() / 2 if x is None else x
        s = self.doc.v0 + x * self.spp()
        nspp = self.spp() / k
        self.set_view(s - x * nspp, nspp)

    def zoom_sel(self):
        d = self.doc
        if d and d.sel:
            a, b = d.sel
            pad = (b - a) * 0.05
            self.set_view(a - pad, (b - a + 2 * pad) / max(1, self.width()))

    def fit(self):
        if self.doc:
            self.doc.spp = None
            self.set_view(0)

    def ensure_visible(self, s):
        a, b = self.visible()
        if self.doc.spp is not None and not (a <= s <= b):
            self.set_view(s - (b - a) * 0.1)

    # 그리기
    def paintEvent(self, _):
        p = QPainter(self)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor(22, 24, 30))
        d = self.doc
        if not d:
            p.setPen(QColor(150, 150, 160))
            p.setFont(QFont("", 13))
            p.drawText(self.rect(), Qt.AlignCenter, "음원 파일을 끌어다 놓거나 Ctrl+O 로 여세요\n(MP3·WAV·FLAC·M4A·OGG·동영상 소리 등)")
            return
        R = self.RULER
        ch = d.clip.ch
        lane = (H - R) / ch
        spp = self.spp()
        # 파형
        mins, maxs = self._columns(W, spp)
        for c in range(ch):
            top = R + c * lane
            mid = top + lane / 2
            amp = lane / 2 * 0.92
            p.setPen(QPen(QColor(55, 60, 72), 1))
            p.drawLine(QLineF(0, mid, W, mid))
            if mins is None:
                continue
            p.setPen(QPen(QColor(90, 200, 150), 1))
            if spp >= 1:
                ys0 = mid - maxs[:, c] * amp
                ys1 = mid - mins[:, c] * amp
                p.drawLines([QLineF(x + .5, ys0[x], x + .5, ys1[x] + 0.6) for x in range(len(ys0))])
            else:   # 샘플이 보일 만큼 확대
                xs, ys = mins, maxs
                pts = [QPointF(xs[i], mid - ys[i, c] * amp) for i in range(len(xs))]
                for i in range(len(pts) - 1):
                    p.drawLine(pts[i], pts[i + 1])
                if spp < 0.12:
                    p.setBrush(QColor(90, 200, 150))
                    for q in pts:
                        p.drawEllipse(q, 2, 2)
            if c:
                p.setPen(QColor(55, 60, 72))
                p.drawLine(QLineF(0, top, W, top))
        # 선택 (파형 위에 반투명)
        if d.sel:
            x0, x1 = self.s_to_x(d.sel[0]), self.s_to_x(d.sel[1])
            p.fillRect(QRectF(x0, R, max(1, x1 - x0), H - R), QColor(90, 150, 255, 75))
            p.setPen(QPen(QColor(120, 170, 255), 1))
            p.drawLine(QLineF(x0, R, x0, H))
            p.drawLine(QLineF(x1, R, x1, H))
        # 눈금자
        p.fillRect(QRectF(0, 0, W, R), QColor(34, 37, 46))
        self._ruler(p, W, R, spp)
        # 커서·재생 위치
        x = self.s_to_x(d.cursor)
        p.setPen(QPen(QColor(240, 240, 240, 200), 1, Qt.DashLine))
        p.drawLine(QLineF(x, R, x, H))
        if self.playhead is not None:
            x = self.s_to_x(self.playhead)
            p.setPen(QPen(QColor(255, 90, 80), 2))
            p.drawLine(QLineF(x, 0, x, H))

    def _columns(self, W, spp):
        d = self.doc
        data = d.clip.data
        v0 = d.v0
        if spp < 1:
            n = int(W * spp) + 2
            seg = data[v0:v0 + n]
            xs = (np.arange(len(seg)) - 0) / spp
            return xs, seg
        edges = (v0 + np.arange(W + 1) * spp).astype(np.int64)
        edges = edges[edges < len(data)]
        if len(edges) < 2:
            return None, None
        if spp >= BASE_BLOCK and d.peaks is not None:
            pm, pM = d.peaks
            e = np.minimum(edges // BASE_BLOCK, len(pm) - 1)
            e = np.maximum.accumulate(e)
            return np.minimum.reduceat(pm, e[:-1], axis=0), np.maximum.reduceat(pM, e[:-1], axis=0)
        seg = data[edges[0]:edges[-1]]
        e = edges[:-1] - edges[0]
        return np.minimum.reduceat(seg, e, axis=0), np.maximum.reduceat(seg, e, axis=0)

    def _ruler(self, p, W, R, spp):
        sr = self.doc.clip.sr
        sec_per_px = spp / sr
        steps = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600]
        step = next((s for s in steps if s / sec_per_px >= 80), steps[-1])
        t0 = self.doc.v0 / sr
        t = np.ceil(t0 / step) * step
        p.setFont(QFont("", 8))
        while True:
            x = (t - t0) / sec_per_px
            if x > W:
                break
            p.setPen(QColor(120, 125, 140))
            p.drawLine(QLineF(x, R - 6, x, R))
            label = E.fmt_time(t, ms=step < 1)
            if step >= 1:
                label = label.split(".")[0]
            p.setPen(QColor(190, 195, 210))
            p.drawText(QPointF(x + 3, R - 8), label)
            t += step

    # 마우스
    def mousePressEvent(self, e):
        if not self.doc or e.button() != Qt.LeftButton:
            return
        s = max(0, min(self.doc.clip.n, self.x_to_s(e.position().x())))
        if e.modifiers() & Qt.ShiftModifier:
            a = self.doc.sel[0] if self.doc.sel else self.doc.cursor
            self._anchor = a
            self.doc.sel = (min(a, s), max(a, s))
        else:
            self._anchor = s
            self._press_x = e.position().x()
            self.doc.sel = None
            self.doc.cursor = s
            if self.win.player.playing:
                self.win.play_from(s)
        self.update()
        self.changed.emit()

    def mouseMoveEvent(self, e):
        if self._anchor is None or not (e.buttons() & Qt.LeftButton):
            return
        x = e.position().x()
        if x < 0:
            self.set_view(self.doc.v0 - self.spp() * 20)
        elif x > self.width():
            self.set_view(self.doc.v0 + self.spp() * 20)
        s = max(0, min(self.doc.clip.n, self.x_to_s(x)))
        a = self._anchor
        self.doc.sel = (min(a, s), max(a, s)) if abs(s - a) > self.spp() * 2 else None
        self.update()
        self.changed.emit()

    def mouseReleaseEvent(self, e):
        self._anchor = None

    def mouseDoubleClickEvent(self, e):
        self.win.select_all()

    def wheelEvent(self, e):
        if not self.doc:
            return
        dy = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ShiftModifier or e.angleDelta().x():
            self.set_view(self.doc.v0 - dy / 120 * self.width() * self.spp() * 0.15)
        else:
            self.zoom(1.25 if dy > 0 else 0.8, e.position().x())

    def resizeEvent(self, e):
        if self.doc:
            self.set_view(self.doc.v0)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.win.open_files([u.toLocalFile() for u in e.mimeData().urls()])


# ====================================================================== 입력 창
class Form(QDialog):
    """간단한 입력 창: fields = [(키, 이름, 기본값, 최소, 최대, 단위/소수점)]"""
    def __init__(self, parent, title, fields, note=""):
        super().__init__(parent)
        self.setWindowTitle(title)
        f = QFormLayout(self)
        self.w = {}
        for key, label, val, lo, hi, suffix, dec in fields:
            if isinstance(val, list):
                w = QComboBox()
                w.addItems(val)
            else:
                w = QDoubleSpinBox()
                w.setDecimals(dec)
                w.setRange(lo, hi)
                w.setValue(val)
                w.setSuffix(suffix)
            self.w[key] = w
            f.addRow(label, w)
        if note:
            n = QLabel(note)
            n.setWordWrap(True)
            n.setStyleSheet("color:gray")
            f.addRow(n)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def get(self):
        if self.exec() != QDialog.Accepted:
            return None
        return {k: (w.currentIndex() if isinstance(w, QComboBox) else w.value()) for k, w in self.w.items()}


class ExportDialog(QDialog):
    def __init__(self, parent, clip, has_sel, settings, split=False):
        super().__init__(parent)
        self.setWindowTitle("나눠 저장" if split else "저장 (내보내기)")
        self.st = settings
        f = QFormLayout(self)
        self.fmt = QComboBox()
        for k, (ext, desc) in E.EXPORT_FORMATS.items():
            self.fmt.addItem(f"{k}  ({ext}, {desc})", k)
        self.fmt.setCurrentIndex(max(0, self.fmt.findData(settings.value("exp/fmt", "MP3"))))
        f.addRow("형식", self.fmt)
        self.br = QComboBox()
        for b in (64, 96, 128, 160, 192, 256, 320):
            self.br.addItem(f"{b} kbps", b)
        self.br.setCurrentIndex(self.br.findData(int(settings.value("exp/br", 192))))
        f.addRow("음질 (비트레이트)", self.br)
        self.bits = QComboBox()
        for label, b in (("16 bit (CD)", 16), ("24 bit", 24), ("32 bit 실수", 32)):
            self.bits.addItem(label, b)
        f.addRow("비트 깊이", self.bits)
        self.sr = QComboBox()
        self.sr.addItem(f"원본 그대로 ({clip.sr} Hz)", 0)
        for s in (22050, 32000, 44100, 48000, 96000):
            self.sr.addItem(f"{s} Hz", s)
        f.addRow("샘플레이트", self.sr)
        self.ch = QComboBox()
        self.ch.addItem(f"원본 그대로 ({'스테레오' if clip.ch == 2 else '모노'})", 0)
        self.ch.addItem("모노", 1)
        self.ch.addItem("스테레오", 2)
        f.addRow("채널", self.ch)
        self.range = QComboBox()
        self.range.addItems(["전체", "선택 구간만"])
        self.range.setEnabled(has_sel and not split)
        if has_sel and not split:
            self.range.setCurrentIndex(1)
        if not split:
            f.addRow("범위", self.range)
        self.title = QLineEdit(clip.tags.get("title", ""))
        self.artist = QLineEdit(clip.tags.get("artist", ""))
        self.album = QLineEdit(clip.tags.get("album", ""))
        f.addRow("제목", self.title)
        f.addRow("가수", self.artist)
        f.addRow("앨범", self.album)
        self.split_box = None
        if split:
            self.how = QComboBox()
            self.how.addItems(["무음이 있는 곳에서 나누기", "일정 시간마다 나누기"])
            f.addRow("나누는 방법", self.how)
            self.th = QDoubleSpinBox()
            self.th.setRange(-80, -10)
            self.th.setValue(-45)
            self.th.setSuffix(" dB 이하를 무음으로")
            self.minsil = QDoubleSpinBox()
            self.minsil.setRange(0.2, 30)
            self.minsil.setValue(1.5)
            self.minsil.setSuffix(" 초 이상 무음")
            self.every = QDoubleSpinBox()
            self.every.setRange(0.1, 600)
            self.every.setValue(10)
            self.every.setSuffix(" 분마다")
            f.addRow("무음 기준", self.th)
            f.addRow("", self.minsil)
            f.addRow("시간 간격", self.every)
            self.count = QLabel()
            f.addRow("", self.count)
            for w in (self.how, self.th, self.minsil, self.every):
                (w.currentIndexChanged if isinstance(w, QComboBox) else w.valueChanged).connect(self._sync)
            self.clip = clip
        self.fmt.currentIndexChanged.connect(self._sync)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("저장…")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self._sync()

    def points(self):
        if self.how.currentIndex() == 0:
            return E.split_points_silence(self.clip.data, self.clip.sr, self.th.value(), self.minsil.value() * 1000)
        return E.split_points_every(self.clip.n, self.clip.sr, self.every.value() * 60)

    def _sync(self):
        k = self.fmt.currentData()
        self.br.setEnabled(k in ("MP3", "M4A", "OGG", "OPUS"))
        self.bits.setEnabled(k in ("WAV", "FLAC"))
        if hasattr(self, "how"):
            silence = self.how.currentIndex() == 0
            self.th.setEnabled(silence)
            self.minsil.setEnabled(silence)
            self.every.setEnabled(not silence)
            self.count.setText(f"→ {len(self.points()) + 1}개 파일로 나뉩니다")

    def options(self):
        self.st.setValue("exp/fmt", self.fmt.currentData())
        self.st.setValue("exp/br", self.br.currentData())
        return dict(fmt=self.fmt.currentData(), bitrate=self.br.currentData(), bits=self.bits.currentData(),
                    sr=self.sr.currentData() or None, channels=self.ch.currentData() or None,
                    tags={"title": self.title.text(), "artist": self.artist.text(), "album": self.album.text()})


# ====================================================================== 메인 창
HELP = """■ 재생
  Space : 재생 / 정지 (선택 구간이 있으면 그 구간만)      L : 반복 재생 켜기/끄기
  Home / End : 처음 / 끝으로      ← → : 1초 이동 (Shift: 10초)
■ 선택
  파형을 드래그 : 구간 선택      Shift+클릭 : 선택 늘리기      더블클릭·Ctrl+A : 전체 선택
  아래 '시작·끝' 칸에 시간을 직접 써도 됩니다 (예: 1:23.5)
■ 보기
  휠 : 확대·축소      Shift+휠 : 좌우 이동      Ctrl+0 : 전체 보기      Ctrl+E : 선택 구간 확대
■ 편집
  Ctrl+Z / Ctrl+Y : 실행 취소 / 다시      Delete : 선택 삭제      T : 선택만 남기고 자르기
  Ctrl+X / C / V : 잘라내기 / 복사 / 붙여넣기 (커서 위치에)
■ 파일
  Ctrl+O : 열기 (여러 개 가능)      Ctrl+S : 저장      Ctrl+Shift+S : 나눠 저장
  Ctrl+M : 목록의 파일들 합치기      효과는 선택 구간에만, 선택이 없으면 전체에 적용됩니다"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.st = QSettings("ArariAudio", "ArariAudio")
        self.setWindowTitle(APP)
        self.resize(1300, 760)
        if self.st.value("geometry"):
            self.restoreGeometry(self.st.value("geometry"))
        self.player = Player()
        self.docs: list[Doc] = []
        self.doc: Doc | None = None
        self.clipboard = None
        self.busy = False

        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.currentRowChanged.connect(self._pick)
        self.list.model().rowsMoved.connect(self._reorder)
        self.list.setMinimumWidth(220)
        lw = QWidget()
        lv = QVBoxLayout(lw)
        lv.setContentsMargins(4, 4, 4, 4)
        lv.addWidget(QLabel("열린 파일 (끌어서 순서 변경)"))
        lv.addWidget(self.list, 1)
        hb = QHBoxLayout()
        for text, fn in (("합치기", self.merge_dialog), ("닫기", self.close_doc)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            hb.addWidget(b)
        lv.addLayout(hb)

        self.wave = WaveView(self)
        self.wave.changed.connect(self._view_changed)
        self.scroll = QScrollBar(Qt.Horizontal)
        self.scroll.valueChanged.connect(self._scrolled)
        cw = QWidget()
        cv = QVBoxLayout(cw)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(0)
        cv.addWidget(self.wave, 1)
        cv.addWidget(self.scroll)
        cv.addWidget(self._transport())
        sp = QSplitter()
        sp.addWidget(lw)
        sp.addWidget(cw)
        sp.setStretchFactor(1, 1)
        sp.setSizes([240, 1060])
        self.setCentralWidget(sp)
        self.setAcceptDrops(True)
        self.prog = QProgressBar()
        self.prog.setMaximumWidth(220)
        self.prog.hide()
        self.statusBar().addPermanentWidget(self.prog)
        self._menus()
        self.timer = QTimer(self, interval=30)
        self.timer.timeout.connect(self._tick)
        if not self.player.available:
            self.statusBar().showMessage("소리 장치를 쓸 수 없어 재생은 안 됩니다 (편집·저장은 가능)", 8000)
        self._refresh()

    # ---------------------------------------------------------- 아래 막대
    def _transport(self):
        w = QWidget()
        w.setStyleSheet("QWidget{background:#262a33;color:#dde} QLineEdit{background:#1b1e25;border:1px solid #444;"
                        "padding:2px;min-width:90px} QPushButton{padding:4px 10px}")
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 6, 8, 6)
        self.b_play = QPushButton("▶ 재생")
        self.b_play.clicked.connect(self.toggle_play)
        self.b_stop = QPushButton("■")
        self.b_stop.clicked.connect(self.stop)
        self.b_loop = QPushButton("⟲ 반복")
        self.b_loop.setCheckable(True)
        self.pos_label = QLabel("00:00.000")
        self.pos_label.setFont(QFont("monospace", 12))
        self.pos_label.setMinimumWidth(110)
        h.addWidget(self.b_play)
        h.addWidget(self.b_stop)
        h.addWidget(self.b_loop)
        h.addSpacing(10)
        h.addWidget(self.pos_label)
        h.addSpacing(16)
        h.addWidget(QLabel("선택  시작"))
        self.f_start = QLineEdit()
        h.addWidget(self.f_start)
        h.addWidget(QLabel("끝"))
        self.f_end = QLineEdit()
        h.addWidget(self.f_end)
        h.addWidget(QLabel("길이"))
        self.f_len = QLabel("-")
        self.f_len.setMinimumWidth(90)
        h.addWidget(self.f_len)
        for f in (self.f_start, self.f_end):
            f.editingFinished.connect(self._typed_sel)
        h.addStretch()
        self.meter = QProgressBar()
        self.meter.setRange(0, 100)
        self.meter.setTextVisible(False)
        self.meter.setMaximumWidth(120)
        self.meter.setMaximumHeight(10)
        h.addWidget(self.meter)
        h.addWidget(QLabel("🔊"))
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 150)
        self.vol.setValue(100)
        self.vol.setMaximumWidth(110)
        self.vol.valueChanged.connect(lambda v: setattr(self.player, "volume", v / 100))
        h.addWidget(self.vol)
        return w

    # ---------------------------------------------------------- 메뉴
    def _menus(self):
        mb = self.menuBar()
        tb = QToolBar()
        tb.setMovable(False)
        self.addToolBar(tb)

        def act(menu, text, fn, key=None, tool=False):
            a = QAction(text, self)
            if key:
                a.setShortcut(QKeySequence(key))
            a.triggered.connect(fn)
            menu.addAction(a)
            if tool:
                tb.addAction(a)
            return a
        m = mb.addMenu("파일")
        act(m, "열기…", self.open_dialog, "Ctrl+O", True)
        act(m, "저장 (내보내기)…", self.export_dialog, "Ctrl+S", True)
        act(m, "나눠 저장 (무음·시간 기준)…", self.split_dialog, "Ctrl+Shift+S")
        m.addSeparator()
        act(m, "목록의 파일들 합치기…", self.merge_dialog, "Ctrl+M", True)
        act(m, "닫기", self.close_doc, "Ctrl+W")
        m.addSeparator()
        act(m, "끝내기", self.close, "Ctrl+Q")
        tb.addSeparator()
        m = mb.addMenu("편집")
        act(m, "실행 취소", self.undo, "Ctrl+Z", True)
        act(m, "다시 실행", self.redo, "Ctrl+Y", True)
        m.addSeparator()
        act(m, "잘라내기", self.cut, "Ctrl+X")
        act(m, "복사", self.copy, "Ctrl+C")
        act(m, "붙여넣기 (커서 위치)", self.paste, "Ctrl+V")
        act(m, "선택 삭제", self.delete_sel, "Delete", True)
        act(m, "선택만 남기고 자르기", self.crop_sel, "T", True)
        act(m, "무음 넣기…", self.insert_silence)
        m.addSeparator()
        act(m, "전체 선택", self.select_all, "Ctrl+A")
        act(m, "선택 해제", self.select_none, "Escape")
        tb.addSeparator()
        m = mb.addMenu("효과")
        act(m, "볼륨 조절…", self.fx_gain, "Ctrl+G", True)
        act(m, "노멀라이즈 (최대 음량 맞추기)…", self.fx_normalize, None, True)
        act(m, "음량 맞추기 (여러 곡 같은 크기로)…", self.fx_loudness)
        m.addSeparator()
        act(m, "페이드 인", lambda: self.fx_fade("in"), "Ctrl+[", True)
        act(m, "페이드 아웃", lambda: self.fx_fade("out"), "Ctrl+]", True)
        m.addSeparator()
        act(m, "앞뒤 무음 자르기…", self.fx_trim_silence)
        act(m, "중간의 긴 무음 줄이기…", self.fx_shorten_silence)
        m.addSeparator()
        act(m, "속도 (음높이 유지)…", self.fx_tempo, None, True)
        act(m, "음높이 (길이 유지)…", self.fx_pitch)
        act(m, "테이프 속도 (속도+음높이)…", self.fx_speed)
        m.addSeparator()
        act(m, "거꾸로 재생", lambda: self.simple_fx("거꾸로", lambda d, a, b: E.reverse(d, a, b)))
        act(m, "위상 반전", lambda: self.simple_fx("위상 반전", lambda d, a, b: E.invert(d, a, b)))
        act(m, "모노로", lambda: self.whole_fx("모노로", E.to_mono))
        act(m, "스테레오로", lambda: self.whole_fx("스테레오로", E.to_stereo))
        act(m, "왼쪽·오른쪽 바꾸기", lambda: self.whole_fx("좌우 바꾸기", E.swap_channels))
        m = mb.addMenu("보기")
        act(m, "확대", lambda: self.wave.zoom(1.5), "Ctrl+=")
        act(m, "축소", lambda: self.wave.zoom(1 / 1.5), "Ctrl+-")
        act(m, "전체 보기", self.wave.fit, "Ctrl+0")
        act(m, "선택 구간 확대", self.wave.zoom_sel, "Ctrl+E")
        m = mb.addMenu("재생")
        act(m, "재생 / 정지", self.toggle_play, "Space")
        act(m, "반복 재생", lambda: self.b_loop.toggle(), "L")
        act(m, "처음으로", lambda: self.move_cursor(0, absolute=True), "Home")
        act(m, "끝으로", lambda: self.move_cursor(10 ** 12, absolute=True), "End")
        act(m, "1초 뒤로", lambda: self.move_cursor(-1), "Left")
        act(m, "1초 앞으로", lambda: self.move_cursor(1), "Right")
        act(m, "10초 뒤로", lambda: self.move_cursor(-10), "Shift+Left")
        act(m, "10초 앞으로", lambda: self.move_cursor(10), "Shift+Right")
        m = mb.addMenu("도움말")
        act(m, "단축키", lambda: QMessageBox.information(self, "단축키", HELP), "F1")

    # ---------------------------------------------------------- 파일
    def open_dialog(self):
        exts = " ".join(f"*{e}" for e in sorted(E.AUDIO_EXT))
        files, _ = QFileDialog.getOpenFileNames(self, "음원 열기", self.st.value("dir", ""),
                                                f"음원·동영상 ({exts});;모든 파일 (*)")
        if files:
            self.open_files(files)

    def open_files(self, paths):
        paths = [p for p in paths if os.path.isfile(p)]
        if not paths:
            return
        self.st.setValue("dir", os.path.dirname(paths[0]))

        def job(progress):
            out, errs = [], []
            for i, p in enumerate(paths):
                try:
                    out.append(E.load(p))
                except Exception as e:
                    errs.append(f"{os.path.basename(p)}: {e}")
                progress(i + 1, len(paths))
            return out, errs

        def done(r):
            clips, errs = r
            for c in clips:
                self.add_doc(Doc(c))
            if errs:
                QMessageBox.warning(self, "열기 실패", "\n".join(errs[:10]))
        self.run("여는 중…", job, done)

    def add_doc(self, doc):
        self.docs.append(doc)
        it = QListWidgetItem()
        it.setData(Qt.UserRole, id(doc))
        self.list.addItem(it)
        self.list.setCurrentRow(self.list.count() - 1)
        self._label_items()

    def _label_items(self):
        for i in range(self.list.count()):
            it = self.list.item(i)
            d = self._doc_by_id(it.data(Qt.UserRole))
            if d:
                c = d.clip
                it.setText(f"{'● ' if d.dirty else ''}{c.name}\n   {E.fmt_time(c.duration, False)} · "
                           f"{c.sr // 1000 if c.sr % 1000 == 0 else c.sr / 1000:g}kHz · {'스테레오' if c.ch == 2 else '모노'}")

    def _doc_by_id(self, i):
        return next((d for d in self.docs if id(d) == i), None)

    def _pick(self, row):
        self.stop()
        self.doc = self._doc_by_id(self.list.item(row).data(Qt.UserRole)) if row >= 0 else None
        self.wave.doc = self.doc
        self._refresh()

    def _reorder(self, *_):
        order = [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]
        self.docs.sort(key=lambda d: order.index(id(d)))

    def close_doc(self):
        if not self.doc:
            return
        if self.doc.dirty and QMessageBox.question(self, "닫기", f"{self.doc.clip.name}\n저장하지 않은 변경이 있습니다. 닫을까요?") != QMessageBox.Yes:
            return
        self.stop()
        row = self.list.currentRow()
        self.docs.remove(self.doc)
        self.list.takeItem(row)
        if not self.docs:
            self.doc = None
            self.wave.doc = None
            self._refresh()

    def _ask_path(self, opts, default_name):
        ext = E.EXPORT_FORMATS[opts["fmt"]][0]
        start = os.path.join(self.st.value("out_dir", self.st.value("dir", "")), default_name + ext)
        path, _ = QFileDialog.getSaveFileName(self, "저장", start, f"{opts['fmt']} (*{ext})")
        if path and not path.lower().endswith(ext):
            path += ext
        if path:
            self.st.setValue("out_dir", os.path.dirname(path))
        return path

    def export_dialog(self):
        d = self.doc
        if not d:
            return
        dlg = ExportDialog(self, d.clip, bool(d.sel), self.st)
        if dlg.exec() != QDialog.Accepted:
            return
        opts = dlg.options()
        part = dlg.range.currentIndex() == 1 and d.sel
        base = os.path.splitext(d.clip.name)[0] + ("_구간" if part else "")
        path = self._ask_path(opts, base)
        if not path:
            return
        a, b = d.sel if part else (0, d.clip.n)
        clip = d.clip

        def done(p):
            if not part:
                d.dirty = False
                self._label_items()
            self.statusBar().showMessage(f"저장했습니다: {p}  ({os.path.getsize(p) / 1048576:.1f} MB)", 8000)
        self.run("저장 중…", lambda pr: E.save(clip, path, start=a, end=b, **opts), done)

    def split_dialog(self):
        d = self.doc
        if not d:
            return
        dlg = ExportDialog(self, d.clip, False, self.st, split=True)
        if dlg.exec() != QDialog.Accepted:
            return
        opts, pts = dlg.options(), dlg.points()
        folder = QFileDialog.getExistingDirectory(self, "나눈 파일을 저장할 폴더", self.st.value("out_dir", ""))
        if not folder:
            return
        self.st.setValue("out_dir", folder)
        bounds = [0] + pts + [d.clip.n]
        base = os.path.splitext(d.clip.name)[0]
        ext = E.EXPORT_FORMATS[opts["fmt"]][0]
        clip = d.clip

        def job(progress):
            out = []
            n = len(bounds) - 1
            for i in range(n):
                p = os.path.join(folder, f"{base}_{i + 1:02d}{ext}")
                o = dict(opts)
                o["tags"] = dict(opts["tags"], tracknumber=str(i + 1)) if opts["fmt"] in ("WAV", "FLAC") else \
                    dict(opts["tags"], track=str(i + 1))
                E.save(clip, p, start=bounds[i], end=bounds[i + 1], **o)
                out.append(p)
                progress(i + 1, n)
            return out
        self.run("나눠 저장 중…", job, lambda r: QMessageBox.information(
            self, "나눠 저장", f"{len(r)}개 파일로 저장했습니다.\n{folder}"))

    def merge_dialog(self):
        sel = [self._doc_by_id(i.data(Qt.UserRole)) for i in self.list.selectedItems()]
        docs = [d for d in self.docs if d in sel] if len(sel) >= 2 else list(self.docs)
        if len(docs) < 2:
            QMessageBox.information(self, "합치기", "파일을 2개 이상 열어 주세요.\n(목록에서 여러 개를 고르면 고른 것만, 아니면 전체를 목록 순서대로 합칩니다)")
            return
        r = Form(self, f"{len(docs)}개 파일 합치기 (목록 순서대로)", [
            ("xf", "이어지는 곳 크로스페이드", 0.0, 0, 30, " 초", 2),
            ("gap", "파일 사이 무음", 0.0, 0, 60, " 초", 2),
            ("norm", "음량", ["그대로", "모두 같은 크기로 맞추고 합치기"], 0, 0, "", 0),
        ], note="샘플레이트·채널이 다르면 가장 높은 것에 맞춥니다. 크로스페이드와 무음은 둘 중 하나만 적용됩니다.").get()
        if not r:
            return
        clips = [d.clip for d in docs]

        def job(progress):
            cs = clips
            if r["norm"] == 1:
                cs = [E.Clip(E.loudness(c.data, 0, c.n, -16), c.sr, c.name) for c in clips]
            data, sr = E.merge(cs, r["xf"] * 1000, r["gap"] * 1000, progress=progress)
            return E.Clip(data, sr, f"합친 파일 ({len(clips)}개).wav")

        def done(clip):
            doc = Doc(clip)
            doc.dirty = True
            self.add_doc(doc)
        self.run("합치는 중…", job, done)

    # ---------------------------------------------------------- 편집
    def apply(self, label, new_data, new_sr=None, sel=None, cursor=None):
        d = self.doc
        self.stop()
        d.push(new_data, label, new_sr)
        if sel is not None:
            d.sel = sel if sel else None
        if cursor is not None:
            d.cursor = cursor
        d.clamp()
        if d.spp is not None and d.spp * self.wave.width() >= d.clip.n:
            d.spp = None
        self.statusBar().showMessage(label, 3000)
        self._label_items()
        self._refresh()

    def undo(self):
        d = self.doc
        if not d or not d.undo:
            return
        self.stop()
        data, sr, label, sel, cur = d.undo.pop()
        d.redo.append((d.clip.data, d.clip.sr, label, d.sel, d.cursor))
        d.clip.data, d.clip.sr, d.sel, d.cursor = data, sr, sel, cur
        d.build_peaks()
        d.clamp()
        d.dirty = True
        self.statusBar().showMessage(f"실행 취소: {label}", 3000)
        self._label_items()
        self._refresh()

    def redo(self):
        d = self.doc
        if not d or not d.redo:
            return
        self.stop()
        data, sr, label, sel, cur = d.redo.pop()
        d.undo.append((d.clip.data, d.clip.sr, label, d.sel, d.cursor))
        d.clip.data, d.clip.sr, d.sel, d.cursor = data, sr, sel, cur
        d.build_peaks()
        d.clamp()
        self.statusBar().showMessage(f"다시 실행: {label}", 3000)
        self._label_items()
        self._refresh()

    def _need_sel(self):
        if not self.doc or not self.doc.sel:
            self.statusBar().showMessage("먼저 파형을 드래그해서 구간을 선택하세요", 4000)
            return None
        return self.doc.sel

    def copy(self):
        s = self._need_sel()
        if s:
            self.clipboard = (self.doc.clip.data[s[0]:s[1]].copy(), self.doc.clip.sr)
            self.statusBar().showMessage(f"복사: {E.fmt_time((s[1] - s[0]) / self.doc.clip.sr)}", 3000)

    def cut(self):
        s = self._need_sel()
        if s:
            self.copy()
            self.apply("잘라내기", E.delete(self.doc.clip.data, *s), sel=False, cursor=s[0])

    def paste(self):
        d = self.doc
        if not d or self.clipboard is None:
            return
        part, sr = self.clipboard
        if sr != d.clip.sr:
            part = E.resample(part, sr, d.clip.sr)
        part = E.match_channels(part, d.clip.ch)
        data = d.clip.data
        pos = d.cursor
        if d.sel:
            data, pos = E.delete(data, *d.sel), d.sel[0]
        self.apply("붙여넣기", E.insert(data, pos, part), sel=(pos, pos + len(part)), cursor=pos)

    def delete_sel(self):
        s = self._need_sel()
        if s:
            self.apply("선택 삭제", E.delete(self.doc.clip.data, *s), sel=False, cursor=s[0])

    def crop_sel(self):
        s = self._need_sel()
        if s:
            self.apply("선택만 남기기", E.crop(self.doc.clip.data, *s), sel=False, cursor=0)
            self.wave.fit()

    def insert_silence(self):
        d = self.doc
        if not d:
            return
        r = Form(self, "무음 넣기", [("sec", "길이", 1.0, 0.01, 3600, " 초", 2)], note="커서 위치에 넣습니다.").get()
        if r:
            n = int(r["sec"] * d.clip.sr)
            self.apply("무음 넣기", E.insert(d.clip.data, d.cursor, E.silence(n, d.clip.ch)),
                       sel=(d.cursor, d.cursor + n))

    def select_all(self):
        if self.doc:
            self.doc.sel = (0, self.doc.clip.n)
            self._refresh()

    def select_none(self):
        if self.doc:
            self.doc.sel = None
            self._refresh()

    # ---------------------------------------------------------- 효과
    def _target(self):
        d = self.doc
        return d.range() if d else None

    def simple_fx(self, label, fn):
        if self.doc:
            a, b = self._target()
            self.apply(label, fn(self.doc.clip.data, a, b))

    def whole_fx(self, label, fn):
        if self.doc:
            self.apply(label, fn(self.doc.clip.data))

    def bg_fx(self, label, fn, sel_mode="region"):
        """시간이 걸리는 효과 (ffmpeg): 선택 구간 또는 전체를 바꿔 끼움"""
        d = self.doc
        if not d:
            return
        a, b = self._target()
        data, sr = d.clip.data, d.clip.sr

        def job(progress):
            part = fn(data[a:b], sr)
            return np.concatenate([data[:a], part, data[b:]]), len(part)

        def done(r):
            new, n = r
            self.apply(label, new, sel=(a, a + n) if d.sel else False)
        self.run(label + " 적용 중…", job, done)

    def fx_gain(self):
        if not self.doc:
            return
        a, b = self._target()
        pk = E.peak_db(self.doc.clip.data[a:b])
        r = Form(self, "볼륨 조절", [("db", "바꿀 양", 3.0, -60, 40, " dB", 1)],
                 note=f"지금 최대 음량 {pk:.1f} dBFS.  +6dB ≈ 2배, -6dB ≈ 절반.  0dB 를 넘으면 소리가 깨집니다.").get()
        if r:
            self.simple_fx(f"볼륨 {r['db']:+.1f}dB", lambda d, a, b: E.gain(d, a, b, r["db"]))
            if E.peak_db(self.doc.clip.data[a:b]) > 0:
                self.statusBar().showMessage("주의: 소리가 0dB 를 넘어 깨질 수 있습니다 (노멀라이즈 권장)", 6000)

    def fx_normalize(self):
        r = Form(self, "노멀라이즈", [("db", "최대 음량", -1.0, -30, 0, " dBFS", 1)],
                 note="가장 큰 소리가 이 값이 되도록 전체를 키우거나 줄입니다.").get() if self.doc else None
        if r:
            self.simple_fx("노멀라이즈", lambda d, a, b: E.normalize(d, a, b, r["db"]))

    def fx_loudness(self):
        r = Form(self, "음량 맞추기", [("db", "평균 음량", -16.0, -40, -6, " dB", 1)],
                 note="여러 곡을 같은 크기로 들리게 맞출 때 씁니다. 음악 -14~-16, 말소리 -18~-20 정도. "
                      "최대치는 -1dB 를 넘지 않게 합니다.").get() if self.doc else None
        if r:
            self.simple_fx("음량 맞추기", lambda d, a, b: E.loudness(d, a, b, r["db"]))

    def fx_fade(self, kind):
        d = self.doc
        if not d:
            return
        if d.sel:
            a, b = d.sel
        else:
            r = Form(self, "페이드 " + ("인" if kind == "in" else "아웃"),
                     [("sec", "길이", 3.0, 0.05, 600, " 초", 2)], note="선택 구간이 없어 처음/끝부분에 적용합니다.").get()
            if not r:
                return
            n = min(d.clip.n, int(r["sec"] * d.clip.sr))
            a, b = (0, n) if kind == "in" else (d.clip.n - n, d.clip.n)
        self.apply("페이드 " + ("인" if kind == "in" else "아웃"), E.fade(d.clip.data, a, b, kind))

    def fx_trim_silence(self):
        d = self.doc
        r = Form(self, "앞뒤 무음 자르기", [("th", "이보다 작은 소리는 무음", -50.0, -90, -10, " dB", 0),
                                         ("keep", "남겨 둘 여유", 0.1, 0, 5, " 초", 2)]).get() if d else None
        if r:
            new, cut = E.trim_silence(d.clip.data, d.clip.sr, r["th"], r["keep"] * 1000)
            if len(new) == d.clip.n:
                self.statusBar().showMessage("자를 무음이 없습니다", 4000)
                return
            self.apply(f"앞뒤 무음 자르기 ({E.fmt_time((d.clip.n - len(new)) / d.clip.sr)} 줄어듦)", new,
                       sel=False, cursor=0)
            self.wave.fit()

    def fx_shorten_silence(self):
        d = self.doc
        r = Form(self, "중간의 긴 무음 줄이기", [
            ("th", "이보다 작은 소리는 무음", -45.0, -90, -10, " dB", 0),
            ("min", "이보다 긴 무음만", 0.7, 0.1, 60, " 초", 2),
            ("keep", "줄인 뒤 남길 길이", 0.3, 0, 10, " 초", 2)],
            note="강의·회의 녹음에서 말 사이 공백을 줄일 때 씁니다.").get() if d else None
        if r:
            before = d.clip.n
            new = E.shorten_silence(d.clip.data, d.clip.sr, r["th"], r["min"] * 1000, r["keep"] * 1000)
            self.apply(f"무음 줄이기 ({E.fmt_time((before - len(new)) / d.clip.sr)} 줄어듦)", new, sel=False)
            self.wave.fit()

    def fx_tempo(self):
        r = Form(self, "속도 (음높이 유지)", [("pct", "속도", 125.0, 25, 400, " %", 0)],
                 note="100% = 그대로, 150% = 1.5배 빠르게. 목소리 높이는 그대로입니다.").get() if self.doc else None
        if r and r["pct"] != 100:
            self.bg_fx(f"속도 {r['pct']:.0f}%", lambda x, sr: E.tempo(x, sr, r["pct"] / 100))

    def fx_pitch(self):
        r = Form(self, "음높이 (길이 유지)", [("st", "반음", 2.0, -12, 12, " 반음", 1)],
                 note="+12 = 한 옥타브 위, -12 = 한 옥타브 아래. 노래 키 바꾸기에 씁니다.").get() if self.doc else None
        if r and r["st"]:
            self.bg_fx(f"음높이 {r['st']:+.1f}", lambda x, sr: E.pitch(x, sr, r["st"]))

    def fx_speed(self):
        r = Form(self, "테이프 속도", [("pct", "속도", 110.0, 25, 400, " %", 0)],
                 note="속도와 음높이가 함께 바뀝니다 (빠르게 하면 목소리가 높아짐).").get() if self.doc else None
        if r and r["pct"] != 100:
            self.bg_fx(f"테이프 속도 {r['pct']:.0f}%", lambda x, sr: E.speed(x, sr, r["pct"] / 100))

    # ---------------------------------------------------------- 재생
    def toggle_play(self):
        if self.player.playing:
            self.stop()
        else:
            d = self.doc
            if not d:
                return
            if d.sel:
                self.play_range(*d.sel)
            else:
                self.play_from(d.cursor if d.cursor < d.clip.n - 100 else 0)

    def play_from(self, s):
        self.play_range(s, self.doc.clip.n)

    def play_range(self, a, b):
        try:
            self.player.play(self.doc.clip.data, self.doc.clip.sr, a, b, loop=self.b_loop.isChecked())
        except Exception as e:
            QMessageBox.warning(self, "재생", str(e))
            return
        self.player.volume = self.vol.value() / 100
        self.b_play.setText("⏸ 정지")
        self.timer.start()

    def stop(self):
        was = self.player.playing
        self.player.stop()
        self.timer.stop()
        self.wave.playhead = None
        self.b_play.setText("▶ 재생")
        self.meter.setValue(0)
        if was:
            self.wave.update()

    def _tick(self):
        if not self.doc:
            return
        pos = self.player.pos
        self.wave.playhead = pos
        self.wave.ensure_visible(pos)
        self.wave.update()
        self.pos_label.setText(E.fmt_time(pos / self.doc.clip.sr))
        lv = max(self.player.level)
        self.meter.setValue(int(max(0, min(100, (20 * np.log10(lv) + 60) / 60 * 100))) if lv > 0 else 0)
        if not self.player.playing:
            self.doc.cursor = pos if not self.doc.sel else self.doc.cursor
            self.stop()
            self._refresh()

    def move_cursor(self, sec, absolute=False):
        d = self.doc
        if not d:
            return
        s = int(sec) if absolute else d.cursor + int(sec * d.clip.sr)
        d.cursor = max(0, min(d.clip.n, s))
        self.wave.ensure_visible(d.cursor)
        if self.player.playing:
            self.play_from(d.cursor)
        self._refresh()

    # ---------------------------------------------------------- 표시
    def _typed_sel(self):
        d = self.doc
        if not d:
            return
        try:
            a = int(E.parse_time(self.f_start.text()) * d.clip.sr)
            b = int(E.parse_time(self.f_end.text()) * d.clip.sr)
        except ValueError:
            self._refresh()
            return
        a, b = sorted((max(0, min(d.clip.n, a)), max(0, min(d.clip.n, b))))
        d.sel = (a, b) if b > a else None
        d.cursor = a
        self._refresh()

    def _view_changed(self):
        self._sync_scroll()
        self._sync_fields()

    def _sync_scroll(self):
        d = self.doc
        self.scroll.blockSignals(True)
        if not d or d.spp is None:
            self.scroll.setRange(0, 0)
        else:
            page = int(self.wave.width() * d.spp)
            self.scroll.setRange(0, max(0, d.clip.n - page))
            self.scroll.setPageStep(max(1, page))
            self.scroll.setSingleStep(max(1, page // 20))
            self.scroll.setValue(d.v0)
        self.scroll.blockSignals(False)

    def _scrolled(self, v):
        if self.doc and self.doc.spp is not None:
            self.doc.v0 = v
            self.wave.update()

    def _sync_fields(self):
        d = self.doc
        if not d:
            for f in (self.f_start, self.f_end):
                f.setText("")
            self.f_len.setText("-")
            return
        sr = d.clip.sr
        if d.sel:
            a, b = d.sel
            self.f_start.setText(E.fmt_time(a / sr))
            self.f_end.setText(E.fmt_time(b / sr))
            self.f_len.setText(E.fmt_time((b - a) / sr))
        else:
            self.f_start.setText(E.fmt_time(d.cursor / sr))
            self.f_end.setText("")
            self.f_len.setText("선택 없음")
        if not self.player.playing:
            self.pos_label.setText(E.fmt_time(d.cursor / sr))

    def _refresh(self):
        d = self.doc
        self.wave.update()
        self._sync_scroll()
        self._sync_fields()
        if d:
            c = d.clip
            self.setWindowTitle(f"{'● ' if d.dirty else ''}{c.name} — {E.fmt_time(c.duration, False)} - {APP}")
            self.statusBar().showMessage(
                f"{c.sr} Hz · {'스테레오' if c.ch == 2 else '모노'} · 길이 {E.fmt_time(c.duration)} · "
                f"최대 {E.peak_db(c.data):.1f} dB · 실행 취소 {len(d.undo)}단계")
        else:
            self.setWindowTitle(APP)

    def run(self, msg, fn, done):
        if self.busy:
            return
        self.busy = True
        self.prog.show()
        self.prog.setRange(0, 0)
        self.statusBar().showMessage(msg)
        QApplication.setOverrideCursor(Qt.BusyCursor)
        t = Task(fn)
        self._task = t

        def fin():
            self.busy = False
            self.prog.hide()
            QApplication.restoreOverrideCursor()
        t.progress.connect(lambda a, b: (self.prog.setRange(0, b), self.prog.setValue(a)))
        t.done.connect(lambda r: (fin(), done(r)))
        t.failed.connect(lambda e: (fin(), QMessageBox.warning(self, "오류", e)))
        t.start()

    # ---------------------------------------------------------- 창
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.open_files([u.toLocalFile() for u in e.mimeData().urls()])

    def closeEvent(self, e):
        dirty = [d.clip.name for d in self.docs if d.dirty]
        if dirty and QMessageBox.question(self, "끝내기", "저장하지 않은 파일이 있습니다:\n" + "\n".join(dirty[:8]) +
                                          "\n\n그래도 끝낼까요?") != QMessageBox.Yes:
            e.ignore()
            return
        self.player.stop()
        self.st.setValue("geometry", self.saveGeometry())
        e.accept()
