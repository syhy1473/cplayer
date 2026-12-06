"""封面控件与歌词控件。"""
from __future__ import annotations

from typing import List

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget


class CoverView(QWidget):
    """正方形圆角封面；没有封面时显示占位图。"""

    RADIUS = 14

    def __init__(self, parent=None):
        super().__init__(parent)
        self._source: QPixmap | None = None
        self._scaled: QPixmap | None = None
        self._scaled_for = 0
        self.setMinimumSize(160, 160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_cover(self, data: bytes | None) -> None:
        pix = QPixmap()
        if data and pix.loadFromData(data):
            self._source = pix
        else:
            self._source = None
        self._scaled = None
        self.update()

    def has_cover(self) -> bool:
        return self._source is not None

    def _fit(self) -> QRectF:
        size = min(self.width(), self.height())
        return QRectF(
            (self.width() - size) / 2, (self.height() - size) / 2, size, size
        )

    def resizeEvent(self, event) -> None:
        self._scaled = None
        super().resizeEvent(event)

    def _render_pixmap(self, target: QRectF) -> QPixmap:
        side = max(1, int(target.width()))
        if self._scaled is not None and self._scaled_for == side:
            return self._scaled
        src = self._source
        assert src is not None
        # 先居中裁剪成正方形再缩放，避免封面被拉扁
        edge = min(src.width(), src.height())
        cropped = src.copy(
            (src.width() - edge) // 2, (src.height() - edge) // 2, edge, edge
        )
        scaled = cropped.scaled(
            side,
            side,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._scaled = scaled
        self._scaled_for = side
        return scaled

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        target = self._fit()
        path = QPainterPath()
        path.addRoundedRect(target, self.RADIUS, self.RADIUS)

        painter.save()
        painter.setClipPath(path)
        if self._source is not None:
            painter.drawPixmap(target.toRect(), self._render_pixmap(target))
        else:
            grad = QLinearGradient(target.topLeft(), target.bottomRight())
            grad.setColorAt(0.0, QColor("#1b2230"))
            grad.setColorAt(1.0, QColor("#12151b"))
            painter.fillPath(path, grad)

            note = QFont("Segoe UI Symbol", int(target.width() * 0.16))
            painter.setFont(note)
            painter.setPen(QColor(255, 255, 255, 24))
            painter.drawText(target, Qt.AlignmentFlag.AlignCenter, "\u266b")
        painter.restore()

        painter.setPen(QPen(QColor(255, 255, 255, 16), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
        painter.end()


class LyricsView(QWidget):
    """跟随播放位置滚动与高亮的歌词显示。

    自身就是一个自动换行的垂直列表：上方留白 + 歌词行 + 下方留白。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("LyricHost")

        self._labels: List[QLabel] = []
        self._active = -1
        self._synced = False

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(18, 30, 12, 30)
        self._layout.setSpacing(4)
        self._layout.addStretch(1)          # 顶部的“还没开始”留白

        self._scroll_anim = QVariantAnimation(self)
        self._scroll_anim.setDuration(260)
        self._scroll_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._scroll_anim.valueChanged.connect(self._on_scroll_value)

        self.show_message("没有歌词")

    # ---------------------------------------------------------------- 构建

    def _clear(self) -> None:
        for label in self._labels:
            self._layout.removeWidget(label)
            label.setParent(None)
            label.deleteLater()
        self._labels = []
        self._active = -1

        # 清掉除“顶部留白”以外的所有项
        while self._layout.count() > 1:
            item = self._layout.takeAt(self._layout.count() - 1)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def show_message(self, text: str) -> None:
        self._clear()
        self._synced = False
        tip = QLabel(text)
        tip.setObjectName("LyricTip")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tip.setWordWrap(True)
        self._layout.addWidget(tip)
        self._layout.addStretch(1)
        self._scroll_to_value(0)

    def set_lyrics(self, texts: List[str], synced: bool) -> None:
        self._clear()
        self._synced = synced

        cleaned = []
        for text in texts:
            text = (text or "").strip()
            cleaned.append(text if text else "\u00a0")
        if not cleaned:
            self.show_message("没有歌词")
            return

        for text in cleaned:
            label = QLabel(text)
            label.setObjectName("LyricLine")
            label.setWordWrap(True)
            label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            label.setProperty("active", bool(not synced))
            if not synced:
                # 纯文本歌词：整体居中，全部当作高亮色显示
                label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._layout.addWidget(label)
            self._labels.append(label)
            if not synced:
                self._repolish(label)

        self._layout.addStretch(1)
        self._scroll_to_value(0)

    # ---------------------------------------------------------------- 同步

    def set_active_index(self, index: int) -> None:
        if not self._synced or not self._labels:
            return
        index = max(0, min(index, len(self._labels) - 1))
        if index == self._active:
            return

        if 0 <= self._active < len(self._labels):
            previous = self._labels[self._active]
            previous.setProperty("active", False)
            self._repolish(previous)

        self._active = index
        current = self._labels[index]
        current.setProperty("active", True)
        self._repolish(current)
        self.scroll_to(index)

    def reset(self) -> None:
        if 0 <= self._active < len(self._labels):
            label = self._labels[self._active]
            label.setProperty("active", False)
            self._repolish(label)
        self._active = -1
        self._scroll_anim.stop()
        self._scroll_to_value(0)

    def relayout(self) -> None:
        """尺寸变化后把当前行重新居中。"""
        if self._synced and self._active >= 0:
            self._scroll_anim.stop()
            self._scroll_to_value(self._target_for(self._active))

    def scroll_to(self, index: int) -> None:
        """把第 index 行滚到视口垂直居中的位置。"""
        if not (0 <= index < len(self._labels)):
            return
        bar = self._scroll_bar()
        if bar is None:
            return
        target = self._target_for(index)
        if abs(target - bar.value()) < 2:
            return
        self._scroll_anim.stop()
        self._scroll_anim.setStartValue(bar.value())
        self._scroll_anim.setEndValue(target)
        self._scroll_anim.start()

    def _target_for(self, index: int) -> int:
        bar = self._scroll_bar()
        area = self._scroll_area()
        if bar is None or area is None:
            return 0
        label = self._labels[index]
        viewport_h = area.viewport().height()
        target = label.y() + label.height() // 2 - viewport_h // 2
        return max(0, min(target, bar.maximum()))

    def _on_scroll_value(self, value) -> None:
        bar = self._scroll_bar()
        if bar is not None:
            bar.setValue(int(value))

    def _scroll_to_value(self, value: int) -> None:
        bar = self._scroll_bar()
        if bar is not None:
            bar.setValue(int(value))

    def _scroll_area(self):
        node = self.parent()
        while node is not None:
            if isinstance(node, QScrollArea):
                return node
            node = node.parent()
        return None

    def _scroll_bar(self):
        area = self._scroll_area()
        return area.verticalScrollBar() if area is not None else None

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()
