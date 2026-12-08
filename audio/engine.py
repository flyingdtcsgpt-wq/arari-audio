"""음원 처리 엔진 (UI 와 무관)

데이터는 float32 numpy 배열 (샘플 수, 채널 수), 값 범위 -1~1.
- 읽기/쓰기: WAV·FLAC·OGG·MP3·AIFF 는 libsndfile(soundfile), 그 밖(M4A·AAC·WMA·OPUS·동영상 소리)은 ffmpeg
- 편집·효과: 자르기, 삭제, 삽입, 무음, 페이드, 볼륨, 노멀라이즈, 음량 맞추기, 무음 제거, 속도·음높이, 채널
- 합치기 / 나누기
"""
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

import numpy as np

try:
    import soundfile as sf
except Exception:  # pragma: no cover
    sf = None

SF_EXT = {".wav", ".flac", ".ogg", ".oga", ".mp3", ".aif", ".aiff", ".aifc", ".au", ".snd", ".caf", ".w64"}
FF_EXT = {".m4a", ".aac", ".wma", ".opus", ".ac3", ".amr", ".3gp", ".m4b", ".mka", ".webm",
          ".mp4", ".mov", ".mkv", ".avi", ".wmv", ".flv", ".mpg", ".mpeg", ".ts"}   # 동영상은 소리만
AUDIO_EXT = SF_EXT | FF_EXT

EXPORT_FORMATS = {   # 이름: (확장자, 설명)
    "MP3": (".mp3", "가장 널리 쓰임"),
    "WAV": (".wav", "무손실 · 큼"),
    "FLAC": (".flac", "무손실 압축"),
    "M4A": (".m4a", "AAC · 아이폰/유튜브"),
    "OGG": (".ogg", "Vorbis"),
    "OPUS": (".opus", "작은 용량 · 음성에 좋음"),
}

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0     # Windows 에서 검은 창이 뜨지 않게


# ====================================================================== ffmpeg
def ffmpeg_exe():
    """같이 넣은 ffmpeg (imageio-ffmpeg) → 없으면 시스템 ffmpeg"""
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    return shutil.which("ffmpeg")


def _ff(args, data: bytes | None = None):
    exe = ffmpeg_exe()
    if not exe:
        raise RuntimeError("ffmpeg 를 찾을 수 없습니다")
    r = subprocess.run([exe, "-hide_banner", "-nostdin", "-loglevel", "error", *args],
                       input=data, capture_output=True, creationflags=_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "replace").strip()[-500:])
    return r.stdout


def _probe(path):
    """(샘플레이트, 채널 수) - ffmpeg 출력에서 읽음"""
    exe = ffmpeg_exe()
    r = subprocess.run([exe, "-hide_banner", "-nostdin", "-i", path], capture_output=True, creationflags=_NO_WINDOW)
    import re
    txt = r.stderr.decode("utf-8", "replace")
    m = re.search(r"Audio: [^\n]*?(\d+) Hz, ([^,\n]+)", txt)
    if not m:
        raise RuntimeError("소리가 없는 파일입니다")
    sr = int(m.group(1))
    lay = m.group(2).strip()
    ch = 1 if lay.startswith("mono") else 2 if lay.startswith("stereo") else \
        int(re.match(r"(\d+)", lay).group(1)) if re.match(r"(\d+)", lay) else 2
    tags = {}
    for k, v in re.findall(r"^\s{2,}(title|artist|album|date|genre|comment|track)\s*:\s*(.+)$", txt, re.M | re.I):
        tags.setdefault(k.lower(), v.strip())
    return sr, min(ch, 2), tags


def ffmpeg_filter(data, sr, afilter, out_sr=None):
    """numpy 소리에 ffmpeg 오디오 필터 적용 (속도·음높이·샘플레이트 변환 등)"""
    ch = data.shape[1]
    args = ["-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", "pipe:0"]
    if afilter:
        args += ["-af", afilter]
    args += ["-f", "f32le", "-ar", str(out_sr or sr), "-ac", str(ch), "pipe:1"]
    out = _ff(args, np.ascontiguousarray(data, dtype="<f4").tobytes())
    return np.frombuffer(out, dtype="<f4").reshape(-1, ch).copy()


# ====================================================================== 클립
@dataclass(eq=False)
class Clip:
    data: np.ndarray            # (n, ch) float32
    sr: int
    name: str
    path: str | None = None
    tags: dict = field(default_factory=dict)

    @property
    def n(self):
        return self.data.shape[0]

    @property
    def ch(self):
        return self.data.shape[1]

    @property
    def duration(self):
        return self.n / self.sr


