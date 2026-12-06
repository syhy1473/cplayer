"""播放列表：条目、委托绘制。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QListWidgetItem, QStyle, QStyledItemDelegate

from ..media import TrackInfo


def make_item(info: TrackInfo) -> QListWidgetItem:
    item = QListWidgetItem(info.display_title)
    item.setData(Qt.ItemDataRole.UserRole, info)
    if info.error:
        item.setToolTip(info.error)
    elif info.mismatch:
        item.setToolTip(info.mismatch)
    return item


class TrackDelegate(QStyledItemDelegate):
    """两行文字 + 左侧小封面的列表项。"""

    COVER = 38
    PAD = 10

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), self.COVER + 18)

    def paint(self, painter: QPainter, option, index):
        info = index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(info, TrackInfo):
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = option.rect.adjusted(4, 3, -4, -3)

        if option.state & QStyle.StateFlag.State_Selected:
            painter.setBrush(QColor("#1e2531"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 8, 8)
        elif option.state & QStyle.StateFlag.State_MouseOver:
            painter.setBrush(QColor("#1a1f28"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 8, 8)

        # 封面缩略图（居中裁剪）
        cover_rect = QRect(
            rect.left() + self.PAD,
            rect.top() + (rect.height() - self.COVER) // 2,
            self.COVER,
            self.COVER,
        )
        pix = QPixmap()
        if info.cover and pix.loadFromData(info.cover):
            edge = min(pix.width(), pix.height())
            pix = pix.copy(
                (pix.width() - edge) // 2, (pix.height() - edge) // 2, edge, edge
            )
            pix = pix.scaled(
                self.COVER,
                self.COVER,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        else:
            pix = QPixmap(self.COVER, self.COVER)
            pix.fill(QColor("#232b37"))

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(cover_rect), 6, 6)
        painter.save()
        painter.setClipPath(clip)
        painter.drawPixmap(cover_rect, pix)
        painter.restore()

        # 文字
        text_left = cover_rect.right() + 10
        text_width = rect.right() - text_left - self.PAD
        if text_width <= 10:
            painter.restore()
            return

        title_font = QFont(option.font)
        title_font.setPointSizeF(9.5)
        title_font.setWeight(QFont.Weight.DemiBold)
        sub_font = QFont(option.font)
        sub_font.setPointSizeF(8.5)

        painter.setFont(title_font)
        painter.setPen(QColor("#e0806a" if info.error else "#e6ebf2"))
        metrics = QFontMetrics(title_font)
        title = metrics.elidedText(
            info.display_title, Qt.TextElideMode.ElideRight, text_width
        )
        painter.drawText(
            QRect(text_left, rect.top() + 8, text_width, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            title,
        )

        painter.setFont(sub_font)
        painter.setPen(QColor("#66717f"))
        sub_metrics = QFontMetrics(sub_font)
        subtitle = sub_metrics.elidedText(
            f"{info.display_artist}  ·  {info.format_label}",
            Qt.TextElideMode.ElideRight,
            text_width,
        )
        painter.drawText(
            QRect(text_left, rect.top() + 26, text_width, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            subtitle,
        )

        # 扩展名与内容不符：右上角小黄点
        if info.mismatch and not info.error:
            painter.setBrush(QColor("#d8a155"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(rect.right() - 10, rect.top() + 11), 3, 3)

        painter.restore()
