from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QStyle,
    QStyledItemDelegate,
)

from brand import SCALE, draw

from .theme import DEFAULT


class DocumentRow(QStyledItemDelegate):
    def __init__(self, parent, window):
        self.window = window
        super().__init__(parent)
        self.symbol = draw("doc", 22 * SCALE)

    def sizeHint(self, opt, index):
        return QSize(100, 129 if getattr(self.window, "has_hits", False) else 66)

    def paint(self, p, opt, index):
        p.save()
        rect = opt.rect.adjusted(0, 2, -2, -2)
        selected = bool(opt.state & QStyle.State_Selected)
        if selected or opt.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(DEFAULT.tint if selected else DEFAULT.hover))
            p.drawRoundedRect(rect, 8, 8)
        x, y = rect.x(), rect.y()
        if self.window.has_hits:
            row = self.window.rows[index.row()]
            width = max(12, rect.width() - 32)
            module = self.window.locations.get(row["doc"]) or (
                "Norm" if row["standard"] else "Unterlage"
            )
            title, _, detail = index.data().partition("\n")
            font = QFont(opt.font)
            for offset, label, size, color, bold in [
                (21, module, 12, DEFAULT.muted, False),
                (44, title, 14, DEFAULT.ink, True),
                (111, f"S. {row['number']}   ·   {detail}", 12, DEFAULT.muted, False),
            ]:
                font.setPixelSize(size)
                font.setWeight(QFont.DemiBold if bold else QFont.Normal)
                p.setFont(font)
                p.setPen(QColor(color))
                p.drawText(
                    x + 16,
                    y + offset,
                    p.fontMetrics().elidedText(label, Qt.ElideMiddle, width),
                )
            doc = QTextDocument()
            font.setPixelSize(13)
            doc.setDefaultFont(font)
            doc.setDocumentMargin(0)
            doc.setHtml(
                f'<span style="color:{DEFAULT.excerpt}">'
                + self.window.excerpt(index.row())
                + "</span>"
            )
            doc.setTextWidth(width)
            p.translate(x + 16, y + 53)
            p.setClipRect(
                0, 0, width, 2 * p.fontMetrics().height() + 3, Qt.IntersectClip
            )
            doc.drawContents(p)
            p.restore()
            return
        p.drawPixmap(QRect(x + 11, y + 19, 22, 22), self.symbol)
        title, _, detail = index.data().partition("\n")
        font = QFont(opt.font)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(QColor(DEFAULT.ink))
        width = max(10, rect.width() - 56)
        p.drawText(
            x + 43, y + 24, p.fontMetrics().elidedText(title, Qt.ElideMiddle, width)
        )
        font.setWeight(QFont.Normal)
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(DEFAULT.muted))
        p.drawText(
            x + 43, y + 44, p.fontMetrics().elidedText(detail, Qt.ElideRight, width)
        )
        p.restore()


class FormulaRow(QStyledItemDelegate):
    """Keep the equation readable when the list is narrowed."""

    def lines(self, opt, index):
        title, _, formula = index.data().partition("\n")
        font = QFont(opt.font)
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        yield title, font, DEFAULT.ink
        font = QFont(opt.font)
        font.setPixelSize(13)
        yield formula, font, DEFAULT.muted

    def layout(self, opt, index, width):
        y = 10
        for text, font, color in self.lines(opt, index):
            flags = Qt.TextWordWrap | Qt.TextWrapAnywhere | Qt.AlignLeft
            height = (
                QFontMetrics(font)
                .boundingRect(QRect(0, 0, width, 10000), flags, text)
                .height()
            )
            yield QRect(14, y, width, height), flags, text, font, color
            y += height + 4

    def sizeHint(self, opt, index):
        width = max(60, self.parent().viewport().width() - 32)
        rows = list(self.layout(opt, index, width))
        return QSize(100, rows[-1][0].bottom() + 12)

    def paint(self, p, opt, index):
        p.save()
        p.translate(opt.rect.topLeft())
        rect = QRect(0, 2, opt.rect.width() - 3, opt.rect.height() - 4)
        selected = bool(opt.state & QStyle.State_Selected)
        if selected or opt.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(DEFAULT.tint if selected else DEFAULT.canvas))
            p.drawRoundedRect(rect, 8, 8)
        for area, flags, text, font, color in self.layout(
            opt, index, max(60, opt.rect.width() - 32)
        ):
            p.setFont(font)
            p.setPen(QColor(color))
            p.drawText(area, flags, text)
        p.restore()
