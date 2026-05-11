#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║                    OTS TRANSLATE v2.0                        ║
║         Instant English → Arabic Translation                ║
║         Press Ctrl+Alt+T to translate selected text          ║
╚══════════════════════════════════════════════════════════════╝

A professional, fast translation tool for Linux (X11).
Captures selected text and instantly translates it.
Works with PDFs, browsers, text editors, and any application.
"""

import sys
import os
import subprocess
import threading
import signal
import time
import json
from pathlib import Path

# Pre-import translator at module level for speed
try:
    from deep_translator import GoogleTranslator
    _TRANSLATOR_AVAILABLE = True
except ImportError:
    _TRANSLATOR_AVAILABLE = False

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QHBoxLayout,
    QSystemTrayIcon, QMenu, QAction, QTextEdit, QPushButton, QFrame,
    QSizePolicy, QScrollArea
)
from PyQt5.QtCore import (
    Qt, QTimer, QPoint, QPropertyAnimation, QEasingCurve, QSize,
    pyqtSignal, QObject, QThread, QRect, QEvent, pyqtProperty,
    QParallelAnimationGroup, QSequentialAnimationGroup
)
from PyQt5.QtGui import (
    QFont, QColor, QPainter, QPainterPath, QLinearGradient, QRadialGradient,
    QBrush, QPen, QIcon, QPixmap, QCursor, QFontDatabase, QKeySequence,
    QPalette
)

# ══════════════════════════════════════════════════════════════
# CONSTANTS & CONFIGURATION
# ══════════════════════════════════════════════════════════════

APP_NAME = "OTS Translate"
APP_VERSION = "2.0"
CONFIG_DIR = os.path.expanduser("~/.config/ots_translate")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

# Maximum chars per translation chunk (Google Translate limit is ~5000)
CHUNK_SIZE = 4500

# Color palette - Premium dark theme
COLORS = {
    "bg_primary": "#0f0f1a",
    "bg_secondary": "#1a1a2e",
    "bg_card": "#16213e",
    "bg_popup": "#1a1a2e",
    "accent_1": "#0ea5e9",       # Sky blue
    "accent_2": "#6366f1",       # Indigo
    "accent_3": "#8b5cf6",       # Purple
    "accent_4": "#06b6d4",       # Cyan
    "gradient_start": "#0ea5e9",
    "gradient_end": "#8b5cf6",
    "text_primary": "#f1f5f9",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
    "border": "#334155",
    "success": "#22c55e",
    "error": "#ef4444",
    "warning": "#f59e0b",
    "shadow": "rgba(0, 0, 0, 0.4)",
}

# Popup size presets
SIZE_PRESETS = {
    "small":  {"width": 400, "height": 350},
    "medium": {"width": 550, "height": 480},
    "large":  {"width": 750, "height": 650},
}

DEFAULT_CONFIG = {
    "source_lang": "en",
    "target_lang": "ar",
    "shortcut": "ctrl+alt+t",
    "auto_copy": False,
    "popup_duration": 8000,  # ms
    "popup_opacity": 0.97,
    "font_size": 16,
    "show_original": True,
    "translation_service": "google",
    "popup_size": "medium",       # small / medium / large / custom
    "popup_width": 550,
    "popup_height": 480,
}


# ══════════════════════════════════════════════════════════════
# CONFIGURATION MANAGER
# ══════════════════════════════════════════════════════════════

class ConfigManager:
    """Manages application configuration."""

    def __init__(self):
        self.config = DEFAULT_CONFIG.copy()
        self._load()

    def _load(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r') as f:
                    saved = json.load(f)
                    self.config.update(saved)
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_FILE, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception:
            pass

    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value
        self.save()


# ══════════════════════════════════════════════════════════════
# TRANSLATION ENGINE
# ══════════════════════════════════════════════════════════════

def _split_text_into_chunks(text, max_chunk=CHUNK_SIZE):
    """Split text into chunks for translation, trying to break at sentence/paragraph boundaries."""
    if len(text) <= max_chunk:
        return [text]

    chunks = []
    remaining = text

    while remaining:
        if len(remaining) <= max_chunk:
            chunks.append(remaining)
            break

        # Try to find a good break point: paragraph, sentence, then word boundary
        chunk = remaining[:max_chunk]
        break_point = -1

        # Try paragraph break first
        for sep in ['\n\n', '\n', '. ', '؟ ', '! ', '? ', '; ', ', ', ' ']:
            pos = chunk.rfind(sep)
            if pos > max_chunk * 0.3:  # Don't break too early
                break_point = pos + len(sep)
                break

        if break_point <= 0:
            break_point = max_chunk

        chunks.append(remaining[:break_point])
        remaining = remaining[break_point:]

    return chunks


class TranslationWorker(QThread):
    """Background thread for translation to keep UI responsive.
    Supports chunked translation for large texts."""
    finished = pyqtSignal(str, str, str)  # original, translated, source_lang
    error = pyqtSignal(str)
    progress = pyqtSignal(int, int)  # current_chunk, total_chunks

    def __init__(self, text, source_lang, target_lang):
        super().__init__()
        self.text = text
        self.source_lang = source_lang
        self.target_lang = target_lang

    def run(self):
        try:
            if not _TRANSLATOR_AVAILABLE:
                self.error.emit("deep_translator not installed. Run: pip install deep-translator")
                return

            translator = GoogleTranslator(
                source=self.source_lang,
                target=self.target_lang
            )

            chunks = _split_text_into_chunks(self.text)
            total = len(chunks)
            translated_parts = []

            for i, chunk in enumerate(chunks):
                self.progress.emit(i + 1, total)
                result = translator.translate(chunk)
                if result:
                    translated_parts.append(result)
                else:
                    translated_parts.append("")

            full_translation = "".join(translated_parts)

            if full_translation.strip():
                self.finished.emit(self.text, full_translation, self.source_lang)
            else:
                self.error.emit("Translation returned empty result")

        except Exception as e:
            self.error.emit(str(e))


class TranslationEngine:
    """Manages translation requests with caching."""

    def __init__(self, config):
        self.config = config
        self._cache = {}  # Simple cache for repeated translations

    def translate(self, text, callback_success, callback_error, callback_progress=None):
        """Start translation in background thread."""
        text = text.strip()
        if not text:
            callback_error("No text selected")
            return None

        # Check cache
        cache_key = f"{text}:{self.config.get('source_lang')}:{self.config.get('target_lang')}"
        if cache_key in self._cache:
            callback_success(text, self._cache[cache_key], self.config.get('source_lang'))
            return None

        worker = TranslationWorker(
            text,
            self.config.get('source_lang', 'en'),
            self.config.get('target_lang', 'ar')
        )

        def on_success(original, translated, src):
            self._cache[cache_key] = translated
            callback_success(original, translated, src)

        worker.finished.connect(on_success)
        worker.error.connect(callback_error)
        if callback_progress:
            worker.progress.connect(callback_progress)
        worker.start()
        return worker


# ══════════════════════════════════════════════════════════════
# TEXT CAPTURE (X11 PRIMARY SELECTION) - FAST
# ══════════════════════════════════════════════════════════════

class TextCapture:
    """Captures selected text from any application using X11 PRIMARY selection.
    Optimized for speed with short timeouts."""

    @staticmethod
    def get_selected_text():
        """Get the currently selected text from any application."""
        # Try fastest method first (xclip primary)
        methods = [
            TextCapture._xclip_primary,
            TextCapture._xsel_primary,
            TextCapture._xclip_clipboard,
        ]

        for method in methods:
            try:
                text = method()
                if text and text.strip():
                    return text.strip()
            except Exception:
                continue

        return None

    @staticmethod
    def _xclip_primary():
        result = subprocess.run(
            ['xclip', '-selection', 'primary', '-o'],
            capture_output=True, text=True, timeout=0.5
        )
        return result.stdout if result.returncode == 0 else None

    @staticmethod
    def _xsel_primary():
        result = subprocess.run(
            ['xsel', '--primary', '--output'],
            capture_output=True, text=True, timeout=0.5
        )
        return result.stdout if result.returncode == 0 else None

    @staticmethod
    def _xclip_clipboard():
        result = subprocess.run(
            ['xclip', '-selection', 'clipboard', '-o'],
            capture_output=True, text=True, timeout=0.5
        )
        return result.stdout if result.returncode == 0 else None

    @staticmethod
    def copy_to_clipboard(text):
        """Copy text to system clipboard."""
        try:
            process = subprocess.Popen(
                ['xclip', '-selection', 'clipboard'],
                stdin=subprocess.PIPE
            )
            process.communicate(text.encode('utf-8'), timeout=1)
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════
# GLOBAL HOTKEY LISTENER
# ══════════════════════════════════════════════════════════════

class HotkeySignals(QObject):
    """Qt signals for the hotkey listener."""
    triggered = pyqtSignal()


class HotkeyListener(threading.Thread):
    """Listens for global keyboard shortcuts using pynput.
    Robust detection of Ctrl+Alt+T using multiple methods."""

    def __init__(self):
        super().__init__(daemon=True)
        self.signals = HotkeySignals()
        self._running = True

    def run(self):
        try:
            from pynput import keyboard

            # Track modifier state
            ctrl_pressed = False
            alt_pressed = False

            def on_press(key):
                nonlocal ctrl_pressed, alt_pressed
                try:
                    # Track modifiers
                    if key in (keyboard.Key.ctrl_l, keyboard.Key.ctrl_r):
                        ctrl_pressed = True
                        return
                    if key in (keyboard.Key.alt_l, keyboard.Key.alt_r,
                               keyboard.Key.alt_gr):
                        alt_pressed = True
                        return

                    # Check for 'T' key - use multiple detection methods
                    is_t = False

                    # Method 1: char attribute
                    if hasattr(key, 'char') and key.char is not None:
                        if key.char.lower() == 't':
                            is_t = True

                    # Method 2: vk (virtual key code) - 't' is 116, 'T' is 84
                    if not is_t and hasattr(key, 'vk') and key.vk is not None:
                        if key.vk == 116 or key.vk == 84:  # 't' or 'T'
                            is_t = True

                    # Method 3: KeyCode with value
                    if not is_t:
                        try:
                            kc = keyboard.KeyCode.from_char('t')
                            if key == kc:
                                is_t = True
                        except Exception:
                            pass

                    if is_t and ctrl_pressed and alt_pressed:
                        self.signals.triggered.emit()

                except Exception:
                    pass

            def on_release(key):
                nonlocal ctrl_pressed, alt_pressed
                try:
                    if key in (keyboard.Key.ctrl_l, keyboard.Key.ctrl_r):
                        ctrl_pressed = False
                    elif key in (keyboard.Key.alt_l, keyboard.Key.alt_r,
                                 keyboard.Key.alt_gr):
                        alt_pressed = False
                except Exception:
                    pass

            with keyboard.Listener(
                on_press=on_press,
                on_release=on_release
            ) as listener:
                listener.join()

        except Exception as e:
            print(f"Hotkey listener error: {e}")

    def stop(self):
        self._running = False


# ══════════════════════════════════════════════════════════════
# ANIMATED POPUP WINDOW - SCROLLABLE FOR LARGE TEXT
# ══════════════════════════════════════════════════════════════

class TranslationPopup(QWidget):
    """Beautiful animated popup showing translation results.
    Supports scrollable content for large translations.
    Resizable via edge/corner drag and size-preset buttons.
    Movable via header-bar drag."""

    # Edge resize constants
    EDGE_MARGIN = 8  # px from border that triggers resize cursor

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = None
        self._opacity = 0.0
        self._hide_timer = QTimer()
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._start_fade_out)
        self._animation = None
        self._worker = None  # Keep reference to translation worker

        # Drag-to-move state
        self._drag_active = False
        self._drag_start_pos = None

        # Edge resize state
        self._resize_active = False
        self._resize_edge = None       # e.g. "left", "top-right", etc.
        self._resize_start_pos = None
        self._resize_start_geo = None

        self._setup_ui()
        self._setup_window()

    def _setup_window(self):
        """Configure window properties."""
        self.setWindowFlags(
            Qt.Tool |
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMinimumSize(320, 250)
        self.setMaximumSize(1200, 900)
        self.setMouseTracking(True)

    def _setup_ui(self):
        """Build the popup UI with scrollable content."""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 12)

        # Container widget for styling
        self.container = QFrame()
        self.container.setObjectName("popupContainer")

        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(20, 16, 20, 16)
        container_layout.setSpacing(12)

        # ── Header (drag area) ──
        self.header_widget = QWidget()
        self.header_widget.setObjectName("headerWidget")
        self.header_widget.setCursor(Qt.OpenHandCursor)
        header_layout = QHBoxLayout(self.header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        # App icon/indicator
        self.indicator = QLabel("⚡")
        self.indicator.setFont(QFont("Segoe UI Emoji", 14))

        self.header_label = QLabel("OTS Translate")
        self.header_label.setObjectName("headerLabel")
        header_font = QFont("Inter", 10)
        header_font.setWeight(QFont.Weight(600))
        self.header_label.setFont(header_font)

        # Language badge
        self.lang_badge = QLabel("EN → AR")
        self.lang_badge.setObjectName("langBadge")
        self.lang_badge.setFont(QFont("Inter", 9))

        header_layout.addWidget(self.indicator)
        header_layout.addWidget(self.header_label)
        header_layout.addWidget(self.lang_badge)
        header_layout.addStretch()

        # ── Size preset buttons ──
        size_btn_font = QFont("Inter", 8)
        size_btn_font.setWeight(QFont.Weight(700))

        self.size_small_btn = QPushButton("S")
        self.size_small_btn.setObjectName("sizeBtn")
        self.size_small_btn.setFixedSize(26, 26)
        self.size_small_btn.setFont(size_btn_font)
        self.size_small_btn.setCursor(Qt.PointingHandCursor)
        self.size_small_btn.setToolTip("Small size")
        self.size_small_btn.clicked.connect(lambda: self._apply_size_preset("small"))

        self.size_medium_btn = QPushButton("M")
        self.size_medium_btn.setObjectName("sizeBtn")
        self.size_medium_btn.setFixedSize(26, 26)
        self.size_medium_btn.setFont(size_btn_font)
        self.size_medium_btn.setCursor(Qt.PointingHandCursor)
        self.size_medium_btn.setToolTip("Medium size")
        self.size_medium_btn.clicked.connect(lambda: self._apply_size_preset("medium"))

        self.size_large_btn = QPushButton("L")
        self.size_large_btn.setObjectName("sizeBtn")
        self.size_large_btn.setFixedSize(26, 26)
        self.size_large_btn.setFont(size_btn_font)
        self.size_large_btn.setCursor(Qt.PointingHandCursor)
        self.size_large_btn.setToolTip("Large size")
        self.size_large_btn.clicked.connect(lambda: self._apply_size_preset("large"))

        header_layout.addWidget(self.size_small_btn)
        header_layout.addWidget(self.size_medium_btn)
        header_layout.addWidget(self.size_large_btn)

        # Spacer
        spacer = QLabel("│")
        spacer.setStyleSheet(f"color: {COLORS['border']}; font-size: 14px;")
        header_layout.addWidget(spacer)

        # Copy button
        self.copy_btn = QPushButton("📋")
        self.copy_btn.setObjectName("copyBtn")
        self.copy_btn.setFixedSize(28, 28)
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.setToolTip("Copy translation")
        self.copy_btn.clicked.connect(self._copy_translation)

        # Close button
        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(self.hide_popup)

        header_layout.addWidget(self.copy_btn)
        header_layout.addWidget(self.close_btn)

        container_layout.addWidget(self.header_widget)

        # ── Separator ──
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setObjectName("separator")
        container_layout.addWidget(separator)

        # ── Scrollable content area ──
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("scrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll_area.setFrameShape(QFrame.NoFrame)

        scroll_widget = QWidget()
        scroll_widget.setObjectName("scrollWidget")
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(10)

        # ── Original text (optional) ──
        self.original_label = QLabel("Original:")
        self.original_label.setObjectName("sectionLabel")
        self.original_label.setFont(QFont("Inter", 9))
        scroll_layout.addWidget(self.original_label)

        self.original_text = QTextEdit()
        self.original_text.setObjectName("originalText")
        self.original_text.setFont(QFont("Inter", 12))
        self.original_text.setReadOnly(True)
        self.original_text.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.original_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.original_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        scroll_layout.addWidget(self.original_text)

        # ── Translation ──
        self.translation_label = QLabel("Translation:")
        self.translation_label.setObjectName("sectionLabel")
        self.translation_label.setFont(QFont("Inter", 9))
        scroll_layout.addWidget(self.translation_label)

        self.translation_text = QTextEdit()
        self.translation_text.setObjectName("translationText")
        trans_font = QFont("Inter", 16)
        trans_font.setWeight(QFont.Weight(600))
        self.translation_text.setFont(trans_font)
        self.translation_text.setReadOnly(True)
        self.translation_text.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.translation_text.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.translation_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        # RTL alignment for Arabic
        self.translation_text.document().setDefaultTextOption(
            __import__('PyQt5.QtGui', fromlist=['QTextOption']).QTextOption(Qt.AlignRight)
        )
        scroll_layout.addWidget(self.translation_text)

        scroll_layout.addStretch()
        self.scroll_area.setWidget(scroll_widget)
        container_layout.addWidget(self.scroll_area)

        # ── Loading indicator ──
        self.loading_label = QLabel("⏳ Translating...")
        self.loading_label.setObjectName("loadingLabel")
        self.loading_label.setFont(QFont("Inter", 11))
        self.loading_label.setAlignment(Qt.AlignCenter)
        self.loading_label.hide()
        container_layout.addWidget(self.loading_label)

        # ── Error label ──
        self.error_label = QLabel()
        self.error_label.setObjectName("errorLabel")
        self.error_label.setFont(QFont("Inter", 10))
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        container_layout.addWidget(self.error_label)

        # ── Status bar ──
        self.status_label = QLabel()
        self.status_label.setObjectName("statusLabel")
        self.status_label.setFont(QFont("Inter", 8))
        container_layout.addWidget(self.status_label)

        main_layout.addWidget(self.container)

        # Apply styles
        self._apply_styles()

    def _apply_styles(self):
        """Apply premium dark theme styles."""
        self.setStyleSheet(f"""
            #popupContainer {{
                background-color: {COLORS['bg_popup']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}

            #headerWidget {{
                background: transparent;
            }}

            #headerLabel {{
                color: {COLORS['accent_1']};
                letter-spacing: 0.5px;
            }}

            #langBadge {{
                color: {COLORS['text_muted']};
                background-color: rgba(14, 165, 233, 0.15);
                border: 1px solid rgba(14, 165, 233, 0.3);
                border-radius: 8px;
                padding: 2px 8px;
            }}

            #sizeBtn {{
                background-color: rgba(255, 255, 255, 0.06);
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                color: {COLORS['text_muted']};
                font-size: 10px;
            }}

            #sizeBtn:hover {{
                background-color: rgba(14, 165, 233, 0.25);
                border-color: {COLORS['accent_1']};
                color: {COLORS['accent_1']};
            }}

            #copyBtn, #closeBtn {{
                background-color: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                color: {COLORS['text_secondary']};
                font-size: 12px;
            }}

            #copyBtn:hover {{
                background-color: rgba(14, 165, 233, 0.2);
                border-color: {COLORS['accent_1']};
                color: {COLORS['accent_1']};
            }}

            #closeBtn:hover {{
                background-color: rgba(239, 68, 68, 0.2);
                border-color: {COLORS['error']};
                color: {COLORS['error']};
            }}

            #separator {{
                color: {COLORS['border']};
                background-color: {COLORS['border']};
                max-height: 1px;
                border: none;
            }}

            #sectionLabel {{
                color: {COLORS['text_muted']};
                letter-spacing: 0.8px;
                text-transform: uppercase;
                margin-top: 4px;
            }}

            #originalText {{
                color: {COLORS['text_secondary']};
                padding: 8px 12px;
                background-color: rgba(255, 255, 255, 0.03);
                border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 0.05);
            }}

            #translationText {{
                color: {COLORS['text_primary']};
                padding: 12px 16px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(14, 165, 233, 0.08),
                    stop:1 rgba(139, 92, 246, 0.08));
                border-radius: 10px;
                border: 1px solid rgba(14, 165, 233, 0.15);
            }}

            #scrollArea {{
                background: transparent;
                border: none;
            }}

            #scrollWidget {{
                background: transparent;
            }}

            QScrollBar:vertical {{
                background: rgba(255, 255, 255, 0.02);
                width: 8px;
                border-radius: 4px;
                margin: 2px;
            }}

            QScrollBar::handle:vertical {{
                background: rgba(14, 165, 233, 0.3);
                border-radius: 4px;
                min-height: 30px;
            }}

            QScrollBar::handle:vertical:hover {{
                background: rgba(14, 165, 233, 0.5);
            }}

            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}

            #loadingLabel {{
                color: {COLORS['accent_4']};
                padding: 16px;
            }}

            #errorLabel {{
                color: {COLORS['error']};
                padding: 8px 12px;
                background-color: rgba(239, 68, 68, 0.1);
                border-radius: 8px;
                border: 1px solid rgba(239, 68, 68, 0.2);
            }}

            #statusLabel {{
                color: {COLORS['text_muted']};
                font-style: italic;
            }}

            #resizeGrip {{
                background: transparent;
            }}
        """)

    # ── Size preset methods ──

    def _apply_size_preset(self, preset_name):
        """Apply a named size preset (small/medium/large) and persist."""
        preset = SIZE_PRESETS.get(preset_name)
        if not preset:
            return
        w, h = preset["width"], preset["height"]
        geo = self.geometry()
        self.setGeometry(geo.x(), geo.y(), w, h)
        if self.config:
            self.config.set("popup_size", preset_name)
            self.config.set("popup_width", w)
            self.config.set("popup_height", h)
        self._update_size_btn_highlight(preset_name)

    def _update_size_btn_highlight(self, active_preset):
        """Highlight the active size button."""
        for btn, name in [(self.size_small_btn, "small"),
                          (self.size_medium_btn, "medium"),
                          (self.size_large_btn, "large")]:
            if name == active_preset:
                btn.setStyleSheet(f"""
                    background-color: rgba(14, 165, 233, 0.35);
                    border: 1px solid {COLORS['accent_1']};
                    border-radius: 6px;
                    color: {COLORS['accent_1']};
                    font-size: 10px;
                    font-weight: 700;
                """)
            else:
                btn.setStyleSheet("")  # reset to default from parent stylesheet

    def _get_saved_size(self):
        """Return (width, height) from saved config."""
        if self.config:
            w = self.config.get("popup_width", 550)
            h = self.config.get("popup_height", 480)
            return int(w), int(h)
        return 550, 480

    # ── Edge resize helpers ──

    def _edge_at(self, pos):
        """Determine which edge(s) the given local position is near.
        Returns a string like 'left', 'top-right', etc., or None."""
        m = self.EDGE_MARGIN
        r = self.rect()
        edges = []
        if pos.y() <= m:
            edges.append("top")
        if pos.y() >= r.height() - m:
            edges.append("bottom")
        if pos.x() <= m:
            edges.append("left")
        if pos.x() >= r.width() - m:
            edges.append("right")
        return "-".join(edges) if edges else None

    def _cursor_for_edge(self, edge):
        """Return the appropriate resize cursor for the given edge."""
        if edge is None:
            return Qt.ArrowCursor
        mapping = {
            "left": Qt.SizeHorCursor,
            "right": Qt.SizeHorCursor,
            "top": Qt.SizeVerCursor,
            "bottom": Qt.SizeVerCursor,
            "top-left": Qt.SizeFDiagCursor,
            "bottom-right": Qt.SizeFDiagCursor,
            "top-right": Qt.SizeBDiagCursor,
            "bottom-left": Qt.SizeBDiagCursor,
        }
        return mapping.get(edge, Qt.ArrowCursor)

    # ── Mouse event overrides for drag/resize ──

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            edge = self._edge_at(event.pos())
            if edge:
                # Start edge resize
                self._resize_active = True
                self._resize_edge = edge
                self._resize_start_pos = event.globalPos()
                self._resize_start_geo = self.geometry()
                event.accept()
                return

            # Start drag-to-move (anywhere in the header area)
            header_geo = self.header_widget.geometry()
            container_geo = self.container.geometry()
            # Map header rect to widget-level coords
            header_top = container_geo.top() + header_geo.top()
            header_bottom = container_geo.top() + header_geo.bottom()
            if header_top <= event.pos().y() <= header_bottom:
                self._drag_active = True
                self._drag_start_pos = event.globalPos() - self.frameGeometry().topLeft()
                self.header_widget.setCursor(Qt.ClosedHandCursor)
                event.accept()
                return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resize_active and self._resize_edge:
            delta = event.globalPos() - self._resize_start_pos
            geo = QRect(self._resize_start_geo)
            e = self._resize_edge

            if "right" in e:
                geo.setRight(geo.right() + delta.x())
            if "left" in e:
                geo.setLeft(geo.left() + delta.x())
            if "bottom" in e:
                geo.setBottom(geo.bottom() + delta.y())
            if "top" in e:
                geo.setTop(geo.top() + delta.y())

            # Enforce minimum size
            min_w, min_h = self.minimumWidth(), self.minimumHeight()
            if geo.width() < min_w:
                if "left" in e:
                    geo.setLeft(geo.right() - min_w)
                else:
                    geo.setRight(geo.left() + min_w)
            if geo.height() < min_h:
                if "top" in e:
                    geo.setTop(geo.bottom() - min_h)
                else:
                    geo.setBottom(geo.top() + min_h)

            self.setGeometry(geo)
            # Persist custom size
            if self.config:
                self.config.set("popup_size", "custom")
                self.config.set("popup_width", geo.width())
                self.config.set("popup_height", geo.height())
            self._update_size_btn_highlight("custom")
            event.accept()
            return

        if self._drag_active and self._drag_start_pos is not None:
            self.move(event.globalPos() - self._drag_start_pos)
            event.accept()
            return

        # Update cursor shape when hovering edges
        edge = self._edge_at(event.pos())
        if edge:
            self.setCursor(self._cursor_for_edge(edge))
        else:
            self.unsetCursor()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._resize_active:
                self._resize_active = False
                self._resize_edge = None
                event.accept()
                return
            if self._drag_active:
                self._drag_active = False
                self._drag_start_pos = None
                self.header_widget.setCursor(Qt.OpenHandCursor)
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def _calc_text_height(self, text_edit, max_height=200):
        """Calculate ideal height for a QTextEdit based on its content."""
        doc = text_edit.document()
        doc_height = int(doc.size().height()) + 10
        return min(max(doc_height, 40), max_height)

    def show_loading(self, original_text):
        """Show loading state with full original text."""
        self.original_text.setPlainText(original_text)
        self.original_text.setFixedHeight(self._calc_text_height(self.original_text, 150))
        self.translation_text.hide()
        self.translation_label.hide()
        self.error_label.hide()
        self.loading_label.show()
        self.original_label.show()
        self.original_text.show()
        self.scroll_area.show()
        self.status_label.setText("Translating...")
        self._position_and_show()

    def show_progress(self, current, total):
        """Update progress during chunked translation."""
        if total > 1:
            self.status_label.setText(f"Translating chunk {current}/{total}...")
            self.loading_label.setText(f"⏳ Translating... ({current}/{total})")

    def show_translation(self, original, translated, source_lang):
        """Show translation result - full text, no truncation."""
        self.loading_label.hide()
        self.loading_label.setText("⏳ Translating...")
        self.error_label.hide()

        # Show/hide original based on config
        if self.config and self.config.get('show_original', True):
            self.original_label.show()
            self.original_text.show()
            self.original_text.setPlainText(original)
            self.original_text.setFixedHeight(self._calc_text_height(self.original_text, 150))
        else:
            self.original_label.hide()
            self.original_text.hide()

        self.translation_label.show()
        self.translation_text.show()
        self.translation_text.setPlainText(translated)
        self.translation_text.setFixedHeight(self._calc_text_height(self.translation_text, 350))

        self.scroll_area.show()

        src = source_lang.upper() if source_lang else "EN"
        target = self.config.get('target_lang', 'ar').upper() if self.config else "AR"
        self.lang_badge.setText(f"{src} → {target}")

        word_count = len(original.split())
        char_count = len(original)
        self.status_label.setText(
            f"✓ {word_count} word{'s' if word_count != 1 else ''} "
            f"({char_count} chars) translated"
        )

        # Auto-copy if enabled
        if self.config and self.config.get('auto_copy'):
            TextCapture.copy_to_clipboard(translated)
            self.status_label.setText(f"✓ Translated & copied to clipboard")

        self._position_and_show()

        # Auto-hide timer
        duration = self.config.get('popup_duration', 8000) if self.config else 8000
        # Give more time for longer texts
        if char_count > 500:
            duration = max(duration, 15000)
        if char_count > 2000:
            duration = max(duration, 25000)
        self._hide_timer.start(duration)

    def show_error(self, message):
        """Show error state."""
        self.loading_label.hide()
        self.loading_label.setText("⏳ Translating...")
        self.translation_text.hide()
        self.translation_label.hide()
        self.original_label.hide()
        self.original_text.hide()
        self.scroll_area.hide()

        self.error_label.setText(f"⚠ {message}")
        self.error_label.show()
        self.status_label.setText("Error occurred")

        self._position_and_show()
        self._hide_timer.start(5000)

    def _position_and_show(self):
        """Position popup near cursor and show with animation.
        Uses saved/preset size."""
        cursor_pos = QCursor.pos()
        screen = QApplication.screenAt(cursor_pos)
        if not screen:
            screen = QApplication.primaryScreen()

        screen_geo = screen.availableGeometry()

        # Use saved size
        popup_width, popup_height = self._get_saved_size()

        # Highlight the correct size button
        preset = self.config.get("popup_size", "medium") if self.config else "medium"
        self._update_size_btn_highlight(preset)

        # Position: below and to the right of cursor
        x = cursor_pos.x() + 15
        y = cursor_pos.y() + 15

        # Keep on screen
        if x + popup_width > screen_geo.right():
            x = cursor_pos.x() - popup_width - 15
        if y + popup_height > screen_geo.bottom():
            y = cursor_pos.y() - popup_height - 15
        if x < screen_geo.left():
            x = screen_geo.left() + 10
        if y < screen_geo.top():
            y = screen_geo.top() + 10

        self.move(x, y)
        self.resize(popup_width, popup_height)
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()

        # Fade in animation
        self._animation = QPropertyAnimation(self, b"windowOpacity")
        self._animation.setDuration(150)  # Faster fade-in
        self._animation.setStartValue(0.0)
        target_opacity = self.config.get('popup_opacity', 0.97) if self.config else 0.97
        self._animation.setEndValue(target_opacity)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)
        self._animation.start()

    def _start_fade_out(self):
        """Fade out animation."""
        self._animation = QPropertyAnimation(self, b"windowOpacity")
        self._animation.setDuration(250)
        self._animation.setStartValue(self.windowOpacity())
        self._animation.setEndValue(0.0)
        self._animation.setEasingCurve(QEasingCurve.InCubic)
        self._animation.finished.connect(self.hide)
        self._animation.start()

    def hide_popup(self):
        """Immediately hide the popup."""
        self._hide_timer.stop()
        self.hide()

    def _copy_translation(self):
        """Copy full translation to clipboard."""
        text = self.translation_text.toPlainText()
        if text:
            TextCapture.copy_to_clipboard(text)
            self.status_label.setText("✓ Copied to clipboard!")
            QTimer.singleShot(1500, lambda: self.status_label.setText(""))

    def paintEvent(self, event):
        """Custom paint for shadow effect."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw shadow
        shadow_rect = self.container.geometry().adjusted(-4, -4, 4, 4)
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(shadow_rect.x(), shadow_rect.y(),
                                     shadow_rect.width(), shadow_rect.height(),
                                     18, 18)

        shadow_color = QColor(0, 0, 0, 80)
        painter.fillPath(shadow_path, shadow_color)

        super().paintEvent(event)

    def enterEvent(self, event):
        """Stop hide timer when mouse enters."""
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        """Restart hide timer when mouse leaves."""
        duration = self.config.get('popup_duration', 8000) if self.config else 8000
        self._hide_timer.start(duration)
        super().leaveEvent(event)


