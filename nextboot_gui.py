#!/usr/bin/env python3
"""
nextboot_gui.py - Clean, muted list interface for NextBoot with distro logos
and automatic sub-distro recognition (Nobara, CachyOS, etc.).
"""

from __future__ import annotations

import html
import os
import re
import sys
import weakref
from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QHoverEvent,
    QIcon,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
)
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from nextboot_core import (
    BootEntry,
    UEFIManager,
    __version__,
    clear_bootnext,
    create_os_shortcut,
    detect_desktop_environment,
    execute_reboot,
    hide_entry,
    is_entry_hidden,
    load_config,
    set_bootnext,
    simplify_os_name,
    unhide_all_entries,
    unhide_entry,
    update_config,
)

SCRIPT_DIR = Path(__file__).parent.resolve()
possible_assets = [
    SCRIPT_DIR / "assets",
    Path.home() / ".local" / "share" / "nextboot" / "assets",
    Path("/usr/local/share/nextboot/assets"),
    Path("/usr/share/nextboot/assets"),
]


def _resolve_asset_dirs() -> tuple[Path, Path]:
    fallback = SCRIPT_DIR / "assets"
    assets_dir: Path | None = None
    distros_dir: Path | None = None
    for p in possible_assets:
        distros_folder = p / "distros"
        try:
            has_distros = distros_folder.is_dir() and any(distros_folder.iterdir())
            has_ui_assets = (p / "app_icon.svg").is_file() and (p / "checkmark.svg").is_file()
            if distros_dir is None and has_distros:
                distros_dir = distros_folder
            if assets_dir is None and has_distros and has_ui_assets:
                assets_dir = p
                distros_dir = distros_folder
                break
        except OSError:
            pass

    if assets_dir is None:
        for p in possible_assets:
            try:
                if (p / "app_icon.svg").is_file() and (p / "checkmark.svg").is_file():
                    assets_dir = p
                    break
            except OSError:
                pass

    resolved_assets = assets_dir or fallback
    resolved_distros = distros_dir or (resolved_assets / "distros")
    return resolved_assets, resolved_distros


ASSETS_DIR, DISTROS_DIR = _resolve_asset_dirs()


def resolve_distro_icon_path(entry: BootEntry | None, is_firmware: bool = False) -> Path:
    if is_firmware:
        return DISTROS_DIR / "uefi.svg"
    if not entry:
        return DISTROS_DIR / "linux.svg"

    text = f"{entry.title} {entry.raw_title} {' '.join(entry.slugs)}".lower()

    mapping = [
        # 1. Non-Linux / Multiboot USB
        (["windows", "bootmgfw", "microsoft"], "windows.svg"),
        (["ventoy"], "usb.svg"),

        # 2. Specific Fedora derivatives
        (["nobara"], "nobara.svg"),
        (["bazzite"], "bazzite.svg"),
        (["ultramarine"], "ultramarine.svg"),
        (["coreos", "fedora coreos"], "coreos.svg"),

        # 3. Specific Arch derivatives
        (["cachy"], "cachyos.svg"),
        (["omarchy"], "omarchy.svg"),
        (["endeavour"], "endeavouros.svg"),
        (["garuda"], "garuda.svg"),
        (["chimeraos", "chimera"], "chimeraos.svg"),
        (["archcraft"], "archcraft.svg"),
        (["archbang"], "archbang.svg"),
        (["biglinux"], "biglinux.svg"),
        (["blackarch"], "blackarch.svg"),
        (["arcolinux", "arco linux"], "arcolinux.svg"),
        (["rebornos"], "rebornos.svg"),
        (["steamos"], "steamos.svg"),
        (["artix"], "artix.svg"),
        (["manjaro"], "manjaro.svg"),

        # 4. Specific Debian / Ubuntu derivatives
        (["mx linux", "mx-linux", "mx"], "mx.svg"),
        (["antix"], "antix.svg"),
        (["pop-os", "pop_os", "popos"], "popos.svg"),
        (["mint", "linuxmint"], "mint.svg"),
        (["tails"], "tails.svg"),
        (["pikaos", "pika os"], "pikaos.svg"),
        (["bunsenlabs"], "bunsenlabs.svg"),
        (["voyager"], "voyager.svg"),
        (["deepin"], "deepin.svg"),
        (["parrot"], "parrot.svg"),
        (["kali"], "kali.svg"),
        (["pureos"], "pureos.svg"),
        (["vanilla"], "vanilla.svg"),
        (["q4os"], "q4os.svg"),
        (["tuxedo"], "tuxedo.svg"),
        (["neon", "kde neon"], "neon.svg"),
        (["elementary"], "elementary.svg"),
        (["zorin"], "zorin.svg"),
        (["lite", "linux lite"], "lite.svg"),
        (["peppermint"], "peppermint.svg"),
        (["bodhi"], "bodhi.svg"),
        (["raspbian", "raspberry"], "raspbian.svg"),
        (["devuan"], "devuan.svg"),
        (["kubuntu"], "kubuntu.svg"),
        (["lubuntu"], "lubuntu.svg"),
        (["xubuntu"], "xubuntu.svg"),
        (["budgie", "ubuntu budgie"], "budgie.svg"),
        (["ubuntu mate", "ubuntu-mate"], "mate.svg"),
        (["ubuntu studio", "ubuntu-studio"], "studio.svg"),
        (["ubuntukylin", "ubuntu kylin", "kylin"], "kylin.svg"),

        # 5. Specific RHEL / CentOS derivatives
        (["almalinux", "alma"], "almalinux.svg"),
        (["rocky", "rockylinux"], "rocky.svg"),
        (["oracle", "oracle linux"], "oraclelinux.svg"),
        (["centos"], "centos.svg"),

        # 6. Specific BSDs
        (["ghostbsd"], "ghostbsd.svg"),
        (["openbsd"], "openbsd.svg"),
        (["netbsd"], "netbsd.svg"),
        (["dragonfly", "dragonflybsd"], "dragonflybsd.svg"),
        (["freebsd"], "freebsd.svg"),

        # 7. ChromeOS / Chromium derivatives
        (["fydeos"], "fydeos.svg"),
        (["chromeos", "chrome os", "chromiumos", "chromium os"], "chromeos.svg"),

        # 8. Independent and distinctive operating systems
        (["slackware"], "slackware.svg"),
        (["gentoo"], "gentoo.svg"),
        (["alpine"], "alpine.svg"),
        (["void"], "void.svg"),
        (["nixos"], "nixos.svg"),
        (["solus"], "solus.svg"),
        (["kaos"], "kaos.svg"),
        (["mageia"], "mageia.svg"),
        (["pclinuxos"], "pclinuxos.svg"),
        (["puppy"], "puppy.svg"),
        (["openmandriva", "mandriva"], "openmandriva.svg"),
        (["rosa", "rosa linux"], "rosa.svg"),
        (["truenas", "freenas"], "truenas.svg"),
        (["batocera"], "batocera.svg"),
        (["freedos"], "freedos.svg"),
        (["netrunner"], "netrunner.svg"),
        (["pisilinux", "pisi"], "pisilinux.svg"),
        (["smartos"], "smartos.svg"),
        (["salentos"], "salentos.svg"),
        (["guix", "gnu guix"], "guix.svg"),
        (["hyperbola"], "hyperbola.svg"),
        (["illumos"], "illumos.svg"),
        (["parabola"], "parabola.svg"),
        (["postmarketos"], "postmarketos.svg"),
        (["qubes", "qubesos"], "qubes.svg"),
        (["trisquel"], "trisquel.svg"),
        (["loc-os", "locos"], "locos.svg"),
        (["sabayon"], "sabayon.svg"),
        (["crystallinux", "crystal linux"], "crystal.svg"),
        (["aosc"], "aosc.svg"),
        (["proxmox", "pve"], "proxmox.svg"),
        (["reactos"], "reactos.svg"),
        (["haiku", "haikuos"], "haiku.svg"),
        (["knoppix"], "knoppix.svg"),
        (["lxle"], "lxle.svg"),
        (["umbrelos", "umbrel"], "umbrelos.svg"),
        (["zimaos", "zima"], "zimaos.svg"),

        # 9. Major Base Distributions
        (["fedora"], "fedora.svg"),
        (["arch"], "arch.svg"),
        (["ubuntu"], "ubuntu.svg"),
        (["debian"], "debian.svg"),
        (["rhel", "redhat", "red hat"], "rhel.svg"),
        (["opensuse", "suse"], "opensuse.svg"),
        (["bsd"], "freebsd.svg"),

        # 10. Generic Removable / USB Devices (after OS/distro detection)
        (["usb", "flash drive", "removable"], "usb.svg"),
    ]

    words = set(re.findall(r"[a-z0-9]+", text))

    for keywords, filename in mapping:
        matched = False
        for k in keywords:
            if " " in k or "-" in k or "_" in k:
                if k in text:
                    matched = True
                    break
            elif k in words:
                matched = True
                break

        if matched:
            p = DISTROS_DIR / filename
            if p.exists():
                return p

    if entry.os_type == "usb":
        usb_icon = DISTROS_DIR / "usb.svg"
        if usb_icon.exists():
            return usb_icon

    return DISTROS_DIR / "linux.svg"


