"""LRC 歌词解析与当前行定位。"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field
from typing import List

# [mm:ss.xx] / [mm:ss:xx] / [mm:ss]
_TIME_TAG = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
# [offset:+500] 之类的元信息
_OFFSET_TAG = re.compile(r"^\[offset:\s*([+-]?\d+)\s*\]", re.IGNORECASE)
_META_TAG = re.compile(
    r"^\[(ar|ti|al|by|re|ve|length|kana|hash|sign|qq|total|id|tool):", re.IGNORECASE
)


@dataclass
class LyricLine:
    time_ms: int
    text: str


@dataclass
class Lyrics:
    """一首歌的歌词。lines 为空时只有纯文本。"""

    lines: List[LyricLine] = field(default_factory=list)
    plain: List[str] = field(default_factory=list)
    offset_ms: int = 0

    @property
    def is_synced(self) -> bool:
        return bool(self.lines)

    @property
    def is_empty(self) -> bool:
        return not self.lines and not any(t.strip() for t in self.plain)

    def texts(self) -> List[str]:
        """用于显示的文本行（有时间轴用时间轴，否则纯文本）。"""
        if self.lines:
            return [line.text for line in self.lines]
        return list(self.plain)

    def index_at(self, position_ms: int) -> int:
        """返回当前位置应高亮的行号；还没到第一行时返回 -1。"""
        if not self.lines:
            return -1
        pos = position_ms + self.offset_ms
        starts = [line.time_ms for line in self.lines]
        idx = bisect.bisect_right(starts, pos) - 1
        return idx


def _fraction_to_ms(frac: str) -> int:
    if not frac:
        return 0
    frac = frac[:3]
    if len(frac) == 1:
        return int(frac) * 100
    if len(frac) == 2:
        return int(frac) * 10
    return int(frac)


def parse(text: str) -> Lyrics:
    """解析 LRC 或纯文本歌词。"""
    result = Lyrics()
    if not text:
        return result

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    loose: List[str] = []

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue

        offset = _OFFSET_TAG.match(line)
        if offset:
            try:
                result.offset_ms = int(offset.group(1))
            except ValueError:
                pass
            continue
        if _META_TAG.match(line):
            continue

        stamps = list(_TIME_TAG.finditer(line))
        if not stamps:
            if not line.startswith("["):
                loose.append(line)
            continue

        content = line[stamps[-1].end():].strip()
        for match in stamps:
            mm = int(match.group(1))
            ss = int(match.group(2))
            ms = _fraction_to_ms(match.group(3) or "")
            result.lines.append(LyricLine(mm * 60_000 + ss * 1000 + ms, content))

    if result.lines:
        result.lines.sort(key=lambda item: item.time_ms)
    else:
        result.plain = loose
    return result


def format_time(ms: int) -> str:
    """毫秒 -> m:ss（用于显示时长）。"""
    if ms is None or ms < 0:
        ms = 0
    total = int(ms // 1000)
    return f"{total // 60}:{total % 60:02d}"
