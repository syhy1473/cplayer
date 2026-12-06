"""界面样式表。"""
from __future__ import annotations

QSS = """
* {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    outline: none;
}

QWidget#Root {
    background: #0d0f13;
    color: #e6ebf2;
}

QLabel {
    color: #e6ebf2;
    background: transparent;
}

/* ---------- 左侧播放列表 ---------- */

QWidget#SideBar {
    background: #12151b;
    border-right: 1px solid #1e232c;
}

QLabel#SideTitle {
    color: #7b8798;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 2px;
}

QListWidget#Playlist {
    background: transparent;
    border: none;
    padding: 4px 6px;
}
QListWidget#Playlist::item {
    border-radius: 8px;
    padding: 0px;
    margin: 2px 0px;
}
QListWidget#Playlist::item:hover {
    background: #1a1f28;
}
QListWidget#Playlist::item:selected {
    background: #1e2531;
}

QPushButton#Flat {
    background: transparent;
    border: 1px solid #242a35;
    border-radius: 7px;
    color: #97a3b4;
    padding: 6px 12px;
    font-size: 12px;
}
QPushButton#Flat:hover {
    border-color: #3a4453;
    color: #d7e2f0;
}

/* ---------- 中间：封面 ---------- */

QLabel#Title {
    color: #f2f6fb;
    font-size: 21px;
    font-weight: 600;
}
QLabel#SubTitle {
    color: #8d9aab;
    font-size: 13px;
}
QLabel#Time {
    color: #6f7c8d;
    font-size: 11px;
}

/* ---------- 进度条 ---------- */

QSlider#Progress::groove:horizontal {
    height: 4px;
    background: #262c37;
    border-radius: 2px;
}
QSlider#Progress::sub-page:horizontal {
    background: #e8eef7;
    border-radius: 2px;
}
QSlider#Progress::add-page:horizontal {
    background: #262c37;
    border-radius: 2px;
}
QSlider#Progress::handle:horizontal {
    width: 11px;
    height: 11px;
    margin: -4px 0;
    border-radius: 5px;
    background: #ffffff;
}
QSlider#Progress::handle:horizontal:hover {
    background: #ffffff;
    width: 13px;
    height: 13px;
    margin: -5px 0;
    border-radius: 6px;
}

QSlider#Volume::groove:horizontal {
    height: 3px;
    background: #262c37;
    border-radius: 2px;
}
QSlider#Volume::sub-page:horizontal {
    background: #5b6879;
    border-radius: 2px;
}
QSlider#Volume::handle:horizontal {
    width: 9px;
    height: 9px;
    margin: -3px 0;
    border-radius: 4px;
    background: #c9d4e2;
}

/* ---------- 按钮 ---------- */

QPushButton#PlayButton {
    background: #f2f6fb;
    color: #0d0f13;
    border: none;
    border-radius: 26px;
    font-size: 19px;
    font-weight: 700;
}
QPushButton#PlayButton:hover {
    background: #ffffff;
}

QPushButton#Round {
    background: transparent;
    border: none;
    color: #93a0b1;
    border-radius: 18px;
    font-size: 16px;
}
QPushButton#Round:hover {
    color: #ffffff;
    background: #1c222c;
}

/* ---------- 右侧歌词 ---------- */

QWidget#LyricsPane {
    background: #13161c;
    border-left: 1px solid #1e232c;
}

QScrollArea#Lyrics {
    background: transparent;
    border: none;
}
QScrollArea#Lyrics QWidget#LyricHost {
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 4px 0;
}
QScrollBar::handle:vertical {
    background: #2b3340;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #3a4453;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}

QLabel#LyricLine {
    color: #59657a;
    font-size: 14px;
    padding: 6px 10px;
}
QLabel#LyricLine[active="true"] {
    color: #ffffff;
    font-size: 17px;
    font-weight: 700;
    padding: 7px 10px;
}
QLabel#LyricTip {
    color: #45505f;
    font-size: 13px;
}

QToolTip {
    background: #1a1f28;
    color: #d7e2f0;
    border: 1px solid #2b3340;
    padding: 5px 8px;
}
"""