RESIZE_MARGIN = 6


def _resize_edges_at(pos: QPoint, rect: QRect, margin: int = RESIZE_MARGIN) -> Qt.Edge:
    if not rect.contains(pos):
        return Qt.Edge(0)

    edges = Qt.Edge(0)
    x = pos.x()
    y = pos.y()
    if rect.left() <= x < rect.left() + margin:
        edges |= Qt.Edge.LeftEdge
    elif rect.right() - margin < x <= rect.right():
        edges |= Qt.Edge.RightEdge

    if rect.top() <= y < rect.top() + margin:
        edges |= Qt.Edge.TopEdge
    elif rect.bottom() - margin < y <= rect.bottom():
        edges |= Qt.Edge.BottomEdge

    return edges


def _cursor_for_edges(edges: Qt.Edge) -> Qt.CursorShape | None:
    top_left = Qt.Edge.TopEdge | Qt.Edge.LeftEdge
    bottom_right = Qt.Edge.BottomEdge | Qt.Edge.RightEdge
    top_right = Qt.Edge.TopEdge | Qt.Edge.RightEdge
    bottom_left = Qt.Edge.BottomEdge | Qt.Edge.LeftEdge

    if edges in (top_left, bottom_right):
        return Qt.CursorShape.SizeFDiagCursor
    if edges in (top_right, bottom_left):
        return Qt.CursorShape.SizeBDiagCursor
    if edges in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge):
        return Qt.CursorShape.SizeHorCursor
    if edges in (Qt.Edge.TopEdge, Qt.Edge.BottomEdge):
        return Qt.CursorShape.SizeVerCursor
    return None


class WindowControlButton(QPushButton):
    def __init__(self, kind: str, parent: QWidget | None = None):
        if kind not in ("minimize", "close"):
            raise ValueError(f"Unsupported window control kind: {kind!r}")
        super().__init__(parent)
        self._kind = kind
        self._hovered = False
        label = "Minimize" if kind == "minimize" else "Close"
        self.setObjectName(f"win{label}Btn")
        self.setToolTip(label)
        self.setAccessibleName(label)
        self.setFixedSize(28, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setStyleSheet("background: transparent; border: none;")

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        bg_color: QColor | None = None
        stroke_color = QColor("#8b949e")

        if self._kind == "close":
            if self.isDown():
                bg_color = QColor("#b62324")
                stroke_color = QColor("#ffffff")
            elif self._hovered:
                bg_color = QColor("#da3633")
                stroke_color = QColor("#ffffff")
        else:
            if self.isDown():
                bg_color = QColor("#161b22")
                stroke_color = QColor("#f0f6fc")
            elif self._hovered:
                bg_color = QColor("#30363d")
                stroke_color = QColor("#f0f6fc")

        if bg_color is not None:
            rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg_color)
            painter.drawRoundedRect(rect, 6.0, 6.0)

        pen = QPen(stroke_color, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        if self._kind == "minimize":
            painter.drawLine(QPoint(round(cx - 5), round(cy)), QPoint(round(cx + 5), round(cy)))
        else:
            offset = 4.5
            painter.drawLine(
                round(cx - offset),
                round(cy - offset),
                round(cx + offset),
                round(cy + offset),
            )
            painter.drawLine(
                round(cx - offset),
                round(cy + offset),
                round(cx + offset),
                round(cy - offset),
            )
        painter.end()


_FRAMELESS_EVENT_TYPES = (
    QEvent.Type.Leave,
    QEvent.Type.WindowDeactivate,
    QEvent.Type.MouseButtonRelease,
    QEvent.Type.MouseButtonDblClick,
    QEvent.Type.HoverMove,
    QEvent.Type.MouseMove,
    QEvent.Type.MouseButtonPress,
)


class FramelessWindowController(QObject):
    """Enables compositor-assisted dragging and edge resizing for frameless Qt 6 windows."""

    def __init__(
        self,
        window: QWidget,
        frame: QWidget,
        drag_widget: QWidget,
        extra_resize_widgets: tuple[QWidget, ...] = (),
        resizable: bool = True,
        resize_margin: int = RESIZE_MARGIN,
    ):
        super().__init__(window)
        self._window_ref: weakref.ReferenceType[QWidget] = weakref.ref(window)
        self._frame_ref: weakref.ReferenceType[QWidget] = weakref.ref(frame)
        self._drag_ref: weakref.ReferenceType[QWidget] = weakref.ref(drag_widget)
        self._resizable = resizable
        self._resize_margin = resize_margin
        self._cursor_overridden = False
        self._drag_offset: QPoint | None = None
        self._active = True

        targets: list[QWidget] = [frame, drag_widget, *extra_resize_widgets]
        seen: set[int] = set()
        target_refs: list[weakref.ReferenceType[QWidget]] = []
        for widget in targets:
            wid = id(widget)
            if wid in seen:
                continue
            seen.add(wid)
            widget.setMouseTracking(True)
            widget.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            widget.installEventFilter(self)
            target_refs.append(weakref.ref(widget))
        self._target_refs = tuple(target_refs)

        ctrl_ref = weakref.ref(self)

        def _on_window_destroyed(*_args) -> None:
            ctrl = ctrl_ref()
            if ctrl is not None:
                ctrl.detach()

        window.destroyed.connect(_on_window_destroyed)

    def detach(self) -> None:
        if not self._active:
            return
        self._active = False
        for target_ref in self._target_refs:
            target = target_ref()
            if target is not None:
                try:
                    target.removeEventFilter(self)
                except RuntimeError:
                    pass

    @property
    def _window(self) -> QWidget | None:
        return self._window_ref()

    @property
    def _frame(self) -> QWidget | None:
        return self._frame_ref()

    @property
    def _drag_widget(self) -> QWidget | None:
        return self._drag_ref()

    def _is_interactive_child(self, container: QWidget, pos: QPoint) -> bool:
        child = container.childAt(pos)
        while child is not None and child is not container:
            if isinstance(child, (QAbstractButton, QMenu)):
                return True
            child = child.parentWidget()
        return False

    def _edges_for_widget_pos(self, widget: QWidget, pos: QPoint) -> Qt.Edge:
        frame = self._frame
        if not self._resizable or frame is None:
            return Qt.Edge(0)
        frame_pos = pos if widget is frame else widget.mapTo(frame, pos)
        return _resize_edges_at(frame_pos, frame.rect(), self._resize_margin)

    def _update_cursor(self, edges: Qt.Edge) -> None:
        frame = self._frame
        if frame is None:
            return
        shape = _cursor_for_edges(edges)
        if shape is not None:
            frame.setCursor(shape)
            self._cursor_overridden = True
        elif self._cursor_overridden:
            frame.unsetCursor()
            self._cursor_overridden = False

    def _start_system_move(self, global_pos: QPoint) -> bool:
        window = self._window
        if window is None:
            return False
        handle = window.windowHandle()
        if handle is not None and handle.startSystemMove():
            self._drag_offset = None
            return True
        platform = (QGuiApplication.platformName() or "").lower()
        if not platform.startswith("wayland"):
            self._drag_offset = global_pos - window.frameGeometry().topLeft()
            return True
        return False

    def eventFilter(self, obj: QObject | None, event: QEvent | None) -> bool:
        if not self._active or obj is None or event is None:
            return False

        etype = event.type()
        if etype not in _FRAMELESS_EVENT_TYPES or not isinstance(obj, QWidget):
            return False

        window = self._window
        frame = self._frame
        drag_widget = self._drag_widget
        if window is None or frame is None or drag_widget is None:
            return False

        if etype in (QEvent.Type.Leave, QEvent.Type.WindowDeactivate):
            if obj is frame and self._cursor_overridden:
                frame.unsetCursor()
                self._cursor_overridden = False
            if etype == QEvent.Type.WindowDeactivate:
                self._drag_offset = None
            return False

        if etype == QEvent.Type.MouseButtonRelease:
            if self._drag_offset is not None:
                self._drag_offset = None
                return True
            return False

        if etype == QEvent.Type.MouseButtonDblClick and obj is drag_widget:
            return isinstance(event, QMouseEvent) and not self._is_interactive_child(
                drag_widget, event.position().toPoint()
            )

        if etype in (QEvent.Type.HoverMove, QEvent.Type.MouseMove):
            if isinstance(event, QMouseEvent) and self._drag_offset is not None:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    window.move(event.globalPosition().toPoint() - self._drag_offset)
                    return True
                self._drag_offset = None

            if isinstance(event, (QHoverEvent, QMouseEvent)):
                pos = event.position().toPoint()
                if self._resizable:
                    if obj is drag_widget and self._is_interactive_child(drag_widget, pos):
                        self._update_cursor(Qt.Edge(0))
                    else:
                        edges = self._edges_for_widget_pos(obj, pos)
                        self._update_cursor(edges)
            return False

        if etype == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if event.button() != Qt.MouseButton.LeftButton:
                return False

            pos = event.position().toPoint()
            if self._resizable:
                is_drag_btn = obj is drag_widget and self._is_interactive_child(drag_widget, pos)
                if not is_drag_btn:
                    edges = self._edges_for_widget_pos(obj, pos)
                    if edges:
                        handle = window.windowHandle()
                        return bool(handle is not None and handle.startSystemResize(edges))

            if obj is drag_widget and not self._is_interactive_child(drag_widget, pos):
                return self._start_system_move(event.globalPosition().toPoint())

        return False


def _create_frameless_dialog_chrome(
    dialog: QDialog,
    title_text: str,
    subtitle_text: str | None = None,
    *,
    resizable: bool = False,
    title_color: str = "#f0f6fc",
) -> tuple[QFrame, QVBoxLayout, WindowControlButton, FramelessWindowController]:
    """Sets up a frameless dialog frame with a draggable header bar and close button."""
    dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowType.FramelessWindowHint)
    dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    outer_layout = QVBoxLayout(dialog)
    outer_layout.setContentsMargins(0, 0, 0, 0)
    outer_layout.setSpacing(0)

    frame = QFrame(dialog)
    frame.setObjectName("windowFrame")
    outer_layout.addWidget(frame)

    frame_layout = QVBoxLayout(frame)
    frame_layout.setContentsMargins(0, 0, 0, 0)
    frame_layout.setSpacing(0)

    header_bar = QWidget(frame)
    header_bar.setObjectName("headerBar")
    header_layout = QHBoxLayout(header_bar)
    header_layout.setContentsMargins(21, 14, 13, 8)
    header_layout.setSpacing(10)

    title_vbox = QVBoxLayout()
    title_vbox.setSpacing(3)

    title_lbl = QLabel(title_text, header_bar)
    title_lbl.setObjectName("dialogTitle")
    if title_color != "#f0f6fc":
        title_lbl.setStyleSheet(f"color: {title_color};")
    title_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    title_vbox.addWidget(title_lbl)

    if subtitle_text:
        subtitle_lbl = QLabel(subtitle_text, header_bar)
        subtitle_lbl.setObjectName("dialogSubtitle")
        subtitle_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_vbox.addWidget(subtitle_lbl)

    header_layout.addLayout(title_vbox, stretch=1)

    close_btn = WindowControlButton("close", header_bar)
    close_btn.clicked.connect(dialog.reject)
    header_layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignTop)

    frame_layout.addWidget(header_bar)

    body = QWidget(frame)
    body.setObjectName("bodyContainer")
    body_layout = QVBoxLayout(body)
    body_layout.setContentsMargins(21, 4, 21, 17)
    body_layout.setSpacing(12)
    frame_layout.addWidget(body, stretch=1)

    controller = FramelessWindowController(
        window=dialog,
        frame=frame,
        drag_widget=header_bar,
        extra_resize_widgets=(body,),
        resizable=resizable,
    )
    return frame, body_layout, close_btn, controller


