"""纯净播放器入口。"""
from __future__ import annotations

import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    ROOT = Path(__file__).resolve().parent
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


def _silence_console() -> None:
    """用 pythonw / 无控制台 exe 启动时 stdout 是 None，print 会炸，这里兜住。"""
    if sys.stdout is None:
        class _Null:
            def write(self, *_args, **_kwargs) -> int:
                return 0

            def flush(self) -> None:
                pass

        sys.stdout = _Null()   # type: ignore[assignment]
    if sys.stderr is None:
        sys.stderr = sys.stdout  # type: ignore[assignment]


_silence_console()


def _redirect_log(argv: list[str]) -> None:
    """支持 `--log-to=路径`：把输出写进文件，方便无控制台的 exe 自检。"""
    for item in argv:
        if item.startswith("--log-to="):
            path = item.split("=", 1)[1].strip()
            if not path:
                continue
            try:
                handle = open(path, "w", encoding="utf-8", buffering=1)
            except OSError:
                continue
            sys.stdout = handle
            sys.stderr = handle


def _dark_title_bar(window) -> None:
    """让 Windows 标题栏跟随深色主题（系统不支持时静默跳过）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        hwnd = int(window.winId())
        value = ctypes.c_int(1)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE：20 是新版编号，19 是旧版
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication

    from app.ui.main_window import MainWindow
    from app.ui.theme import QSS

    _redirect_log(sys.argv)

    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontCreateNativeWidgetSiblings, True)
    app = QApplication(sys.argv)
    app.setApplicationName("纯净播放器")

    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#0d0f13"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#e6ebf2"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#12151b"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#e6ebf2"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#161a21"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e6ebf2"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#2a3444"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1a1f28"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#d7e2f0"))
    app.setPalette(palette)
    app.setStyleSheet(QSS)

    window = MainWindow()
    window.show()
    _dark_title_bar(window)

    if "--selftest" in sys.argv:
        return _selftest(window)

    for item in sys.argv[1:]:
        if item.startswith("--grab-to="):
            return _grab(window, item.split("=", 1)[1].strip())

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:
        window.add_paths(args)
    return app.exec()


def _grab(window, target: str) -> int:
    """把窗口自身内容渲染成 PNG（不受其它窗口遮挡），用于打包后的界面验证。"""
    from pathlib import Path as _P

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    for item in sys.argv[1:]:
        if not item.startswith("--") and _P(item).exists():
            window.add_paths([item])
            break

    def shoot():
        pixmap = window.grab()
        _P(target).parent.mkdir(parents=True, exist_ok=True)
        ok = pixmap.save(target)
        print(f"[grab] {target} -> {ok} ({pixmap.width()}x{pixmap.height()})")
        window.close()
        QApplication.instance().quit()

    QTimer.singleShot(2500, shoot)
    return QApplication.instance().exec()


def _selftest(window) -> int:
    """无人工干预的自检：加载样本、检查歌词与封面，然后退出。"""
    from pathlib import Path as _P

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    sample = None
    for item in sys.argv[1:]:
        if not item.startswith("--") and _P(item).is_dir():
            sample = _P(item).resolve()
            break
    if sample is None:
        for base in (_P(__file__).resolve().parent, _P(sys.executable).resolve().parent):
            if (base / "music_test").is_dir():
                sample = base / "music_test"
                break
    if sample is None:
        print("[!!] 缺少 music_test 样本目录")
        return 1

    window.add_paths([str(sample)])

    state = {"step": 0}

    def check():
        state["step"] += 1
        if state["step"] == 5:
            ok = True
            if not window._tracks:
                ok = False
                print("[!!] 没有加载到任何曲目")
            for track in window._tracks:
                print(
                    f"[{'OK' if not track.error else '!!'}] {track.path.name} "
                    f"actual={track.actual} claimed={track.claimed} "
                    f"cover={'yes' if track.cover else 'no'} "
                    f"lyrics={'yes' if track.lyrics else 'no'} "
                    f"mismatch={track.mismatch or '-'} "
                    f"err={track.error or '-'}"
                )
                if track.error:
                    ok = False
            if window._tracks and not window._tracks[0].cover:
                ok = False
                print("[!!] 第一首没有封面")

            player = window._player
            pos, dur = player.position(), player.duration()
            print(f"[播放] state={player.playbackState().name} pos={pos} dur={dur}")
            if dur <= 0 or pos <= 0:
                ok = False
                print("[!!] 播放没有推进（duration/position 为 0）")

            print("\n== 自检结束 ==", "全部通过" if ok else "存在失败项")
            window.close()
            QApplication.instance().quit()
            return

        if state["step"] == 2 and window._tracks:
            window.play_track(window._tracks[0])

        QTimer.singleShot(600, check)

    QTimer.singleShot(300, check)
    return QApplication.instance().exec()


if __name__ == "__main__":
    raise SystemExit(main())
