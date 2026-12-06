"""读取音频文件的真实格式、标签、封面与歌词。

只信任文件内容，不信任扩展名 —— 网上大量文件把 MP3 改名成 .flac。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import mutagen
from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.mp3 import MP3

# 可以加入播放列表的扩展名
AUDIO_SUFFIXES = {".mp3", ".flac", ".m4a", ".ogg", ".wav", ".aac", ".opus"}

# 同目录封面的常见文件名（小写）
COVER_NAMES = (
    "cover.jpg", "cover.jpeg", "cover.png",
    "folder.jpg", "folder.jpeg", "folder.png",
    "front.jpg", "front.jpeg", "front.png",
    "album.jpg", "albumart.jpg", "albumart.png",
    "artwork.jpg", "artwork.png",
)

LABELS = {
    "mp3": "MP3",
    "flac": "FLAC",
    "m4a": "M4A",
    "ogg": "OGG",
    "wav": "WAV",
}


def _skip_id3v2(handle) -> int:
    """跳过文件开头的 ID3v2 标签，返回其后的偏移；没有则返回 0。"""
    handle.seek(0)
    head = handle.read(10)
    if len(head) < 10 or head[:3] != b"ID3":
        return 0
    size = (
        ((head[6] & 0x7F) << 21)
        | ((head[7] & 0x7F) << 14)
        | ((head[8] & 0x7F) << 7)
        | (head[9] & 0x7F)
    )
    footer = 10 if head[5] & 0x10 else 0
    return 10 + size + footer


def detect_format(path) -> str:
    """按文件头判断真实音频格式，识别不出返回空串。"""
    try:
        with Path(path).open("rb") as handle:
            offset = _skip_id3v2(handle)
            handle.seek(offset)
            head = handle.read(16)
    except OSError:
        return ""

    if head[:4] == b"fLaC":
        return "flac"
    if len(head) >= 8 and head[4:8] == b"ftyp":
        return "m4a"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    # MPEG 帧同步：11 个 1
    if len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        return "mp3"
    if offset > 0:
        # 有 ID3v2 但后面不是已知容器，多半仍是 MP3
        return "mp3"
    return ""


def _by_suffix(path) -> str:
    return {
        ".mp3": "mp3", ".flac": "flac", ".m4a": "m4a", ".mp4": "m4a",
        ".aac": "m4a", ".ogg": "ogg", ".opus": "ogg", ".wav": "wav",
    }.get(Path(path).suffix.lower(), "")


def actual_format(path) -> str:
    """真实格式；探测失败时退回扩展名。"""
    return detect_format(path) or _by_suffix(path)


def decode_text(data: bytes) -> str:
    """按常见编码尽力解码歌词 / 标签文本。"""
    if not data:
        return ""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", "replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    for enc in ("utf-8", "gb18030", "big5", "shift_jis"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace")


def _cover_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"GIF8"):
        return "image/gif"
    if data.startswith(b"BM"):
        return "image/bmp"
    return "image/jpeg"


@dataclass
class TrackInfo:
    """一个音频文件的信息快照。"""

    path: Path
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: float = 0.0
    cover: Optional[bytes] = None
    cover_mime: str = ""
    lyrics: str = ""
    lyrics_source: str = ""
    actual: str = ""
    claimed: str = ""
    error: str = ""

    @property
    def display_title(self) -> str:
        return self.title.strip() or self.path.stem

    @property
    def display_artist(self) -> str:
        return self.artist.strip() or "未知歌手"

    @property
    def display_album(self) -> str:
        return self.album.strip() or ""

    @property
    def format_label(self) -> str:
        return LABELS.get(self.actual, (self.actual or "?").upper())

    @property
    def mismatch(self) -> str:
        """扩展名与真实内容不一致时返回提示，否则空串。"""
        if not self.actual or not self.claimed or self.actual == self.claimed:
            return ""
        return (
            f"扩展名是 {LABELS.get(self.claimed, self.claimed.upper())}，"
            f"实际内容是 {LABELS.get(self.actual, self.actual.upper())}"
        )


def _read_cover(audio, kind: str) -> Optional[bytes]:
    try:
        if kind == "mp3":
            tags = audio.tags
            if tags is None:
                return None
            pics = tags.getall("APIC")
            if pics:
                return bytes(pics[0].data)
        elif kind == "flac":
            if audio.pictures:
                pics = sorted(audio.pictures, key=lambda p: 0 if p.type == 3 else 1)
                return bytes(pics[0].data)
        elif kind == "m4a":
            covers = (audio.tags or {}).get("covr")
            if covers:
                return bytes(covers[0])
    except Exception:
        return None
    return None


def _read_lyrics(audio, kind: str) -> str:
    try:
        if kind == "mp3":
            tags = audio.tags
            if tags is None:
                return ""
            frames = tags.getall("USLT")
            if frames:
                return str(frames[0].text or "")
        elif kind == "flac":
            for key in ("lyrics", "unsyncedlyrics", "syncedlyrics"):
                values = audio.get(key)
                if values:
                    return str(values[0])
        elif kind == "m4a":
            values = (audio.tags or {}).get("\xa9lyr")
            if values:
                return str(values[0])
    except Exception:
        return ""
    return ""


def _id3_text(tags, key: str) -> str:
    """读 ID3 文本帧（TIT2 等）。"""
    try:
        frame = tags.get(key)
        if frame is None:
            return ""
        text = getattr(frame, "text", None)
        if text:
            return str(text[0]).strip()
        return str(frame).strip()
    except Exception:
        return ""


def _cover_from_folder(folder: Path) -> Optional[bytes]:
    try:
        by_lower = {
            entry.name.lower(): entry
            for entry in folder.iterdir()
            if entry.is_file()
        }
    except OSError:
        return None
    for name in COVER_NAMES:
        hit = by_lower.get(name)
        if hit is not None:
            try:
                return hit.read_bytes()
            except OSError:
                return None
    return None


def _lyrics_from_folder(path: Path) -> tuple[str, str]:
    """找同目录同名 .lrc / .txt。"""
    for ext in (".lrc", ".LRC", ".txt"):
        candidate = path.with_suffix(ext)
        if candidate.is_file():
            try:
                return decode_text(candidate.read_bytes()), candidate.name
            except OSError:
                continue
    return "", ""


def read_track(path) -> TrackInfo:
    """读一个音频文件；失败不抛异常，信息写进 error。"""
    path = Path(path)
    actual = actual_format(path)
    info = TrackInfo(path=path, actual=actual, claimed=_by_suffix(path))

    try:
        if actual == "mp3":
            audio = MP3(str(path))
            tags = audio.tags or {}
            info.title = _id3_text(tags, "TIT2")
            info.artist = _id3_text(tags, "TPE1")
            info.album = _id3_text(tags, "TALB")
            info.duration = audio.info.length if audio.info else 0.0
        elif actual == "flac":
            audio = FLAC(str(path))
            info.title = (audio.get("title") or [""])[0]
            info.artist = (audio.get("artist") or [""])[0]
            info.album = (audio.get("album") or [""])[0]
            info.duration = audio.info.length if audio.info else 0.0
        else:
            audio = mutagen.File(str(path), easy=True)
            if audio is None:
                info.error = "无法识别的音频文件"
                return info
            info.title = (audio.get("title") or [""])[0]
            info.artist = (audio.get("artist") or [""])[0]
            info.album = (audio.get("album") or [""])[0]
            info.duration = float(getattr(audio.info, "length", 0.0) or 0.0)

        cover = _read_cover(audio, actual)
        if cover is None:
            cover = _cover_from_folder(path.parent)
        if cover:
            info.cover = cover
            info.cover_mime = _cover_mime(cover)

        tag_lyrics = _read_lyrics(audio, actual)
        if tag_lyrics.strip():
            info.lyrics = tag_lyrics
            info.lyrics_source = "文件标签"
        else:
            text, name = _lyrics_from_folder(path)
            if text.strip():
                info.lyrics = text
                info.lyrics_source = name

        info.title = (info.title or "").strip()
        info.artist = (info.artist or "").strip()
        info.album = (info.album or "").strip()
    except Exception as exc:  # 损坏文件、权限问题等
        info.error = f"读取失败：{exc.__class__.__name__}"
    return info


def scan_paths(paths) -> list[Path]:
    """把文件 / 文件夹展开成音频文件列表（文件夹递归）。"""
    found: list[Path] = []
    seen: set[str] = set()

    def push(p: Path) -> None:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            found.append(p)

    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            try:
                for child in sorted(p.rglob("*")):
                    if child.is_file() and child.suffix.lower() in AUDIO_SUFFIXES:
                        push(child)
            except OSError:
                continue
        elif p.is_file() and p.suffix.lower() in AUDIO_SUFFIXES:
            push(p)
    return found