class ErrorDialog(QDialog):
    def __init__(self, title: str, message: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(400)
        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
                color: #c9d1d9;
                font-family: system-ui, -apple-system, sans-serif;
            }
            QFrame#windowFrame {
                background-color: #161b22;
                border: 1px solid #30363d;
                border-radius: 10px;
            }
            QWidget#headerBar, QWidget#bodyContainer {
                background: transparent;
                border: none;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            QLabel#dialogTitle {
                color: #f85149;
                font-size: 14px;
                font-weight: 700;
            }
            QLabel#errorMessage {
                color: #c9d1d9;
                font-size: 12px;
            }
            QPushButton#closeBtn {
                background-color: #21262d;
                color: #f0f6fc;
                font-size: 12px;
                font-weight: 600;
                border-radius: 6px;
                padding: 6px 18px;
                border: 1px solid #30363d;
            }
            QPushButton#closeBtn:hover {
                background-color: #30363d;
                border: 1px solid #484f58;
            }
        """)

        self.window_frame, layout, self.close_btn, self._frameless_ctrl = _create_frameless_dialog_chrome(
            self,
            title_text=title,
            resizable=False,
            title_color="#f85149",
        )
        layout.setSpacing(14)

        msg_lbl = QLabel(message, self)
        msg_lbl.setObjectName("errorMessage")
        msg_lbl.setWordWrap(True)
        msg_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(msg_lbl)

        footer = QHBoxLayout()
        footer.addStretch()
        ok_btn = QPushButton("OK", self)
        ok_btn.setObjectName("closeBtn")
        ok_btn.setDefault(True)
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        footer.addWidget(ok_btn)
        layout.addLayout(footer)

    @classmethod
    def show_error(cls, parent: QWidget | None, title: str, message: str) -> None:
        dlg = cls(title, message, parent)
        dlg.exec()


class OSListRowWidget(QWidget):
    def __init__(
        self,
        entry: BootEntry | None = None,
        is_current: bool = False,
        is_default: bool = False,
        is_firmware_setup: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.entry = entry
        self.is_current = is_current
        self.is_default = is_default
        self.is_firmware_setup = is_firmware_setup

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(14)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # 1. Distro / OS SVG Logo
        icon_path = resolve_distro_icon_path(entry, is_firmware=is_firmware_setup)
        if icon_path.exists():
            distro_icon = QSvgWidget(str(icon_path), self)
            distro_icon.setFixedSize(30, 30)
            distro_icon.setStyleSheet("background: transparent;")
            layout.addWidget(distro_icon)
        else:
            fallback = QLabel("OS", self)
            fallback.setFixedSize(30, 30)
            fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
            fallback.setStyleSheet("background-color: #21262d; color: #8b949e; border-radius: 6px; font-size: 10px; font-weight: bold;")
            layout.addWidget(fallback)

        # 2. Title & Subtitle Info
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        accent_orange = "#fb923c"

        if is_firmware_setup:
            title_text = "UEFI Firmware / BIOS Setup"
            sub_html = f"Reboots to BIOS / UEFI  ·  <span style='color: {accent_orange}; font-weight: 600;'>nboot uefi</span>"
        elif entry:
            title_text = entry.title
            sub_parts = [f"Boot{entry.entry_id}"]
            if entry.base_distro:
                sub_parts.append(entry.base_distro)
            if entry.slugs:
                sub_parts.append(f"<span style='color: {accent_orange}; font-weight: 600;'>nboot {entry.slugs[0]}</span>")
            sub_html = "  ·  ".join(sub_parts)
        else:
            title_text = "Unknown Entry"
            sub_html = ""

        title_lbl = QLabel(title_text, self)
        title_font = QFont()
        title_font.setPointSize(11)
        title_font.setBold(True)
        title_lbl.setFont(title_font)
        title_lbl.setStyleSheet("color: #e6edf3; background: transparent;")
        text_layout.addWidget(title_lbl)

        sub_lbl = QLabel(self)
        sub_lbl.setTextFormat(Qt.TextFormat.RichText)
        sub_lbl.setText(sub_html)
        sub_lbl.setStyleSheet("color: #7d8590; font-size: 11px; background: transparent;")
        text_layout.addWidget(sub_lbl)

        layout.addLayout(text_layout, stretch=1)

        # 3. Muted Status Badges
        badge_box = QHBoxLayout()
        badge_box.setSpacing(6)
        badge_box.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        if is_current:
            cur_lbl = QLabel("CURRENT", self)
            cur_lbl.setFixedSize(76, 24)
            cur_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cur_lbl.setStyleSheet(
                "background-color: #21262d; color: #8b949e; border: 1px solid #30363d; border-radius: 4px; font-size: 10px; font-weight: bold;"
            )
            badge_box.addWidget(cur_lbl)

        if is_default:
            def_lbl = QLabel("DEFAULT", self)
            def_lbl.setFixedSize(76, 24)
            def_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            def_lbl.setStyleSheet(
                "background-color: #21262d; color: #c9d1d9; border: 1px solid #484f58; border-radius: 4px; font-size: 10px; font-weight: bold;"
            )
            badge_box.addWidget(def_lbl)

        layout.addLayout(badge_box)


class CliHelpDialog(QDialog):
    def __init__(self, mgr: UEFIManager, parent=None):
        super().__init__(parent)
        self.mgr = mgr
        self.setWindowTitle("CLI Commands Reference - NextBoot")
        self.resize(580, 640)
        self.setMinimumSize(500, 480)
        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
                color: #c9d1d9;
                font-family: system-ui, -apple-system, sans-serif;
            }
            QFrame#windowFrame {
                background-color: #161b22;
                border: 1px solid #30363d;
                border-radius: 10px;
            }
            QWidget#headerBar, QWidget#bodyContainer {
                background: transparent;
                border: none;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            QLabel#dialogTitle {
                color: #f0f6fc;
                font-size: 15px;
                font-weight: bold;
            }
            QLabel#dialogSubtitle {
                color: #7d8590;
                font-size: 11px;
            }
            QLabel#sectionHeader {
                color: #8b949e;
                font-size: 10px;
                font-weight: bold;
                letter-spacing: 0.5px;
                margin-top: 4px;
            }
            QFrame#cardBox {
                background-color: #0d1117;
                border: 1px solid #30363d;
                border-radius: 6px;
            }
            QPushButton#closeBtn {
                background-color: #21262d;
                color: #f0f6fc;
                font-size: 12px;
                font-weight: 600;
                border-radius: 6px;
                padding: 6px 18px;
                border: 1px solid #30363d;
            }
            QPushButton#closeBtn:hover {
                background-color: #30363d;
                border: 1px solid #484f58;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #0d1117;
                width: 6px;
                margin: 0;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #30363d;
                min-height: 24px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical:hover {
                background: #484f58;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        self.window_frame, main_layout, self.close_btn, self._frameless_ctrl = _create_frameless_dialog_chrome(
            self,
            title_text="CLI Commands Reference",
            subtitle_text="Run nboot in terminal to set one-time reboot targets",
            resizable=True,
        )

        de = detect_desktop_environment()
        if de == "gnome":
            tip_desc = "Right-click any OS to hide unwanted entries, add to GNOME Dash/Search, or create desktop shortcuts."
        else:
            tip_desc = "Right-click any OS to hide unwanted entries, or create Desktop & Application Menu shortcuts."

        tip_box = QLabel(
            f"<span style='color: #fb923c; font-weight: 600;'>Tip:</span> "
            f"<span style='color: #c9d1d9;'>{tip_desc}</span>",
            self,
        )
        tip_box.setTextFormat(Qt.TextFormat.RichText)
        tip_box.setStyleSheet(
            "background-color: #0d1117; border: 1px solid #30363d; border-radius: 6px; padding: 7px 10px; font-size: 11px;"
        )
        main_layout.addWidget(tip_box)

        # Scroll Area
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 2, 6, 2)
        content_layout.setSpacing(10)

        # 1. Detected Boot Targets
        sec1_lbl = QLabel("DETECTED BOOT TARGETS", content)
        sec1_lbl.setObjectName("sectionHeader")
        content_layout.addWidget(sec1_lbl)

        card1 = QFrame(content)
        card1.setObjectName("cardBox")
        grid1 = QGridLayout(card1)
        grid1.setContentsMargins(12, 10, 12, 10)
        grid1.setHorizontalSpacing(16)
        grid1.setVerticalSpacing(7)

        fw_default = self.mgr.get_firmware_default_entry()
        configured_entry, is_fw_configured, _ = self.mgr.get_configured_default()
        row = 0

        # Bare nboot CLI target line
        if is_fw_configured:
            cmd_def = QLabel("<span style='color: #fb923c; font-family: monospace; font-size: 12px; font-weight: bold;'>nboot</span>")
            cmd_def.setTextFormat(Qt.TextFormat.RichText)
            desc_def = QLabel("<span style='color: #c9d1d9; font-size: 11px;'>Reboot to configured target (UEFI Firmware / BIOS Setup)</span>")
            desc_def.setTextFormat(Qt.TextFormat.RichText)
            grid1.addWidget(cmd_def, row, 0, Qt.AlignmentFlag.AlignLeft)
            grid1.addWidget(desc_def, row, 1, Qt.AlignmentFlag.AlignLeft)
            row += 1
        elif configured_entry:
            cmd_def = QLabel("<span style='color: #fb923c; font-family: monospace; font-size: 12px; font-weight: bold;'>nboot</span>")
            cmd_def.setTextFormat(Qt.TextFormat.RichText)
            desc_def = QLabel(f"<span style='color: #c9d1d9; font-size: 11px;'>Reboot to configured target ({html.escape(configured_entry.title)})</span>")
            desc_def.setTextFormat(Qt.TextFormat.RichText)
            grid1.addWidget(cmd_def, row, 0, Qt.AlignmentFlag.AlignLeft)
            grid1.addWidget(desc_def, row, 1, Qt.AlignmentFlag.AlignLeft)
            row += 1

        if not self.mgr.entries:
            no_entries = QLabel("<span style='color: #8b949e; font-size: 11px;'>No active UEFI boot entries detected.</span>")
            no_entries.setTextFormat(Qt.TextFormat.RichText)
            grid1.addWidget(no_entries, row, 0, 1, 2)
            row += 1
        else:
            for entry in self.mgr.entries:
                short_slugs = entry.get_short_slugs()
                cmd_str = " | ".join(html.escape(s) for s in short_slugs)
                is_def = (fw_default is not None and entry.entry_id == fw_default.entry_id)
                is_cur = (entry.entry_id == self.mgr.boot_current)

                badges = []
                if is_def:
                    badges.append("<span style='color: #ea580c; font-size: 10px; font-weight: 700;'>[DEFAULT]</span>")
                if is_cur:
                    badges.append("<span style='color: #58a6ff; font-size: 10px; font-weight: 700;'>[CURRENT]</span>")
                badge_html = (" " + " ".join(badges)) if badges else ""

                cmd_lbl = QLabel(f"<span style='color: #fb923c; font-family: monospace; font-size: 12px; font-weight: bold;'>nboot {cmd_str}</span>")
                cmd_lbl.setTextFormat(Qt.TextFormat.RichText)
                desc_lbl = QLabel(f"<span style='color: #8b949e; font-size: 11px;'>{html.escape(entry.title)} <span style='color: #6e7681;'>(Boot{entry.entry_id})</span>{badge_html}</span>")
                desc_lbl.setTextFormat(Qt.TextFormat.RichText)

                grid1.addWidget(cmd_lbl, row, 0, Qt.AlignmentFlag.AlignLeft)
                grid1.addWidget(desc_lbl, row, 1, Qt.AlignmentFlag.AlignLeft)
                row += 1

        # BIOS / UEFI command
        cmd_fw = QLabel("<span style='color: #fb923c; font-family: monospace; font-size: 12px; font-weight: bold;'>nboot bios | uefi</span>")
        cmd_fw.setTextFormat(Qt.TextFormat.RichText)
        desc_fw = QLabel("<span style='color: #8b949e; font-size: 11px;'>Reboot into UEFI Firmware / BIOS Setup</span>")
        desc_fw.setTextFormat(Qt.TextFormat.RichText)
        grid1.addWidget(cmd_fw, row, 0, Qt.AlignmentFlag.AlignLeft)
        grid1.addWidget(desc_fw, row, 1, Qt.AlignmentFlag.AlignLeft)

        grid1.setColumnStretch(1, 1)
        content_layout.addWidget(card1)

        # 2. Utility & Management
        sec2_lbl = QLabel("UTILITY & MANAGEMENT", content)
        sec2_lbl.setObjectName("sectionHeader")
        content_layout.addWidget(sec2_lbl)

        card2 = QFrame(content)
        card2.setObjectName("cardBox")
        grid2 = QGridLayout(card2)
        grid2.setContentsMargins(12, 10, 12, 10)
        grid2.setHorizontalSpacing(16)
        grid2.setVerticalSpacing(7)

        cmds = [
            ("nboot list | ls", "List all bootable entries with IDs and aliases"),
            ("nboot status", "Display current BootNext NVRAM status and boot order"),
            ("nboot set-default &lt;target&gt;", "Set persistent default OS (e.g. nboot set-default windows)"),
            ("nboot clear", "Clear any pending UEFI BootNext override"),
            ("nboot hide &lt;target&gt;", "Hide an unwanted boot entry from the main list"),
            ("nboot unhide &lt;target&gt;", "Restore a hidden entry (or 'all' to restore everything)"),
            ("nboot hidden", "List all currently hidden boot entries"),
            ("nboot gui", "Launch NextBoot graphical interface"),
        ]
        for r, (c, d) in enumerate(cmds):
            c_lbl = QLabel(f"<span style='color: #fb923c; font-family: monospace; font-size: 12px; font-weight: bold;'>{c}</span>")
            c_lbl.setTextFormat(Qt.TextFormat.RichText)
            d_lbl = QLabel(f"<span style='color: #8b949e; font-size: 11px;'>{d}</span>")
            d_lbl.setTextFormat(Qt.TextFormat.RichText)
            grid2.addWidget(c_lbl, r, 0, Qt.AlignmentFlag.AlignLeft)
            grid2.addWidget(d_lbl, r, 1, Qt.AlignmentFlag.AlignLeft)
        grid2.setColumnStretch(1, 1)
        content_layout.addWidget(card2)

        # 3. Flags & Options
        sec3_lbl = QLabel("FLAGS & OPTIONS", content)
        sec3_lbl.setObjectName("sectionHeader")
        content_layout.addWidget(sec3_lbl)

        card3 = QFrame(content)
        card3.setObjectName("cardBox")
        grid3 = QGridLayout(card3)
        grid3.setContentsMargins(12, 10, 12, 10)
        grid3.setHorizontalSpacing(16)
        grid3.setVerticalSpacing(7)

        flags = [
            ("-a, --all", "Include hidden and non-OS entries in 'nboot list'"),
            ("-y, --now", "Reboot immediately without confirmation prompt"),
            ("-d, --dry-run", "Simulate command without modifying NVRAM or rebooting"),
            ("-h, --help", "Display CLI help output"),
        ]
        for r, (f, d) in enumerate(flags):
            f_lbl = QLabel(f"<span style='color: #58a6ff; font-family: monospace; font-size: 12px; font-weight: bold;'>{f}</span>")
            f_lbl.setTextFormat(Qt.TextFormat.RichText)
            d_lbl = QLabel(f"<span style='color: #8b949e; font-size: 11px;'>{d}</span>")
            d_lbl.setTextFormat(Qt.TextFormat.RichText)
            grid3.addWidget(f_lbl, r, 0, Qt.AlignmentFlag.AlignLeft)
            grid3.addWidget(d_lbl, r, 1, Qt.AlignmentFlag.AlignLeft)
        grid3.setColumnStretch(1, 1)
        content_layout.addWidget(card3)

        content_layout.addStretch()
        scroll.setWidget(content)
        main_layout.addWidget(scroll, stretch=1)

        # Footer
        footer = QHBoxLayout()
        hint = QLabel("<span style='color: #7d8590; font-size: 11px;'>Example: <span style='font-family: monospace; color: #c9d1d9;'>nboot windows --now</span></span>")
        hint.setTextFormat(Qt.TextFormat.RichText)
        footer.addWidget(hint)
        footer.addStretch()

        close_btn = QPushButton("Close", self)
        close_btn.setObjectName("closeBtn")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        main_layout.addLayout(footer)


class OneClickHelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("One-Click Reboot")
        self.resize(480, 240)
        self.setMinimumSize(460, 220)
        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
                color: #f0f6fc;
                font-family: system-ui, -apple-system, sans-serif;
            }
            QFrame#windowFrame {
                background-color: #161b22;
                border: 1px solid #30363d;
                border-radius: 10px;
            }
            QWidget#headerBar, QWidget#bodyContainer {
                background: transparent;
                border: none;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            QLabel#dialogTitle {
                font-size: 14px;
                font-weight: 700;
                color: #f0f6fc;
            }
            QLabel#dialogBody {
                font-size: 12px;
                color: #c9d1d9;
                line-height: 1.4;
            }
            QPushButton#closeBtn {
                background-color: #21262d;
                color: #f0f6fc;
                font-size: 12px;
                font-weight: 600;
                border-radius: 6px;
                padding: 6px 18px;
                border: 1px solid #30363d;
            }
            QPushButton#closeBtn:hover {
                background-color: #30363d;
                border: 1px solid #484f58;
            }
        """)

        self.window_frame, layout, self.close_btn, self._frameless_ctrl = _create_frameless_dialog_chrome(
            self,
            title_text="One-Click Reboot",
            resizable=False,
        )
        layout.setSpacing(14)

        body = QLabel(
            "<p style='margin: 0 0 10px 0;'>When <b>One-click reboot</b> is enabled, clicking any operating system in the list immediately reboots to the selected boot target without needing to click the Reboot button.</p>"
            "<p style='margin: 0; color: #8b949e;'>When disabled (default), clicking an entry selects it, and you must explicitly click <b>Reboot</b> to restart.</p>",
            self,
        )
        body.setObjectName("dialogBody")
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(body)

        footer = QHBoxLayout()
        footer.addStretch()
        close_btn = QPushButton("Got It", self)
        close_btn.setObjectName("closeBtn")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        layout.addLayout(footer)


