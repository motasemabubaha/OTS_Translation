<h1 align="center">⚡ OTS Translate</h1>

<p align="center">
  <strong>Instant system-wide English → Arabic translation for Linux</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/PyQt5-Desktop-41CD52?logo=qt&logoColor=white" alt="PyQt5"/>
  <img src="https://img.shields.io/badge/Version-2.0-blue" alt="Version"/>
  <img src="https://img.shields.io/badge/Platform-Linux%20(X11)-FCC624?logo=linux&logoColor=black" alt="Linux"/>
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License"/>
</p>

---

## Overview

**OTS Translate** is a desktop translation utility for Linux (X11) that provides instant, system-wide translation. Select any text in any application — PDFs, browsers, terminals, code editors — press `Ctrl+Alt+T`, and get an immediate Arabic translation in a floating popup window.

Built with PyQt5 and Google Translate (via `deep_translator`), the tool runs as a system tray application with global hotkey detection, translation caching, chunked translation for large texts, and a resizable, draggable popup with a premium dark theme.

---

## Features

- **System-wide hotkey** — `Ctrl+Alt+T` captures selected text from any application
- **Instant translation** — Background thread keeps the UI responsive
- **Large text support** — Automatic chunking for texts exceeding Google Translate's 5000-char limit, with smart paragraph/sentence boundary detection
- **Translation caching** — Repeated translations served instantly from memory
- **Resizable popup** — Drag edges/corners to resize, or use S/M/L preset buttons
- **Draggable window** — Move the popup by dragging the header bar
- **Copy to clipboard** — One-click copy of translated text
- **System tray** — Runs silently in the background with tray icon
- **RTL support** — Arabic text displayed with proper right-to-left alignment
- **Configurable** — Source/target language, popup size, opacity, font size, auto-copy, and hotkey stored in `~/.config/ots_translate/config.json`
- **Premium dark UI** — Gradient backgrounds, rounded corners, smooth animations

---

## Technologies

| Component | Technology |
|-----------|-----------|
| **GUI Framework** | PyQt5 (Widgets, Animations, System Tray) |
| **Translation** | Google Translate via `deep_translator` |
| **Hotkey Listener** | `pynput` (global keyboard listener) |
| **Text Capture** | X11 PRIMARY selection via `xclip` / `xsel` |
| **Language** | Python 3.10+ |
| **Platform** | Linux (X11) |

---

## Installation

### Prerequisites
- Linux with X11 display server
- Python 3.10+
- `xclip` or `xsel` installed

### Setup

```bash
git clone https://github.com/yourusername/OTS_Translation.git
cd OTS_Translation

# Install system dependencies
sudo apt install xclip python3-pyqt5

# Install Python dependencies
pip install deep-translator pynput PyQt5

# Run the application
python3 ots_translate.py
```

### Dependencies

```
PyQt5>=5.15
deep-translator>=1.11
pynput>=1.7
```

---

## Usage

1. **Start the application**: `python3 ots_translate.py`
2. **Select text** in any application (browser, PDF reader, terminal, IDE)
3. **Press `Ctrl+Alt+T`** — a floating popup appears with the translation
4. Use the **S / M / L** buttons to resize the popup
5. Click **📋** to copy the translation to clipboard
6. Click **✕** or wait for auto-dismiss

### Configuration

Edit `~/.config/ots_translate/config.json`:

```json
{
  "source_lang": "en",
  "target_lang": "ar",
  "shortcut": "ctrl+alt+t",
  "auto_copy": false,
  "popup_duration": 8000,
  "popup_opacity": 0.97,
  "font_size": 16,
  "show_original": true,
  "popup_size": "medium",
  "popup_width": 550,
  "popup_height": 480
}
```

---

## How It Works

```
┌─────────────────────────────────────────────┐
│  1. Global hotkey listener (pynput)         │
│     detects Ctrl+Alt+T                      │
│                       ▼                     │
│  2. X11 PRIMARY selection captured          │
│     via xclip (selected text)               │
│                       ▼                     │
│  3. Text split into chunks (if > 4500 chars)│
│     at paragraph/sentence boundaries        │
│                       ▼                     │
│  4. Google Translate API called per chunk    │
│     via deep_translator (background thread) │
│                       ▼                     │
│  5. Translated text displayed in popup      │
│     with RTL alignment, cached for reuse    │
└─────────────────────────────────────────────┘
```

---

## Project Structure

```
OTS_Translation/
└── ots_translate.py           # Complete application (1,348 lines)
    ├── ConfigManager          # JSON config load/save
    ├── TranslationEngine      # Translation with caching
    ├── TranslationWorker      # Background QThread for API calls
    ├── TextCapture            # X11 clipboard capture (xclip/xsel)
    ├── HotkeyListener         # Global Ctrl+Alt+T listener (pynput)
    └── TranslationPopup       # Animated, resizable PyQt5 popup window
```

---

## Screenshots

| Translation Popup | System Tray |
|:---:|:---:|
| ![Popup](screenshots/popup.png) | ![Tray](screenshots/tray.png) |

---

## Future Improvements

- [ ] Wayland support (currently X11 only)
- [ ] Multiple language pair support via settings UI
- [ ] Translation history log
- [ ] Offline translation model (Argos Translate)
- [ ] Text-to-speech for translated text
- [ ] Auto-start on login
- [ ] Snap/Flatpak packaging

---

## License

This project is licensed under the **MIT License**.

---

<p align="center"><sub>Built with PyQt5 and deep-translator for Linux</sub></p>
