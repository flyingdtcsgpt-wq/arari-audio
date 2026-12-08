# PyInstaller 설정 (Windows)   pyinstaller arariaudio.spec --noconfirm
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

datas = [("assets", "assets")] + collect_data_files("imageio_ffmpeg") + collect_data_files("soundfile") \
    + collect_data_files("sounddevice")
binaries = collect_dynamic_libs("soundfile") + collect_dynamic_libs("sounddevice")
excludes = ["tkinter", "matplotlib", "scipy", "pandas", "PIL", "IPython", "pytest",
            "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf",
            "PySide6.QtMultimedia", "PySide6.Qt3DCore"]
a = Analysis(["arariaudio.py"], pathex=["."], binaries=binaries, datas=datas,
             hiddenimports=["audio.selftest", "_soundfile_data", "_sounddevice_data"], excludes=excludes)
_DROP = ("Qt/translations", "Qt\\translations", "QtWebEngine", "Qt6Pdf", "Qt6Quick", "Qt6Qml")
a.datas = [d for d in a.datas if not any(x in d[0] for x in _DROP)]
a.binaries = [b for b in a.binaries if not any(x in b[0] for x in _DROP)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ArariAudio", console=False,
          icon="assets/icon.ico", upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ArariAudio", upx=False)