# ══════════════════════════════════════════════════════════════
# MAIN APPLICATION
# ══════════════════════════════════════════════════════════════

class OTSTranslateApp(QApplication):
    """Main application controller."""

    translate_signal = pyqtSignal()

    def __init__(self, argv):
        super().__init__(argv)
        self.setApplicationName(APP_NAME)
        self.setApplicationVersion(APP_VERSION)
        self.setQuitOnLastWindowClosed(False)

        # Load config
        self.config = ConfigManager()

        # Initialize components
        self.translation_engine = TranslationEngine(self.config)
        self.text_capture = TextCapture()
        self.popup = TranslationPopup()
        self.popup.config = self.config

        # Active workers list to prevent garbage collection
        self._active_workers = []

        # Setup system tray
        self._setup_tray()

        # Setup hotkey
        self.translate_signal.connect(self._on_translate_triggered)
        self._setup_hotkey()

        # Show startup notification
        QTimer.singleShot(500, self._show_startup)

    def _setup_tray(self):
        """Setup system tray icon with minimal menu."""
        self.tray = QSystemTrayIcon(self)

        # Create a programmatic icon
        icon = self._create_icon()
        self.tray.setIcon(icon)
        self.tray.setToolTip(f"{APP_NAME} - Click or Ctrl+Alt+T to translate")

        # No context menu — every click triggers translation directly
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _create_icon(self):
        """Create a programmatic tray icon."""
        # Try to load custom icon first
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")
        if os.path.exists(icon_path):
            return QIcon(icon_path)

        # Fallback: create programmatic icon
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        # Background circle with gradient
        gradient = QLinearGradient(0, 0, 64, 64)
        gradient.setColorAt(0, QColor(COLORS['accent_1']))
        gradient.setColorAt(1, QColor(COLORS['accent_3']))

        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(4, 4, 56, 56, 14, 14)

        # "T" letter
        painter.setPen(QPen(QColor(255, 255, 255), 2))
        font = QFont("Inter", 28)
        font.setWeight(QFont.Weight(800))
        painter.setFont(font)
        painter.drawText(QRect(4, 2, 56, 56), Qt.AlignCenter, "T")

        painter.end()
        return QIcon(pixmap)

    def _setup_hotkey(self):
        """Start the global hotkey listener."""
        self.hotkey_listener = HotkeyListener()
        self.hotkey_listener.signals.triggered.connect(self._on_translate_triggered)
        self.hotkey_listener.start()

    def _on_translate_triggered(self):
        """Handle translate shortcut - immediate, no unnecessary delay."""
        # Small delay to let the selection register
        QTimer.singleShot(30, self._do_translate)

    def _do_translate(self):
        """Perform the translation - no text length limit."""
        # Get selected text
        text = self.text_capture.get_selected_text()

        if not text:
            self.popup.show_error(
                "No text selected!\nSelect text with your mouse, then press Ctrl+Alt+T"
            )
            return

        # Show loading
        self.popup.show_loading(text)

        # Start translation (chunked automatically for large texts)
        worker = self.translation_engine.translate(
            text,
            callback_success=self.popup.show_translation,
            callback_error=self.popup.show_error,
            callback_progress=self.popup.show_progress
        )

        # Keep reference to prevent garbage collection
        if worker:
            self._active_workers.append(worker)
            worker.finished.connect(lambda: self._cleanup_worker(worker))
            worker.error.connect(lambda: self._cleanup_worker(worker))

    def _cleanup_worker(self, worker):
        """Remove finished worker from active list."""
        try:
            self._active_workers.remove(worker)
        except ValueError:
            pass

    def _show_startup(self):
        """Show startup notification."""
        if self.tray.isVisible():
            self.tray.showMessage(
                APP_NAME,
                "🚀 Ready! Select text and press Ctrl+Alt+T or click the tray icon.",
                QSystemTrayIcon.Information,
                2500
            )

    def _on_tray_activated(self, reason):
        """Any click on tray icon triggers translation."""
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick,
                      QSystemTrayIcon.MiddleClick):
            self._on_translate_triggered()

    def _quit(self):
        """Clean exit."""
        self.popup.hide()
        self.tray.hide()
        self.quit()


# ══════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════

def main():
    # Handle Ctrl+C gracefully
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    # Check for existing instance
    import fcntl
    lock_file = os.path.join(CONFIG_DIR, "ots_translate.lock")
    os.makedirs(CONFIG_DIR, exist_ok=True)

    try:
        lock_fd = open(lock_file, 'w')
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock_fd.write(str(os.getpid()))
        lock_fd.flush()
    except IOError:
        print(f"{APP_NAME} is already running!")
        sys.exit(1)

    app = OTSTranslateApp(sys.argv)
    exit_code = app.exec_()

    # Cleanup
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()
        os.unlink(lock_file)
    except Exception:
        pass

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
