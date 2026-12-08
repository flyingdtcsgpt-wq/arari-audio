"""재생 (sounddevice / PortAudio)"""
import threading

import numpy as np

try:
    import sounddevice as sd
    _ERR = None
except Exception as e:  # PortAudio 가 없는 환경
    sd = None
    _ERR = str(e)


class Player:
    def __init__(self):
        self.data = None
        self.sr = 44100
        self.pos = 0
        self.end = 0
        self.loop = False
        self.loop_start = 0
        self.volume = 1.0
        self.level = (0.0, 0.0)       # 최근 재생 구간 최대치 (미터용)
        self.stream = None
        self.lock = threading.Lock()
        self.error = _ERR

    @property
    def available(self):
        return sd is not None

    @property
    def playing(self):
        return self.stream is not None and self.stream.active

    def play(self, data, sr, start, end=None, loop=False):
        self.stop()
        if sd is None:
            raise RuntimeError("소리 장치를 쓸 수 없습니다: " + (self.error or ""))
        with self.lock:
            self.data, self.sr = data, sr
            self.pos = int(start)
            self.end = int(end if end is not None else len(data))
            self.loop, self.loop_start = loop, int(start)
        ch = data.shape[1]

        def cb(out, frames, _time, _status):
            with self.lock:
                a = self.pos
                b = min(a + frames, self.end)
                n = b - a
                if n > 0:
                    chunk = self.data[a:b] * self.volume
                    out[:n] = chunk
                    pk = np.max(np.abs(chunk), axis=0)
                    self.level = (float(pk[0]), float(pk[-1]))
                if n < frames:
                    if self.loop and self.end > self.loop_start:
                        rest = frames - n
                        m = min(rest, self.end - self.loop_start)
                        out[n:n + m] = self.data[self.loop_start:self.loop_start + m] * self.volume
                        out[n + m:] = 0
                        self.pos = self.loop_start + m
                        return
                    out[n:] = 0
                    self.pos = self.end
                    self.level = (0.0, 0.0)
                    raise sd.CallbackStop
                self.pos = b

        self.stream = sd.OutputStream(samplerate=sr, channels=ch, dtype="float32", callback=cb,
                                      blocksize=1024, latency="low")
        self.stream.start()

    def stop(self):
        s, self.stream = self.stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
        self.level = (0.0, 0.0)
