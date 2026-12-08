"""아라리 오디오 - 음원 자르기·조절·합치기 (Windows)

  python arariaudio.py [음원 파일 ...]
  python arariaudio.py --selftest 보고서.txt      빌드 검사용
"""
import os
import sys


def resource(*p):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", *p)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-psn_")]
    if args and args[0] == "--selftest":
        from audio.selftest import run
        sys.exit(run(args[1] if len(args) > 1 else "selftest.txt"))
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFont, QFontDatabase, QIcon
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName("ArariAudio")
    app.setOrganizationName("ArariAudio")
    fid = QFontDatabase.addApplicationFont(resource("fonts", "Pretendard-Regular.otf"))
    QFontDatabase.addApplicationFont(resource("fonts", "Pretendard-Bold.otf"))
    fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
    if fams:
        f = QFont(fams[0])
        f.setPointSizeF(app.font().pointSizeF())
        app.setFont(f)
    if os.path.exists(resource("icon.png")):
        app.setWindowIcon(QIcon(resource("icon.png")))
    # 창 하나만: 탐색기에서 여러 파일을 우클릭으로 열면 이미 열린 창으로 모음 (합치기 편하게)
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    key = "ArariAudio-" + (os.environ.get("USERNAME") or os.environ.get("USER") or "user")
    paths = [os.path.abspath(a) for a in args]
    for _ in range(8):
        sock = QLocalSocket()
        sock.connectToServer(key)
        if sock.waitForConnected(150):
            sock.write("\n".join(paths).encode("utf-8") + b"\n")
            sock.flush()
            sock.waitForBytesWritten(1000)
            sock.disconnectFromServer()
            return
        server = QLocalServer()
        if server.listen(key):
            break
        QLocalServer.removeServer(key) if sock.error() == QLocalSocket.ConnectionRefusedError else None
        server = None
    from audio.ui import MainWindow
    w = MainWindow()
    w.show()
    pending = []
    flush = QTimer(singleShot=True, interval=250)      # 여러 파일이 동시에 들어오면 한 번에 열기

    def flush_now():
        files, pending[:] = list(pending), []
        if files:
            w.open_files(files)
            w.raise_()
            w.activateWindow()
    flush.timeout.connect(flush_now)

    def incoming():
        c = server.nextPendingConnection()

        def read():
            for line in bytes(c.readAll()).decode("utf-8", "replace").splitlines():
                if line.strip():
                    pending.append(line.strip())
            flush.start()
        c.readyRead.connect(read)
    if server is not None:
        server.newConnection.connect(incoming)
    if paths:
        pending.extend(paths)
        flush.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
