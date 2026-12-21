"""Vector assets shared by the interface and macOS packaging."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

DPI = 256
DOTS_PER_METRE = round(DPI / 0.0254)
# Use an integral backing scale high enough for a 256 dpi, 72 pt/in target.
SCALE = (DPI + 71) // 72


def print_density(image):
    image.setDotsPerMeterX(DOTS_PER_METRE)
    image.setDotsPerMeterY(DOTS_PER_METRE)
    return image


TREE = """
<path fill="#09482b" fill-rule="evenodd" d="
M627 283 C585 322 545 370 603 420 Q619 435 619 456 L619 524 C600 493 578 498 578 463 C578 380 501 379 449 382 C457 469 482 495 546 494 C585 494 612 532 612 569 L612 600 Q598 581 575 571 Q566 566 561 550 C545 501 505 501 454 527 C478 574 503 588 542 577 C568 569 612 602 612 644 L612 694 L627 713 L642 694 L642 644 C642 602 686 569 712 577 C751 588 776 574 800 527 C749 501 709 501 693 550 Q688 566 679 571 Q656 581 642 600 L642 569 C642 532 669 494 708 494 C772 495 797 469 805 382 C753 379 676 380 676 463 C676 498 654 493 635 524 L635 456 Q635 435 651 420 C709 370 669 322 627 283 Z
M627 342 Q605 389 627 433 Q649 389 627 342 Z
M503 427 Q556 440 576 486 Q531 476 503 427 Z
M751 427 Q698 440 678 486 Q723 476 751 427 Z
M509 541 Q543 539 563 567 Q530 564 509 541 Z
M745 541 Q711 539 691 567 Q724 564 745 541 Z
M422 640 C493 630 597 669 627 730 C657 669 761 630 831 640 L831 694 C779 676 675 684 627 740 C579 684 475 676 422 694 Z"/>
"""
PATHS = {
    "search": "M16 16l5 5 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0",
    "in": "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
    "settings": "M3 6h4m4 0h10M3 18h10m4 0h4M3 12h10m4 0h4M7 4h4v4H7zM13 10h4v4h-4zM13 16h4v4h-4z",
    "open": "M13 4h7v7m0-7-10 10m-1-9H4v15h15v-5",
    "full": "M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5",
    "doc": "M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6",
    "down": "M6 9l6 6 6-6",
    "up": "M6 15l6-6 6 6",
}


def draw(asset="tree", size=48, color=None):
    tree = asset == "tree"
    view = "398 282 458 458" if tree else "0 0 24 24"
    content = (
        TREE.replace("#09482b", color or "#09482b")
        if tree
        else f'<path d="{PATHS[asset]}" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
    )
    svg = QSvgRenderer(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">{content}</svg>'.encode()
    )
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    svg.render(painter)
    painter.end()
    return QPixmap.fromImage(print_density(pix.toImage()))


def logo(points, color=None):
    """Four backing pixels per logical point for Retina and scaled displays."""
    pix = draw(size=points * SCALE, color=color)
    pix.setDevicePixelRatio(SCALE)
    return pix


def icon(asset, color="#195339"):
    pix = draw(asset, 20 * SCALE, color)
    pix.setDevicePixelRatio(SCALE)
    return QIcon(pix)


if __name__ == "__main__":
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    dest = Path("build/Kambium.iconset")
    dest.mkdir(exist_ok=True, parents=True)
    for points in (16, 32, 128, 256, 512):
        for factor in (1, 2):
            logical = points * factor
            n = logical * SCALE
            pix = QPixmap(n, n)
            pix.fill(Qt.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#fbf5e6"))
            p.drawRoundedRect(
                QRectF(n * 0.09, n * 0.09, n * 0.82, n * 0.82), n * 0.18, n * 0.18
            )
            m = round(n * 0.60)
            p.drawPixmap((n - m) // 2, (n - m) // 2, draw(size=m))
            p.end()
            pix = pix.scaled(
                logical, logical, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            suffix = "@2x" if factor == 2 else ""
            if not print_density(pix.toImage()).save(
                str(dest / f"icon_{points}x{points}{suffix}.png")
            ):
                raise RuntimeError("App-Symbol konnte nicht gespeichert werden")


def symbol(name, color="#265542", size=20):
    from symbols import SYMBOLS

    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{SYMBOLS[name]}</svg>'
    result = QPixmap(size * SCALE, size * SCALE)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    result = QPixmap.fromImage(print_density(result.toImage()))
    result.setDevicePixelRatio(SCALE)
    return QIcon(result)
