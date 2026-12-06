"""后台读取文件信息，避免大文件夹卡住界面。"""
from __future__ import annotations

import queue
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .media import TrackInfo, read_track, scan_paths


class LibraryLoader(QObject):
    """后台线程逐个把文件读成 TrackInfo，通过信号交回主线程。"""

    track_ready = Signal(object)   # TrackInfo

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue: "queue.Queue[str]" = queue.Queue()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def add_paths(self, paths) -> list[Path]:
        """展开文件夹并把文件排队，返回本次入队的文件路径。"""
        files = scan_paths(paths)
        for path in files:
            self._queue.put(str(path))
        return files

    def shutdown(self) -> None:
        self._stop.set()
        self._queue.put("")
        # 最多等半秒让后台线程收尾，避免退出时还挂着一个线程
        self._thread.join(timeout=0.5)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                raw = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            if not raw or self._stop.is_set():
                break
            self.track_ready.emit(read_track(Path(raw)))