def load(path) -> Clip:
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    tags = {}
    if sf is not None and ext in SF_EXT:
        try:
            data, sr = sf.read(path, dtype="float32", always_2d=True)
            try:
                with sf.SoundFile(path) as f:
                    tags = {k: v for k, v in f.copy_metadata().items() if v}
            except Exception:
                pass
            return Clip(_limit_ch(data), sr, name, path, tags)
        except Exception:
            pass        # 일부 MP3 등은 ffmpeg 로 다시 시도
    sr, ch, ftags = _probe(path)
    tags = tags or ftags
    raw = _ff(["-i", path, "-vn", "-f", "f32le", "-ac", str(ch), "-ar", str(sr), "pipe:1"])
    data = np.frombuffer(raw, dtype="<f4").reshape(-1, ch).copy()
    return Clip(data, sr, name, path, tags)


def _limit_ch(data):
    """5.1 등 다채널은 스테레오로 줄임"""
    if data.shape[1] <= 2:
        return np.ascontiguousarray(data, dtype=np.float32)
    left = data[:, 0::2].mean(axis=1)
    right = data[:, 1::2].mean(axis=1)
    return np.ascontiguousarray(np.stack([left, right], axis=1), dtype=np.float32)


def save(clip: Clip, path, fmt="MP3", bitrate=192, bits=16, sr=None, channels=None, tags=None,
         start=0, end=None):
    """fmt: EXPORT_FORMATS 키. bitrate(kbps): MP3/M4A/OGG/OPUS. bits: WAV/FLAC 16·24·32(실수)."""
    data = clip.data[start:end if end is not None else clip.n]
    out_sr = sr or clip.sr
    if channels == 1 and data.shape[1] == 2:
        data = data.mean(axis=1, keepdims=True)
    elif channels == 2 and data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    if out_sr != clip.sr:
        data = ffmpeg_filter(data, clip.sr, "aresample=resampler=soxr", out_sr) if _has_soxr() else \
            ffmpeg_filter(data, clip.sr, None, out_sr)
    data = np.clip(data, -1.0, 1.0).astype(np.float32)
    tags = {k: v for k, v in (tags or {}).items() if v}
    tmp = path + ".tmp" + os.path.splitext(path)[1]
    try:
        if fmt in ("WAV", "FLAC") and sf is not None:
            sub = {16: "PCM_16", 24: "PCM_24", 32: "FLOAT" if fmt == "WAV" else "PCM_24"}[bits]
            with sf.SoundFile(tmp, "w", out_sr, data.shape[1], subtype=sub, format=fmt) as f:
                for k, v in tags.items():
                    if k in ("title", "artist", "album", "comment", "date", "genre", "tracknumber"):
                        try:
                            setattr(f, k, str(v))
                        except Exception:
                            pass
                f.write(data)
        else:
            codec = {"MP3": ["-c:a", "libmp3lame", "-b:a", f"{bitrate}k"],
                     "M4A": ["-c:a", "aac", "-b:a", f"{bitrate}k", "-movflags", "+faststart"],
                     "OGG": ["-c:a", "libvorbis", "-b:a", f"{bitrate}k"],
                     "OPUS": ["-c:a", "libopus", "-b:a", f"{min(bitrate, 256)}k"],
                     "WAV": ["-c:a", {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_f32le"}[bits]],
                     "FLAC": ["-c:a", "flac"]}[fmt]
            if fmt == "OPUS" and out_sr not in (8000, 12000, 16000, 24000, 48000):
                codec += ["-ar", "48000"]
            meta = []
            for k, v in tags.items():
                meta += ["-metadata", f"{k}={v}"]
            if fmt == "MP3":
                meta += ["-id3v2_version", "3"]
            _ff(["-y", "-f", "f32le", "-ar", str(out_sr), "-ac", str(data.shape[1]), "-i", "pipe:0",
                 *codec, *meta, "-f", {"M4A": "ipod", "OPUS": "opus"}.get(fmt, fmt.lower()), tmp],
                data.astype("<f4").tobytes())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return path


_SOXR = None


def _has_soxr():
    global _SOXR
    if _SOXR is None:
        try:
            out = subprocess.run([ffmpeg_exe(), "-hide_banner", "-buildconf"], capture_output=True,
                                 creationflags=_NO_WINDOW).stdout.decode()
            _SOXR = "--enable-libsoxr" in out
        except Exception:
            _SOXR = False
    return _SOXR


# ====================================================================== 편집 (새 배열을 돌려줌)
def crop(d, a, b):
    """a~b 만 남기기"""
    return d[a:b].copy()


def delete(d, a, b):
    return np.concatenate([d[:a], d[b:]])


def insert(d, pos, part):
    part = match_channels(part, d.shape[1])
    return np.concatenate([d[:pos], part, d[pos:]])


def silence(n, ch):
    return np.zeros((n, ch), dtype=np.float32)


def match_channels(part, ch):
    if part.shape[1] == ch:
        return part
    if ch == 1:
        return part.mean(axis=1, keepdims=True)
    return np.repeat(part[:, :1], ch, axis=1)


def _region(d, a, b, fn):
    out = d.copy()
    out[a:b] = fn(d[a:b])
    return out


def gain(d, a, b, db):
    k = np.float32(10 ** (db / 20))
    return _region(d, a, b, lambda x: x * k)


def fade(d, a, b, kind="in", curve="smooth"):
    n = b - a
    if n <= 1:
        return d.copy()
    t = np.linspace(0, 1, n, dtype=np.float32)
    if curve == "smooth":
        t = np.sin(t * np.pi / 2) ** 2           # 부드러운 S 곡선
    elif curve == "log":
        t = t ** 2
    env = t if kind == "in" else t[::-1]
    return _region(d, a, b, lambda x: x * env[:, None])


def peak_db(x):
    p = float(np.max(np.abs(x))) if x.size else 0.0
    return 20 * np.log10(p) if p > 0 else -120.0


def rms_db(x):
    """음량(RMS). 아주 조용한 부분(-60dB 미만)은 빼고 계산 (노래 사이 무음 영향 줄임)"""
    if not x.size:
        return -120.0
    mono = x.mean(axis=1)
    blk = 2048
    n = len(mono) // blk
    if n >= 4:
        r = np.sqrt(np.mean(mono[:n * blk].reshape(n, blk) ** 2, axis=1))
        r = r[r > 10 ** (-60 / 20)]
        if r.size:
            return 20 * np.log10(np.sqrt(np.mean(r ** 2)))
    v = float(np.sqrt(np.mean(mono ** 2)))
    return 20 * np.log10(v) if v > 0 else -120.0


def normalize(d, a, b, target_db=-1.0):
    """가장 큰 소리가 target_db(dBFS) 가 되게"""
    p = peak_db(d[a:b])
    return gain(d, a, b, target_db - p) if p > -120 else d.copy()


def loudness(d, a, b, target_db=-16.0, ceiling_db=-1.0):
    """평균 음량을 target_db 로 맞추되 최대치는 ceiling_db 를 넘지 않게 (여러 곡 음량 맞추기)"""
    x = d[a:b]
    g = target_db - rms_db(x)
    g = min(g, ceiling_db - peak_db(x))
    return gain(d, a, b, g)


def trim_silence(d, sr, threshold_db=-50.0, keep_ms=100):
    """앞뒤 무음 자르기 → (새 배열, 앞에서 자른 샘플 수)"""
    th = 10 ** (threshold_db / 20)
    loud = np.nonzero(np.max(np.abs(d), axis=1) > th)[0]
    if not loud.size:
        return d[:0].copy(), 0
    keep = int(sr * keep_ms / 1000)
    a = max(0, loud[0] - keep)
    b = min(len(d), loud[-1] + keep + 1)
    return d[a:b].copy(), a


def silent_runs(d, sr, threshold_db=-45.0, min_ms=700):
    """무음 구간 목록 [(시작, 끝)] (샘플)"""
    th = 10 ** (threshold_db / 20)
    blk = max(1, sr // 100)                       # 10ms 단위
    n = len(d) // blk
    if n == 0:
        return []
    env = np.max(np.abs(d[:n * blk]).reshape(n, blk, -1), axis=(1, 2))
    quiet = env < th
    runs, start = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and start is None:
            start = i
        elif not q and start is not None:
            if (i - start) * blk >= sr * min_ms / 1000:
                runs.append((start * blk, i * blk))
            start = None
    return runs


def shorten_silence(d, sr, threshold_db=-45.0, min_ms=700, keep_ms=300):
    """중간의 긴 무음을 keep_ms 로 줄이기 (강의·녹음 정리)"""
    keep = int(sr * keep_ms / 1000)
    parts, pos = [], 0
    for a, b in silent_runs(d, sr, threshold_db, min_ms):
        parts.append(d[pos:a + keep // 2])
        pos = max(a + keep // 2, b - keep // 2)
    parts.append(d[pos:])
    return np.concatenate(parts) if parts else d.copy()


def tempo(d, sr, ratio):
    """속도만 바꾸기 (음높이 유지). ratio 1.25 = 25% 빠르게"""
    filters = []
    r = ratio
    while r > 2.0:
        filters.append("atempo=2.0")
        r /= 2.0
    while r < 0.5:
        filters.append("atempo=0.5")
        r /= 0.5
    filters.append(f"atempo={r:.6f}")
    return ffmpeg_filter(d, sr, ",".join(filters))


def pitch(d, sr, semitones):
    """음높이만 바꾸기 (길이 유지)"""
    k = 2 ** (semitones / 12)
    t = 1 / k
    chain = [f"asetrate={sr * k:.3f}", f"aresample={sr}"]
    while t > 2.0:
        chain.append("atempo=2.0")
        t /= 2.0
    while t < 0.5:
        chain.append("atempo=0.5")
        t /= 0.5
    chain.append(f"atempo={t:.6f}")
    return ffmpeg_filter(d, sr, ",".join(chain))


def speed(d, sr, ratio):
    """테이프처럼 속도+음높이 함께 (ratio 2 = 두 배 빠르고 한 옥타브 높게)"""
    return ffmpeg_filter(d, sr, f"asetrate={sr * ratio:.3f},aresample={sr}")


def to_mono(d):
    return d.mean(axis=1, keepdims=True).astype(np.float32)


def to_stereo(d):
    return np.repeat(d[:, :1], 2, axis=1) if d.shape[1] == 1 else d.copy()


def swap_channels(d):
    return d[:, ::-1].copy() if d.shape[1] == 2 else d.copy()


def reverse(d, a, b):
    return _region(d, a, b, lambda x: x[::-1])


def invert(d, a, b):
    return _region(d, a, b, lambda x: -x)


# ====================================================================== 합치기 / 나누기
def resample(d, sr, out_sr):
    if sr == out_sr:
        return d
    return ffmpeg_filter(d, sr, "aresample=resampler=soxr" if _has_soxr() else None, out_sr)


def merge(clips, crossfade_ms=0, gap_ms=0, sr=None, ch=None, progress=None):
    """여러 클립 이어 붙이기. 샘플레이트·채널은 가장 높은 것에 맞춤"""
    if not clips:
        raise ValueError("합칠 파일이 없습니다")
    sr = sr or max(c.sr for c in clips)
    ch = ch or max(c.ch for c in clips)
    parts = []
    for i, c in enumerate(clips):
        parts.append(match_channels(resample(c.data, c.sr, sr), ch))
        if progress:
            progress(i + 1, len(clips))
    xf = int(sr * crossfade_ms / 1000)
    gap = silence(int(sr * gap_ms / 1000), ch)
    out = parts[0]
    for p in parts[1:]:
        if xf > 0 and gap.shape[0] == 0:
            n = min(xf, len(out), len(p))
            t = np.linspace(0, 1, n, dtype=np.float32)[:, None]
            mixed = out[-n:] * np.cos(t * np.pi / 2) + p[:n] * np.sin(t * np.pi / 2)   # 같은 음량 크로스페이드
            out = np.concatenate([out[:-n] if n else out, mixed, p[n:]])
        else:
            out = np.concatenate([out, gap, p])
    return out.astype(np.float32), sr


def split_points_silence(d, sr, threshold_db=-45.0, min_ms=1500, min_len_s=5):
    """무음 기준 나눌 위치 (무음 가운데)"""
    pts, last = [], 0
    for a, b in silent_runs(d, sr, threshold_db, min_ms):
        mid = (a + b) // 2
        if mid - last >= sr * min_len_s and len(d) - mid >= sr * min_len_s:
            pts.append(mid)
            last = mid
    return pts


def split_points_every(n, sr, seconds):
    step = int(sr * seconds)
    return list(range(step, n, step)) if step > 0 else []


def fmt_time(sec, ms=True):
    sec = max(0.0, sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if ms:
        return f"{int(h)}:{int(m):02d}:{s:06.3f}" if h else f"{int(m):02d}:{s:06.3f}"
    return f"{int(h)}:{int(m):02d}:{int(s):02d}" if h else f"{int(m):02d}:{int(s):02d}"


def parse_time(text):
    """'1:23.5' / '83.5' / '1:02:03' → 초"""
    text = text.strip().replace(",", ".")
    parts = text.split(":")
    v = 0.0
    for p in parts:
        v = v * 60 + float(p or 0)
    return v
