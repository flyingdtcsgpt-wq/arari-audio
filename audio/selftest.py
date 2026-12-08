"""자체 점검 - 빌드된 실행 파일이 실제로 동작하는지 (CI)"""
import os
import sys
import tempfile
import time
import traceback

import numpy as np


def run(report):
    lines, fails = [], []

    def log(s):
        lines.append(s)
        print(s, flush=True)

    def check(name, fn, critical=True):
        t = time.time()
        try:
            r = fn()
            log(f"[OK]   {name} ({time.time() - t:.2f}s) {r if r is not None else ''}")
        except Exception as e:
            log(f"[{'FAIL' if critical else 'WARN'}] {name}: {type(e).__name__}: {e}")
            if critical:
                fails.append(name)
                log(traceback.format_exc())

    from . import engine as E
    log(f"ArariAudio selftest  {sys.platform}  frozen={getattr(sys, 'frozen', False)}")
    d = tempfile.mkdtemp(prefix="arariaudio_")
    sr = 44100
    t = np.arange(sr * 5) / sr
    tone = (0.4 * np.sin(2 * np.pi * 440 * t)).astype("float32")
    tone[sr * 2:sr * 3] = 0
    clip = E.Clip(np.c_[tone, tone * 0.5], sr, "test")

    check("ffmpeg", lambda: E.ffmpeg_exe())
    for fmt, (ext, _) in E.EXPORT_FORMATS.items():
        def rt(fmt=fmt, ext=ext):
            p = os.path.join(d, "out" + ext)
            E.save(clip, p, fmt, bitrate=192, tags={"title": "테스트", "artist": "아라리"})
            c = E.load(p)
            assert abs(c.duration - 5) < 0.1, c.duration
            return f"{os.path.getsize(p)} bytes, {c.sr}Hz, tags={c.tags.get('title', '')}"
        check(f"저장·열기 {fmt}", rt)

    def m4a_video():
        p = os.path.join(d, "v.mp4")
        E._ff(["-y", "-f", "lavfi", "-i", "color=c=black:s=160x120:d=2", "-f", "lavfi", "-i",
               "sine=frequency=300:duration=2", "-shortest", "-c:v", "mpeg4", "-c:a", "aac", p])
        return E.load(p).data.shape
    check("동영상에서 소리 열기", m4a_video)
    data = clip.data
    check("볼륨·노멀라이즈·음량", lambda: (round(E.peak_db(E.normalize(data, 0, len(data), -1)), 2),
                                        round(E.rms_db(E.loudness(data, 0, len(data), -20)), 2)))
    check("페이드·자르기·삭제·삽입", lambda: (E.fade(data, 0, sr, "in").shape, E.crop(data, 0, sr).shape,
                                         E.delete(data, 0, sr).shape, E.insert(data, sr, data[:100]).shape))
    check("속도·음높이·테이프", lambda: (E.tempo(data, sr, 1.5).shape, E.pitch(data, sr, 3).shape,
                                       E.speed(data, sr, 2).shape))
    check("무음 제거·줄이기", lambda: (E.trim_silence(data, sr)[0].shape, E.shorten_silence(data, sr, -45, 500, 200).shape))
    check("합치기 (다른 샘플레이트·채널)", lambda: E.merge([clip, E.Clip(E.to_mono(data)[:sr], 22050, "b")], 300)[0].shape)
    check("나누기 지점", lambda: E.split_points_silence(data, sr, -45, 500, 1))

    def ui():
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen") if sys.platform.startswith("linux") else None
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication(sys.argv[:1])
        from .ui import Doc, MainWindow
        w = MainWindow()
        w.resize(1000, 600)
        w.show()
        w.add_doc(Doc(E.Clip(data.copy(), sr, "t.wav")))
        app.processEvents()
        w.doc.sel = (sr, sr * 2)
        w.delete_sel()
        w.undo()
        w.fx_fade("out") if False else None
        w.wave.zoom(8)
        app.processEvents()
        img = w.grab()
        w.doc.dirty = False
        w.close()
        return f"화면 {img.width()}x{img.height()}, 재생 장치={'있음' if w.player.available else '없음'}"
    check("화면", ui)
    log(f"\n결과: 실패 {len(fails)}")
    with open(report, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 1 if fails else 0