class HiddenEntriesDialog(QDialog):
    def __init__(self, mgr: UEFIManager, parent=None):
        super().__init__(parent)
        self.mgr = mgr
        self.setWindowTitle("Hidden Boot Entries")
        self.resize(520, 420)
        self.setMinimumSize(420, 300)
        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
                color: #c9d1d9;
                font-family: system-ui, -apple-system, sans-serif;
            }
            QFrame#windowFrame {
                background-color: #161b22;
                border: 1px solid #30363d;
                border-radius: 10px;
            }
            QWidget#headerBar, QWidget#bodyContainer {
                background: transparent;
                border: none;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            QLabel#dialogTitle {
                color: #f0f6fc;
                font-size: 15px;
                font-weight: bold;
            }
            QLabel#dialogSubtitle {
                color: #7d8590;
                font-size: 11px;
            }
            QPushButton#subtleBtn {
                background-color: #21262d;
                color: #c9d1d9;
                font-size: 11px;
                border-radius: 6px;
                padding: 6px 12px;
                border: 1px solid #30363d;
            }
            QPushButton#subtleBtn:hover {
                background-color: #30363d;
                color: #f0f6fc;
                border: 1px solid #484f58;
            }
            QPushButton#subtleBtn:disabled {
                color: #484f58;
                background-color: #161b22;
                border: 1px solid #21262d;
            }
            QPushButton#closeBtn {
                background-color: #21262d;
                color: #f0f6fc;
                font-size: 12px;
                font-weight: 600;
                border-radius: 6px;
                padding: 6px 18px;
                border: 1px solid #30363d;
            }
            QPushButton#closeBtn:hover {
                background-color: #30363d;
                border: 1px solid #484f58;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #0d1117;
                width: 6px;
                margin: 0;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #30363d;
                min-height: 24px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical:hover {
                background: #484f58;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        self.window_frame, main_layout, self.close_btn, self._frameless_ctrl = _create_frameless_dialog_chrome(
            self,
            title_text="Hidden Boot Entries",
            subtitle_text="Entries hidden from the main list. Click Restore to make them visible again.",
            resizable=True,
        )

        # Scroll Area
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.content = QWidget()
        self.content.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 2, 6, 2)
        self.content_layout.setSpacing(8)
        self.scroll_area.setWidget(self.content)
        main_layout.addWidget(self.scroll_area, stretch=1)

        # Footer
        footer = QHBoxLayout()
        footer.setSpacing(10)

        self.restore_all_btn = QPushButton("Restore All", self)
        self.restore_all_btn.setObjectName("subtleBtn")
        self.restore_all_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.restore_all_btn.clicked.connect(self._restore_all)
        footer.addWidget(self.restore_all_btn)

        footer.addStretch()

        close_btn = QPushButton("Close", self)
        close_btn.setObjectName("closeBtn")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        main_layout.addLayout(footer)

        self._load_items()

    def _load_items(self):
        while self.content_layout.count():
            child = self.content_layout.takeAt(0)
            if child is not None:
                widget = child.widget()
                if widget is not None:
                    widget.deleteLater()

        hidden_items = self.mgr.get_hidden_entries()
        if not hidden_items:
            self.restore_all_btn.setEnabled(False)
            empty_lbl = QLabel(
                "<span style='color: #8b949e; font-size: 12px;'>No boot entries are currently hidden.</span>",
                self.content,
            )
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_lbl.setContentsMargins(0, 40, 0, 40)
            self.content_layout.addWidget(empty_lbl)
            self.content_layout.addStretch()
            return

        self.restore_all_btn.setEnabled(True)

        for entry, is_fw in hidden_items:
            row_card = QFrame(self.content)
            row_card.setObjectName("hiddenRowCard")
            row_card.setStyleSheet("""
                QFrame#hiddenRowCard {
                    background-color: #0d1117;
                    border: 1px solid #30363d;
                    border-radius: 6px;
                    padding: 8px 12px;
                }
                QFrame#hiddenRowCard:hover {
                    border: 1px solid #484f58;
                    background-color: #1c2128;
                }
            """)
            row_layout = QHBoxLayout(row_card)
            row_layout.setContentsMargins(8, 6, 8, 6)
            row_layout.setSpacing(12)

            # Icon
            icon_path = resolve_distro_icon_path(entry, is_firmware=is_fw)
            if icon_path and icon_path.exists():
                icon_widget = QSvgWidget(str(icon_path), row_card)
                icon_widget.setFixedSize(26, 26)
                icon_widget.setStyleSheet("background: transparent;")
                row_layout.addWidget(icon_widget)
            else:
                ph = QLabel("OS", row_card)
                ph.setFixedSize(26, 26)
                ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
                ph.setStyleSheet("color: #7d8590; font-size: 10px; font-weight: bold; background: #21262d; border-radius: 4px;")
                row_layout.addWidget(ph)

            # Info
            info_layout = QVBoxLayout()
            info_layout.setSpacing(2)

            if is_fw or entry is None:
                title_text = "UEFI Firmware Setup"
                sub_text = "Firmware settings utility"
                unhide_target = "uefi_setup"
            else:
                title_text = entry.title
                unhide_target = getattr(entry, "hidden_identifier", entry.entry_id)
                sub_text = "Configured hidden entry" if entry.entry_id == "----" else f"Boot{entry.entry_id}"

            lbl_title = QLabel(f"<span style='color: #f0f6fc; font-size: 12px; font-weight: 600;'>{html.escape(title_text)}</span>", row_card)
            lbl_title.setTextFormat(Qt.TextFormat.RichText)
            lbl_sub = QLabel(f"<span style='color: #7d8590; font-size: 11px;'>{html.escape(sub_text)}</span>", row_card)
            lbl_sub.setTextFormat(Qt.TextFormat.RichText)
            info_layout.addWidget(lbl_title)
            info_layout.addWidget(lbl_sub)
            row_layout.addLayout(info_layout, stretch=1)

            # Restore button
            btn_restore = QPushButton("Restore", row_card)
            btn_restore.setObjectName("subtleBtn")
            btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_restore.setFixedSize(74, 28)
            btn_restore.clicked.connect(lambda checked, t=unhide_target: self._restore_single(t))
            row_layout.addWidget(btn_restore)

            self.content_layout.addWidget(row_card)

        self.content_layout.addStretch()

    def _refresh_parent(self):
        parent = self.parent()
        if parent is not None:
            load_list_fn = getattr(parent, "_load_list", None)
            if callable(load_list_fn):
                load_list_fn()

    def _restore_single(self, target: str):
        unhide_entry(target, self.mgr)
        self._load_items()
        self._refresh_parent()

    def _restore_all(self):
        unhide_all_entries()
        self._load_items()
        self._refresh_parent()


class NextBootWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.mgr = UEFIManager()
        self.config = load_config()
        self.de = detect_desktop_environment()
        self.items_data: list[dict] = []
        self.current_undo_target: str | None = None
        self._reboot_in_progress = False

        self._banner_timer = QTimer(self)
        self._banner_timer.setSingleShot(True)
        self._banner_timer.timeout.connect(self._hide_status_banner)

        self._resize_save_timer = QTimer(self)
        self._resize_save_timer.setSingleShot(True)
        self._resize_save_timer.timeout.connect(self._save_window_geometry)

        self.setObjectName("nextBootRoot")
        self.setWindowTitle("NextBoot")
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinimizeButtonHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # Default size 580x585, restore saved geometry if configured
        init_w = int(self.config.get("window_width", 580))
        init_h = int(self.config.get("window_height", 585))
        self.resize(init_w, init_h)
        self.setMinimumSize(480, 360)

        # Set window icon to grey/black arrow
        icon_path = ASSETS_DIR / "app_icon.svg"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._build_ui()
        self._load_list()
        self._apply_global_theme()

    def _save_window_geometry(self):
        if not self.isMaximized() and not self.isMinimized():
            self.config = update_config({
                "window_width": self.width(),
                "window_height": self.height(),
            })

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible() and not self.isMaximized() and not self.isMinimized():
            self._resize_save_timer.start(400)

    def closeEvent(self, event):
        self._resize_save_timer.stop()
        self._save_window_geometry()
        super().closeEvent(event)

    def keyPressEvent(self, event: QKeyEvent | None):
        if event is None:
            return
        key = event.key()
        count = self.list_widget.count()

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.reboot_btn.isEnabled():
                self._on_reboot_clicked()
                event.accept()
                return

        elif key == Qt.Key.Key_Down:
            if count > 0:
                cur = self.list_widget.currentRow()
                nxt = (cur + 1) if (cur + 1 < count) else 0
                self.list_widget.setCurrentRow(nxt)
                self.list_widget.setFocus()
                event.accept()
                return

        elif key == Qt.Key.Key_Up:
            if count > 0:
                cur = self.list_widget.currentRow()
                prev = (cur - 1) if (cur - 1 >= 0) else (count - 1)
                self.list_widget.setCurrentRow(prev)
                self.list_widget.setFocus()
                event.accept()
                return

        elif key in (Qt.Key.Key_Question, Qt.Key.Key_F1):
            self._show_cli_help()
            event.accept()
            return

        super().keyPressEvent(event)

    def _build_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.window_frame = QFrame(self)
        self.window_frame.setObjectName("windowFrame")
        outer_layout.addWidget(self.window_frame)

        frame_layout = QVBoxLayout(self.window_frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)

        # 1. Header Bar with Grey-Black Arrow Brand & Built-In Window Controls
        self.header_bar = QWidget(self.window_frame)
        self.header_bar.setObjectName("headerBar")
        header = QHBoxLayout(self.header_bar)
        header.setContentsMargins(21, 13, 13, 10)
        header.setSpacing(8)

        icon_path = ASSETS_DIR / "app_icon.svg"
        if icon_path.exists():
            brand_icon = QSvgWidget(str(icon_path), self.header_bar)
            brand_icon.setFixedSize(36, 36)
            brand_icon.setStyleSheet("background: transparent;")
            brand_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            header.addWidget(brand_icon)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(2)

        app_title = QLabel(
            f"<span style='font-size: 16px; font-weight: bold; color: #f0f6fc;'>NextBoot</span> "
            f"<span style='font-size: 11px; font-weight: 600; color: #7d8590;'>{__version__}</span>",
            self.header_bar,
        )
        app_title.setTextFormat(Qt.TextFormat.RichText)
        app_title.setObjectName("appTitle")
        app_title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_vbox.addWidget(app_title)

        app_desc = QLabel("OS Reboot Utility", self.header_bar)
        app_desc.setObjectName("appSubtitle")
        app_desc.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        title_vbox.addWidget(app_desc)
        header.addLayout(title_vbox, stretch=1)

        self.help_btn = QPushButton("?", self.header_bar)
        self.help_btn.setObjectName("helpBtn")
        self.help_btn.setFixedSize(28, 28)
        self.help_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.help_btn.setToolTip("CLI Commands Reference")
        self.help_btn.clicked.connect(self._show_cli_help)
        header.addWidget(self.help_btn, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.refresh_btn = QPushButton("Refresh", self.header_bar)
        self.refresh_btn.setObjectName("subtleBtn")
        self.refresh_btn.setFixedHeight(28)
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self._refresh)
        header.addWidget(self.refresh_btn, alignment=Qt.AlignmentFlag.AlignVCenter)

        header.addSpacing(4)
        header_divider = QFrame(self.header_bar)
        header_divider.setObjectName("headerDivider")
        header_divider.setFixedSize(1, 16)
        header.addWidget(header_divider, alignment=Qt.AlignmentFlag.AlignVCenter)
        header.addSpacing(2)

        self.minimize_btn = WindowControlButton("minimize", self.header_bar)
        self.minimize_btn.clicked.connect(self.showMinimized)
        header.addWidget(self.minimize_btn, alignment=Qt.AlignmentFlag.AlignVCenter)

        header.addSpacing(-6)

        self.close_btn = WindowControlButton("close", self.header_bar)
        self.close_btn.clicked.connect(self.close)
        header.addWidget(self.close_btn, alignment=Qt.AlignmentFlag.AlignVCenter)

        frame_layout.addWidget(self.header_bar)

        body = QWidget(self.window_frame)
        body.setObjectName("bodyContainer")
        main_layout = QVBoxLayout(body)
        main_layout.setContentsMargins(21, 4, 21, 19)
        main_layout.setSpacing(14)
        frame_layout.addWidget(body, stretch=1)

        self._frameless_ctrl = FramelessWindowController(
            window=self,
            frame=self.window_frame,
            drag_widget=self.header_bar,
            extra_resize_widgets=(body,),
            resizable=True,
        )

        # Notice banner if Windows is missing or for actions
        self.banner = QLabel(self)
        self.banner.setObjectName("statusBanner")
        self.banner.setVisible(False)
        self.banner.setWordWrap(True)
        self.banner.linkActivated.connect(self._on_banner_link)
        main_layout.addWidget(self.banner)

        # 2. Clean List of Entries with Distro Logos
        self.list_widget = QListWidget(self)
        self.list_widget.setObjectName("bootList")
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self._show_context_menu)
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        main_layout.addWidget(self.list_widget, stretch=1)

        # 3. Bottom Action Bar
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(12)
        bottom_row.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        one_click_layout = QHBoxLayout()
        one_click_layout.setSpacing(6)
        one_click_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.one_click_chk = QCheckBox("One-click reboot", self)
        self.one_click_chk.setObjectName("oneClickCheckbox")
        self.one_click_chk.setCursor(Qt.CursorShape.PointingHandCursor)
        self.one_click_chk.setChecked(bool(self.config.get("one_click_reboot", False)))
        self.one_click_chk.toggled.connect(self._on_one_click_toggled)
        one_click_layout.addWidget(self.one_click_chk)

        self.one_click_help_btn = QPushButton("?", self)
        self.one_click_help_btn.setObjectName("oneClickHelpBtn")
        self.one_click_help_btn.setFixedSize(18, 18)
        self.one_click_help_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.one_click_help_btn.clicked.connect(self._show_one_click_help)
        one_click_layout.addWidget(self.one_click_help_btn)

        bottom_row.addLayout(one_click_layout)

        bottom_row.addStretch()

        self.hidden_btn = QPushButton("Hidden", self)
        self.hidden_btn.setObjectName("hiddenPillBtn")
        self.hidden_btn.setFixedHeight(30)
        self.hidden_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hidden_btn.setToolTip("View and restore hidden boot entries")
        self.hidden_btn.clicked.connect(self._show_hidden_dialog)
        self.hidden_btn.setVisible(False)
        bottom_row.addWidget(self.hidden_btn)

        bottom_row.addStretch()

        self.reboot_btn = QPushButton("Reboot", self)
        self.reboot_btn.setObjectName("actionRebootBtn")
        self.reboot_btn.setFixedHeight(36)
        self.reboot_btn.setMinimumWidth(180)
        self.reboot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reboot_btn.clicked.connect(self._on_reboot_clicked)
        bottom_row.addWidget(self.reboot_btn)

        main_layout.addLayout(bottom_row)

    def _on_one_click_toggled(self, checked: bool):
        self.config = update_config({"one_click_reboot": checked})

    def _load_list(self):
        self.mgr.refresh()
        self.config = load_config()
        hidden_raw = self.config.get("hidden_entries", [])
        hidden_list = [str(x) for x in hidden_raw] if isinstance(hidden_raw, list) else []

        self.one_click_chk.blockSignals(True)
        self.one_click_chk.setChecked(bool(self.config.get("one_click_reboot", False)))
        self.one_click_chk.blockSignals(False)
        self.list_widget.clear()
        self.items_data.clear()

        # Update hidden button in header
        hidden_items = self.mgr.get_hidden_entries()
        if hidden_items:
            self.hidden_btn.setText(f"Hidden ({len(hidden_items)})")
            self.hidden_btn.setVisible(True)
        else:
            self.hidden_btn.setVisible(False)

        default_entry = self.mgr.get_firmware_default_entry()

        self._banner_timer.stop()
        self.banner.setVisible(False)
        self.current_undo_target = None

        default_row = 0
        visible_idx = 0

        # Add detected UEFI entries (skip hidden)
        for entry in self.mgr.entries:
            if is_entry_hidden(entry, hidden_list, is_firmware=False):
                continue

            is_current = (entry.entry_id == self.mgr.boot_current)
            is_default = (default_entry is not None and entry.entry_id == default_entry.entry_id)

            item = QListWidgetItem(self.list_widget)
            widget = OSListRowWidget(
                entry=entry,
                is_current=is_current,
                is_default=is_default,
                is_firmware_setup=False,
                parent=self.list_widget,
            )
            item.setSizeHint(widget.sizeHint())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, widget)

            self.items_data.append({
                "entry": entry,
                "is_firmware": False,
            })

            if is_default:
                default_row = visible_idx
            visible_idx += 1

        # Add UEFI Firmware Setup option if not hidden
        if not is_entry_hidden(None, hidden_list, is_firmware=True):
            fw_item = QListWidgetItem(self.list_widget)
            fw_widget = OSListRowWidget(
                entry=None,
                is_current=False,
                is_default=False,
                is_firmware_setup=True,
                parent=self.list_widget,
            )
            fw_item.setSizeHint(fw_widget.sizeHint())
            self.list_widget.addItem(fw_item)
            self.list_widget.setItemWidget(fw_item, fw_widget)
            self.items_data.append({
                "entry": None,
                "is_firmware": True,
            })

        if self.items_data:
            if default_row >= len(self.items_data):
                default_row = 0
            self.list_widget.setCurrentRow(default_row)
            self.list_widget.setFocus()

    def _get_selected_data(self) -> dict | None:
        row = self.list_widget.currentRow()
        if 0 <= row < len(self.items_data):
            return self.items_data[row]
        return None

    def _on_selection_changed(self, current: QListWidgetItem | None, previous: QListWidgetItem | None):
        data = self._get_selected_data()
        if not data:
            self.reboot_btn.setEnabled(False)
            self.reboot_btn.setText("Reboot")
            return

        self.reboot_btn.setEnabled(True)
        if data["is_firmware"]:
            self.reboot_btn.setText("Reboot to BIOS Setup")
        else:
            entry: BootEntry | None = data["entry"]
            if entry is not None:
                self.reboot_btn.setText(f"Reboot into {entry.title}")

    def _on_item_clicked(self, item: QListWidgetItem):
        if self.one_click_chk.isChecked():
            self._on_reboot_clicked()

    def _on_item_double_clicked(self, item: QListWidgetItem):
        if not self.one_click_chk.isChecked():
            self._on_reboot_clicked()

    def _refresh(self):
        self._load_list()

    def _show_cli_help(self):
        dlg = CliHelpDialog(self.mgr, self)
        dlg.exec()

    def _show_one_click_help(self):
        dlg = OneClickHelpDialog(self)
        dlg.exec()

    def _execute_reboot_for_data(self, data: dict):
        if self._reboot_in_progress:
            return
        is_firmware = bool(data.get("is_firmware"))
        entry: BootEntry | None = data.get("entry")
        if not is_firmware and entry is None:
            return

        self._reboot_in_progress = True
        try:
            if is_firmware:
                success, msg = execute_reboot(firmware_setup=True, dry_run=False)
                if not success:
                    ErrorDialog.show_error(self, "Reboot Error", msg)
            elif entry is not None:
                success, msg = set_bootnext(entry.entry_id, dry_run=False)
                if not success:
                    ErrorDialog.show_error(self, "BootNext Error", msg)
                    return
                success, msg = execute_reboot(firmware_setup=False, dry_run=False)
                if not success:
                    cleared, clear_msg = clear_bootnext(dry_run=False)
                    rollback_note = f"\n\n{clear_msg}" if cleared else f"\n\nWarning: BootNext may remain set ({clear_msg})."
                    ErrorDialog.show_error(self, "Reboot Error", f"{msg}{rollback_note}")
        finally:
            self._reboot_in_progress = False

    def _on_reboot_clicked(self):
        data = self._get_selected_data()
        if not data:
            return
        self._execute_reboot_for_data(data)

    def _hide_status_banner(self):
        self.banner.setVisible(False)
        self.current_undo_target = None

    def _show_status_message(self, text: str, is_error: bool = False, undo_target: str | None = None):
        color = "#f85149" if is_error else "#58a6ff"
        border = "#da3633" if is_error else "#1f6feb"
        bg = "#161b22"
        self.banner.setStyleSheet(
            f"background-color: {bg}; color: {color}; border: 1px solid {border}; border-radius: 6px; padding: 6px 12px; font-size: 11px;"
        )
        safe_text = html.escape(text)
        if undo_target:
            self.current_undo_target = undo_target
            full_html = (
                f"{safe_text} "
                f"<a href='#undo' style='color: #ea580c; font-weight: bold; text-decoration: underline; margin-left: 8px;'>Undo</a>"
            )
            self.banner.setText(full_html)
        else:
            self.current_undo_target = None
            self.banner.setText(safe_text)
        self.banner.setVisible(True)
        self._banner_timer.start(5000)

    def _on_banner_link(self, link: str):
        if link == "#undo" and self.current_undo_target:
            target = self.current_undo_target
            self.current_undo_target = None
            self._banner_timer.stop()
            unhide_entry(target, self.mgr)
            self._load_list()
            self._show_status_message("Restored entry to list.")

    def _hide_entry_action(self, target: str, display_name: str):
        success, msg = hide_entry(target, self.mgr)
        if success:
            self._load_list()
            self._show_status_message(f"Hidden '{display_name}'.", undo_target=target)
        else:
            self._show_status_message(msg, is_error=True)

    def _show_hidden_dialog(self):
        dlg = HiddenEntriesDialog(self.mgr, self)
        dlg.exec()

    def _create_shortcut(self, title: str, slug: str, icon_path: Path, target: str):
        success, res = create_os_shortcut(title, slug, str(icon_path.resolve()), target=target)
        if success:
            shortcut_name = f"Reboot into {simplify_os_name(title)}"
            if target == "desktop":
                loc = "Desktop"
            elif self.de == "gnome":
                loc = "Application Menu (searchable in GNOME Dash)"
            else:
                loc = "Application Menu"
            self._show_status_message(f"Created shortcut '{shortcut_name}' in your {loc}.")
        else:
            self._show_status_message(f"Error creating shortcut: {res}", is_error=True)

    def _copy_hotkey_command(self, slug: str):
        cmd = f"nboot {slug} -y"
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(cmd)
            if self.de == "gnome":
                guide = "assign this in GNOME Settings -> Keyboard -> Custom Shortcuts."
            elif self.de == "kde":
                guide = "assign this in KDE System Settings -> Shortcuts."
            elif self.de == "hyprland":
                guide = f"bind this in ~/.config/hypr/hyprland.conf (e.g. exec, {cmd})."
            else:
                guide = "assign this in your Keyboard Shortcuts settings."
            self._show_status_message(f"Copied '{cmd}' to clipboard - {guide}")

    def _show_context_menu(self, pos: QPoint):
        item = self.list_widget.itemAt(pos)
        if not item:
            return

        row = self.list_widget.row(item)
        if not (0 <= row < len(self.items_data)):
            return

        self.list_widget.setCurrentRow(row)

        data = self.items_data[row]
        is_firmware = bool(data.get("is_firmware"))
        entry: BootEntry | None = data.get("entry")

        if is_firmware:
            target_title = "UEFI Firmware Setup"
            slug = "uefi"
        elif entry is not None:
            target_title = entry.title
            slug = entry.slugs[0] if entry.slugs else entry.entry_id.lower()
        else:
            return

        icon_path = resolve_distro_icon_path(entry, is_firmware=is_firmware)

        menu = QMenu(self)

        desktop_act = menu.addAction("Create Desktop Shortcut")
        if desktop_act is not None:
            desktop_act.triggered.connect(lambda: self._create_shortcut(target_title, slug, icon_path, "desktop"))

        app_menu_label = "Add to Application Menu (Pin to Dash)" if self.de == "gnome" else "Add to Application Menu"
        app_menu_act = menu.addAction(app_menu_label)
        if app_menu_act is not None:
            app_menu_act.triggered.connect(lambda: self._create_shortcut(target_title, slug, icon_path, "applications"))

        menu.addSeparator()

        copy_act = menu.addAction("Copy CLI Command")
        if copy_act is not None:
            copy_act.triggered.connect(lambda: self._copy_hotkey_command(slug))

        menu.addSeparator()

        if is_firmware:
            hide_target = "uefi_setup"
            can_hide = True
            hide_label = "Hide UEFI Setup"
        elif entry is not None:
            hide_target = entry.entry_id
            can_hide = (entry.entry_id != self.mgr.boot_current)
            hide_label = f"Hide '{simplify_os_name(entry.title)}'"
        else:
            return

        if can_hide:
            hide_act = menu.addAction(hide_label)
            if hide_act is not None:
                hide_act.triggered.connect(lambda: self._hide_entry_action(hide_target, target_title))
        else:
            cant_hide_act = menu.addAction("Cannot Hide Active Booted OS")
            if cant_hide_act is not None:
                cant_hide_act.setEnabled(False)

        hidden_items = self.mgr.get_hidden_entries()
        if hidden_items:
            menu.addSeparator()
            manage_act = menu.addAction(f"Manage Hidden Entries ({len(hidden_items)})...")
            if manage_act is not None:
                manage_act.triggered.connect(self._show_hidden_dialog)

        menu.exec(self.list_widget.mapToGlobal(pos))

    def _apply_global_theme(self):
        self.setStyleSheet("""
            QWidget#nextBootRoot {
                background: transparent;
                border: none;
            }
            QWidget {
                color: #c9d1d9;
                font-family: system-ui, -apple-system, sans-serif;
            }
            QFrame#windowFrame {
                background-color: #0d1117;
                border: 1px solid #30363d;
                border-radius: 10px;
            }
            QToolTip {
                background-color: #21262d;
                color: #f0f6fc;
                border: 1px solid #484f58;
                border-radius: 4px;
                padding: 3px 6px;
            }
            QWidget#headerBar, QWidget#bodyContainer {
                background: transparent;
                border: none;
            }
            QFrame#headerDivider {
                background-color: #30363d;
                border: none;
            }
            QLabel {
                background: transparent;
                border: none;
            }
            QLabel#appTitle {
                color: #f0f6fc;
                font-size: 16px;
                font-weight: bold;
            }
            QLabel#appSubtitle {
                color: #7d8590;
                font-size: 11px;
            }
            QLabel#statusBanner {
                background-color: #21262d;
                color: #d29922;
                border: 1px solid #30363d;
                padding: 8px 12px;
                border-radius: 6px;
                font-size: 11px;
            }
            QListWidget#bootList {
                background-color: #161b22;
                border: 1px solid #30363d;
                border-radius: 6px;
                padding: 4px;
                outline: none;
            }
            QListWidget#bootList::item {
                background-color: #161b22;
                border: 1px solid transparent;
                border-radius: 4px;
                margin-bottom: 2px;
            }
            QListWidget#bootList::item:hover {
                background-color: #21262d;
            }
            QListWidget#bootList::item:selected {
                background-color: #21262d;
                border: 1px solid #484f58;
            }
            QPushButton#subtleBtn {
                background-color: #21262d;
                color: #c9d1d9;
                font-size: 11px;
                border-radius: 6px;
                padding: 6px 12px;
                border: 1px solid #30363d;
            }
            QPushButton#subtleBtn:hover {
                background-color: #30363d;
                color: #f0f6fc;
            }
            QPushButton#helpBtn {
                background-color: #21262d;
                color: #c9d1d9;
                font-size: 13px;
                font-weight: bold;
                border-radius: 6px;
                border: 1px solid #30363d;
            }
            QPushButton#helpBtn:hover {
                background-color: #30363d;
                color: #f0f6fc;
                border: 1px solid #484f58;
            }
            QPushButton#helpBtn:pressed {
                background-color: #161b22;
            }
            QPushButton#oneClickHelpBtn {
                background-color: #21262d;
                color: #8b949e;
                font-size: 11px;
                font-weight: bold;
                border-radius: 9px;
                border: 1px solid #30363d;
            }
            QPushButton#oneClickHelpBtn:hover {
                background-color: #30363d;
                color: #f0f6fc;
                border: 1px solid #484f58;
            }
            QPushButton#oneClickHelpBtn:pressed {
                background-color: #161b22;
            }
            QPushButton#hiddenPillBtn {
                background-color: #21262d;
                color: #8b949e;
                font-size: 11px;
                font-weight: 500;
                border-radius: 6px;
                padding: 4px 14px;
                border: 1px solid #30363d;
            }
            QPushButton#hiddenPillBtn:hover {
                background-color: #30363d;
                color: #c9d1d9;
                border: 1px solid #484f58;
            }
            QPushButton#hiddenPillBtn:pressed {
                background-color: #161b22;
                color: #f0f6fc;
            }
            QPushButton#actionRebootBtn {
                background-color: #21262d;
                color: #f0f6fc;
                font-size: 12px;
                font-weight: bold;
                border-radius: 6px;
                padding: 8px 18px;
                border: 1px solid #484f58;
            }
            QPushButton#actionRebootBtn:hover {
                background-color: #30363d;
                border: 1px solid #6e7681;
            }
            QPushButton#actionRebootBtn:pressed {
                background-color: #161b22;
            }
            QCheckBox#oneClickCheckbox {
                color: #7d8590;
                font-size: 11px;
                spacing: 8px;
                background: transparent;
            }
            QCheckBox#oneClickCheckbox:hover {
                color: #c9d1d9;
            }
            QCheckBox#oneClickCheckbox::indicator {
                width: 15px;
                height: 15px;
                border-radius: 4px;
                border: 1px solid #484f58;
                background-color: #21262d;
            }
            QCheckBox#oneClickCheckbox::indicator:hover {
                border: 1px solid #6e7681;
                background-color: #30363d;
            }
            QCheckBox#oneClickCheckbox::indicator:checked {
                background-color: #ea580c;
                border: 1px solid #fb923c;
                image: url(""" + str(ASSETS_DIR / "checkmark.svg") + """);
            }
            QScrollBar:vertical {
                background-color: transparent;
                width: 10px;
                margin: 4px 2px 4px 2px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background-color: #484f58;
                min-height: 28px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #6e7681;
            }
            QScrollBar::handle:vertical:pressed {
                background-color: #8b949e;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                background: none;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
            QScrollBar:horizontal {
                background-color: transparent;
                height: 10px;
                margin: 2px 4px 2px 4px;
                border: none;
            }
            QScrollBar::handle:horizontal {
                background-color: #484f58;
                min-width: 28px;
                border-radius: 3px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #6e7681;
            }
            QScrollBar::handle:horizontal:pressed {
                background-color: #8b949e;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
                background: none;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: none;
            }
            QMenu {
                background-color: #282e38;
                color: #f0f6fc;
                border: 1px solid #484f58;
                border-radius: 6px;
                padding: 4px;
            }
            QMenu::item {
                background-color: transparent;
                padding: 6px 14px 6px 10px;
                border-radius: 4px;
                font-size: 11px;
            }
            QMenu::item:selected {
                background-color: #38414e;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background-color: #3e4756;
                margin: 3px 4px;
            }
        """)


def launch_gui():
    os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
    if os.environ.get("WAYLAND_DISPLAY") and "QT_QPA_PLATFORM" not in os.environ:
        os.environ["QT_QPA_PLATFORM"] = "wayland;xcb"

    inst = QApplication.instance()
    app = inst if isinstance(inst, QApplication) else QApplication(sys.argv)
    app.setApplicationName("NextBoot")
    app.setDesktopFileName("nextboot")
    icon_path = ASSETS_DIR / "app_icon.svg"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    window = NextBootWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    launch_gui()
