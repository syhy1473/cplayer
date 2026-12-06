"""主窗口：播放列表 + 封面 + 进度条 + 歌词。"""
from __future__ import annotations

import random
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .. import lyrics as lrc
from ..library import LibraryLoader
from ..media import TrackInfo
from .playlist import TrackDelegate, make_item
from .slider import SeekSlider
from .widgets import CoverView, LyricsView


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("纯净播放器")
        self.setMinimumSize(880, 560)
        self.resize(1120, 700)
        self.setAcceptDrops(True)

        self._loader = LibraryLoader(self)
        self._loader.track_ready.connect(self._on_track_ready)

        self._tracks: list[TrackInfo] = []
        self._items: dict[str, object] = {}
        self._current: Optional[TrackInfo] = None
        self._lyrics = lrc.Lyrics()
        self._seeking = False
        self._pending_seek = -1
        self._user_paused = False

        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._audio.setVolume(0.8)
        self._player.setAudioOutput(self._audio)
        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(self._on_state)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_error)

        self._build_ui()
        self._install_shortcuts()

        self._tick = QTimer(self)
        self._tick.setInterval(200)
        self._tick.timeout.connect(self._sync_lyrics)
        self._tick.start()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_sidebar())
        outer.addWidget(self._build_center(), 1)
        outer.addWidget(self._build_lyrics_pane())

    def _build_sidebar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("SideBar")
        bar.setMinimumWidth(196)
        bar.setMaximumWidth(300)
        bar.setFixedWidth(268)
        self.side_bar = bar

        layout = QVBoxLayout(bar)
        layout.setContentsMargins(12, 16, 12, 12)
        layout.setSpacing(8)

        title = QLabel("播放列表")
        title.setObjectName("SideTitle")
        layout.addWidget(title)

        self.list = QListWidget()
        self.list.setObjectName("Playlist")
        self.list.setItemDelegate(TrackDelegate(self.list))
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemDoubleClicked.connect(self._on_item_activated)
        self.list.setAcceptDrops(False)
        self.list.viewport().setAcceptDrops(False)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_list_menu)
        layout.addWidget(self.list, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        add_folder = QPushButton("添加文件夹")
        add_folder.setObjectName("Flat")
        add_folder.clicked.connect(self._choose_folder)
        add_files = QPushButton("添加文件")
        add_files.setObjectName("Flat")
        add_files.clicked.connect(self._choose_files)
        row.addWidget(add_folder, 1)
        row.addWidget(add_files, 1)
        layout.addLayout(row)

        self.hint = QLabel("把音乐文件或文件夹拖进窗口")
        self.hint.setObjectName("Time")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.hint)

        return bar

    def _build_center(self) -> QWidget:
        pane = QWidget()
        self.center_pane = pane
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(36, 28, 30, 22)
        layout.setSpacing(0)

        cover_row = QHBoxLayout()
        cover_row.addStretch(1)
        self.cover = CoverView()
        self.cover.setMinimumSize(168, 168)
        self.cover.setMaximumSize(340, 340)
        cover_row.addWidget(self.cover)
        cover_row.addStretch(1)
        layout.addStretch(1)
        layout.addLayout(cover_row)
        layout.addSpacing(22)

        self.title_label = QLabel("未选择歌曲")
        self.title_label.setObjectName("Title")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)

        layout.addSpacing(4)

        self.sub_label = QLabel("拖入文件即可开始")
        self.sub_label.setObjectName("SubTitle")
        self.sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.sub_label)

        layout.addSpacing(20)

        # 进度条
        progress_row = QHBoxLayout()
        progress_row.setSpacing(10)
        self.time_now = QLabel("0:00")
        self.time_now.setObjectName("Time")
        self.time_now.setFixedWidth(38)
        self.time_now.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        progress_row.addWidget(self.time_now)

        self.progress = SeekSlider()
        self.progress.setObjectName("Progress")
        self.progress.setRange(0, 0)
        self.progress.setSingleStep(1000)
        self.progress.setPageStep(5000)
        self.progress.sliderPressed.connect(self._on_slider_pressed)
        self.progress.sliderReleased.connect(self._on_slider_released)
        self.progress.valueChanged.connect(self._on_slider_value)
        progress_row.addWidget(self.progress, 1)

        self.time_total = QLabel("0:00")
        self.time_total.setObjectName("Time")
        self.time_total.setFixedWidth(38)
        progress_row.addWidget(self.time_total)
        layout.addLayout(progress_row)

        layout.addSpacing(12)

        # 控制按钮
        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addStretch(1)

        self.btn_prev = QPushButton("\u23ee")
        self.btn_prev.setObjectName("Round")
        self.btn_prev.setFixedSize(36, 36)
        self.btn_prev.setToolTip("上一首 (Ctrl+←)")
        self.btn_prev.clicked.connect(self.previous)
        controls.addWidget(self.btn_prev)

        self.btn_play = QPushButton("\u25b6")
        self.btn_play.setObjectName("PlayButton")
        self.btn_play.setFixedSize(52, 52)
        self.btn_play.setToolTip("播放 / 暂停 (空格)")
        self.btn_play.clicked.connect(self.toggle_play)
        controls.addWidget(self.btn_play)

        self.btn_next = QPushButton("\u23ed")
        self.btn_next.setObjectName("Round")
        self.btn_next.setFixedSize(36, 36)
        self.btn_next.setToolTip("下一首 (Ctrl+→)")
        self.btn_next.clicked.connect(self.next_track)
        controls.addWidget(self.btn_next)

        controls.addStretch(1)
        layout.addLayout(controls)

        layout.addSpacing(14)

        vol_row = QHBoxLayout()
        vol_row.setSpacing(8)
        vol_row.addStretch(1)
        vol_label = QLabel("\u266a")
        vol_label.setObjectName("Time")
        vol_row.addWidget(vol_label)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setObjectName("Volume")
        self.volume.setFixedWidth(110)
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.valueChanged.connect(self._on_volume)
        vol_row.addWidget(self.volume)
        vol_row.addStretch(1)
        layout.addLayout(vol_row)

        layout.addStretch(1)
        return pane

    def _build_lyrics_pane(self) -> QWidget:
        holder = QWidget()
        holder.setObjectName("LyricsPane")
        holder.setMinimumWidth(250)
        holder.setMaximumWidth(420)
        holder.setFixedWidth(360)
        self.lyrics_pane = holder

        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 22, 6, 14)
        layout.setSpacing(6)

        head = QLabel("歌词")
        head.setObjectName("SideTitle")
        head.setContentsMargins(20, 0, 0, 4)
        layout.addWidget(head)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("Lyrics")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.verticalScrollBar().setSingleStep(18)

        self.lyrics_view = LyricsView()
        self.scroll.setWidget(self.lyrics_view)
        layout.addWidget(self.scroll, 1)

        self.source_label = QLabel("")
        self.source_label.setObjectName("Time")
        self.source_label.setContentsMargins(20, 4, 0, 0)
        layout.addWidget(self.source_label)

        return holder

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, self.toggle_play)
        QShortcut(QKeySequence("Ctrl+Left"), self, self.previous)
        QShortcut(QKeySequence("Ctrl+Right"), self, self.next_track)
        QShortcut(QKeySequence("Ctrl+O"), self, self._choose_files)
        QShortcut(QKeySequence("Ctrl+Shift+O"), self, self._choose_folder)
        QShortcut(QKeySequence("Up"), self, lambda: self._nudge_volume(+5))
        QShortcut(QKeySequence("Down"), self, lambda: self._nudge_volume(-5))

    # ------------------------------------------------------------- 文件操作

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择音乐文件夹")
        if folder:
            self.add_paths([folder])

    def _choose_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择音乐文件",
            "",
            "音频文件 (*.mp3 *.flac *.m4a *.ogg *.wav *.aac *.opus);;所有文件 (*.*)",
        )
        if files:
            self.add_paths(files)

    def add_paths(self, paths) -> None:
        files = self._loader.add_paths(paths)
        if not files:
            self.hint.setText("没有找到可播放的音频文件")
            return
        self.hint.setText(f"正在读取 {len(files)} 个文件…")

    def _on_track_ready(self, info: TrackInfo) -> None:
        key = str(info.path).lower()
        if key in self._items:
            return
        self._tracks.append(info)
        item = make_item(info)
        self._items[key] = item
        self.list.addItem(item)

        if self._current is None:
            # 第一个加入的曲目直接开始播放
            self.list.setCurrentItem(item)
            if not info.error:
                self.play_track(info)

        if all(not t.error for t in self._tracks):
            self.hint.setText(f"共 {len(self._tracks)} 首 · 双击播放")

    # --------------------------------------------------------------- 播放

    def play_track(self, info: TrackInfo) -> None:
        if info.error:
            self.sub_label.setText(info.error)
            return

        self._current = info
        self._user_paused = False
        self.title_label.setText(info.display_title)
        album = info.display_album
        artist = info.display_artist
        self.sub_label.setText(f"{artist} — {album}" if album else artist)
        self.sub_label.setToolTip(info.mismatch)

        self.cover.set_cover(info.cover)

        self._lyrics = lrc.parse(info.lyrics)
        self.lyrics_view.set_lyrics(self._lyrics.texts(), self._lyrics.is_synced)
        self.lyrics_view.reset()
        if self._lyrics.is_synced:
            self.source_label.setText(f"歌词来源：{info.lyrics_source or '内嵌'}")
        elif info.lyrics.strip():
            self.source_label.setText(f"歌词来源：{info.lyrics_source or '内嵌'}（无时间轴）")
        else:
            self.source_label.setText("未找到歌词")

        item = self._items.get(str(info.path).lower())
        if item is not None and self.list.currentItem() is not item:
            self.list.blockSignals(True)
            self.list.setCurrentItem(item)
            self.list.blockSignals(False)
        if item is not None:
            self.list.scrollToItem(item)

        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(str(info.path)))
        self._player.play()
        self._update_play_button()

    def toggle_play(self) -> None:
        if self._current is None:
            item = self.list.currentItem()
            if item is not None:
                self._start_item(item)
            elif self.list.count():
                self._start_item(self.list.item(0))
            else:
                self._choose_files()
            return

        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._user_paused = True
            self._player.pause()
        else:
            self._user_paused = False
            self._player.play()
        self._update_play_button()

    def _start_item(self, item) -> None:
        info = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(info, TrackInfo):
            self.play_track(info)

    def previous(self) -> None:
        if not self._tracks:
            return
        if self._player.position() > 3000 and self._current is not None:
            self._player.setPosition(0)
            return
        index = self._index_of(self._current)
        if index <= 0:
            index = len(self._tracks) - 1
        else:
            index -= 1
        self.play_track(self._tracks[index])

    def next_track(self) -> None:
        if not self._tracks:
            return
        index = self._index_of(self._current)
        index = 0 if index < 0 else (index + 1) % len(self._tracks)
        self.play_track(self._tracks[index])

    def _index_of(self, info: Optional[TrackInfo]) -> int:
        if info is None:
            return -1
        key = str(info.path).lower()
        for i, track in enumerate(self._tracks):
            if str(track.path).lower() == key:
                return i
        return -1

    def _nudge_volume(self, delta: int) -> None:
        self.volume.setValue(max(0, min(100, self.volume.value() + delta)))

    # --------------------------------------------------------------- 事件

    def _on_item_activated(self, item) -> None:
        self._start_item(item)

    def _on_position(self, position: int) -> None:
        if self._seeking:
            return
        self.progress.blockSignals(True)
        self.progress.setValue(position)
        self.progress.blockSignals(False)
        self.time_now.setText(lrc.format_time(position))

    def _on_duration(self, duration: int) -> None:
        self.progress.setRange(0, max(0, duration))
        self.time_total.setText(lrc.format_time(duration))

    def _on_state(self, state) -> None:
        self._update_play_button()

    def _on_media_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia and not self._user_paused:
            self.next_track()

    def _on_error(self, error, message: str) -> None:
        if error != QMediaPlayer.Error.NoError:
            self.sub_label.setText(f"播放出错：{message or '格式不支持'}")

    def _on_slider_pressed(self) -> None:
        self._seeking = True

    def _on_slider_value(self, value: int) -> None:
        if self._seeking:
            self.time_now.setText(lrc.format_time(value))

    def _on_slider_released(self) -> None:
        self._seeking = False
        self._player.setPosition(self.progress.value())

    def _on_volume(self, value: int) -> None:
        self._audio.setVolume(value / 100.0)

    def _update_play_button(self) -> None:
        playing = self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText("\u23f8" if playing else "\u25b6")

    def _sync_lyrics(self) -> None:
        if not self._lyrics.is_synced or self._current is None:
            return
        if self._player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            return
        index = self._lyrics.index_at(self._player.position())
        if index >= 0:
            self.lyrics_view.set_active_index(index)

    def _on_list_menu(self, pos) -> None:
        item = self.list.itemAt(pos)
        if item is None:
            return
        info = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(info, TrackInfo):
            return
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.addAction("播放", lambda: self.play_track(info))
        menu.addAction("从列表移除", lambda: self._remove_item(item))
        menu.addSeparator()
        menu.addAction("在资源管理器中显示", lambda: self._reveal(info.path))
        menu.exec(self.list.mapToGlobal(pos))

    def _remove_item(self, item) -> None:
        info = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(info, TrackInfo):
            return
        if self._current is info:
            self._player.stop()
            self._current = None
            self.title_label.setText("未选择歌曲")
            self.sub_label.setText("")
            self.cover.set_cover(None)
            self.lyrics_view.show_message("没有歌词")
            self.source_label.setText("")
            self.progress.setRange(0, 0)
            self.time_now.setText("0:00")
            self.time_total.setText("0:00")
            self._lyrics = lrc.Lyrics()
        self._tracks = [t for t in self._tracks if t is not info]
        self._items.pop(str(info.path).lower(), None)
        self.list.takeItem(self.list.row(item))
        self.hint.setText(f"共 {len(self._tracks)} 首 · 双击播放")

    @staticmethod
    def _reveal(path: Path) -> None:
        import subprocess

        subprocess.Popen(["explorer", "/select,", str(path)])

    # --------------------------------------------------------------- 拖拽

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = []
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if local:
                paths.append(local)
        if paths:
            self.add_paths(paths)
            event.acceptProposedAction()

    # --------------------------------------------------------------- 其他

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_columns()
        self._fit_cover()
        if hasattr(self, "lyrics_view"):
            QTimer.singleShot(0, self.lyrics_view.relayout)

    def _fit_columns(self) -> None:
        """窗口变窄时收一收两侧栏，让中间和歌词都不至于太挤。"""
        if not hasattr(self, "side_bar") or not hasattr(self, "lyrics_pane"):
            return
        total = self.width()
        side = max(196, min(300, int(total * 0.24)))
        lyr = max(250, min(420, int(total * 0.32)))
        self.side_bar.setFixedWidth(side)
        self.lyrics_pane.setFixedWidth(lyr)

    def _fit_cover(self) -> None:
        """封面随窗口大小缩放，保持一个舒服的比例。"""
        if not hasattr(self, "center_pane"):
            return
        width = self.center_pane.width()
        height = self.center_pane.height()
        side = int(min(width * 0.58, height * 0.56))
        side = max(168, min(340, side))
        self.cover.setFixedSize(side, side)

    def closeEvent(self, event) -> None:
        self._tick.stop()
        self._player.stop()
        self._loader.shutdown()
        super().closeEvent(event)
