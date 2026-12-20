import sys
import os
import re
import json
import wave
import argparse
import tempfile
import urllib.request
from pathlib import Path

from PySide6.QtCore import (
    Qt, QObject, QTimer, QTime, QDate, QDateTime, QLocale, Signal, QUrl, QSize, QThread
)
from PySide6.QtGui import (
    QPainter, QColor, QIcon, QPixmap, QLinearGradient, QPen, QAction
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTimeEdit, QDateEdit, QSpinBox,
    QLineEdit, QScrollArea, QCheckBox, QGraphicsDropShadowEffect,
    QAbstractSpinBox, QDialog, QFileDialog, QSystemTrayIcon, QMenu,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QComboBox, QInputDialog, QMessageBox, QListWidget, QListWidgetItem,
    QGroupBox, QLayout, QSlider, QSizePolicy
)

try:
    from PySide6.QtTextToSpeech import QTextToSpeech
    HAS_TTS = True
except ImportError:
    QTextToSpeech = None
    HAS_TTS = False

try:
    from piper_tts import PiperVoice
    HAS_PIPER = True
except ImportError:
    PiperVoice = None
    HAS_PIPER = False

try:
    from piper_tts.download_voices import download_voice as piper_download_voice
    HAS_PIPER_DOWNLOAD = True
except ImportError:
    piper_download_voice = None
    HAS_PIPER_DOWNLOAD = False

# ==============================================================================
# UI STYLE CONFIG
# ==============================================================================

# ===== Alpha channel (0–255) — adjust everything here =====
# Qt reliably reads alpha as an integer from 0 to 255, so the old float values
# (0.14, 0.25, …) are converted to the corresponding 0–255 scale.
A_BG_START      = 0     # background gradient: start point
A_BG_END        = 30    # background gradient: end point (kept at 30 from the original)
A_NEXT_BG       = 36    # #next label: background (0.14)
A_NEXT_BORDER   = 64    # #next label: border (0.25)
A_ROW_BG        = 184   # row: background (0.72)
A_ROW_BORDER    = 20    # row: border (0.08)
A_ROW_HOVER_BG  = 214   # row hover: background (0.84)
A_ROW_HOVER_BRD = 122   # row hover: purple border (0.48)
A_GROUP_BG      = 128   # QGroupBox: background (0.50)
A_LIST_BG       = 224   # QListWidget: background (0.88)
A_SETTINGS_BG   = 217   # settings / browse / small buttons: background (0.85)
A_EXIT_BG       = 46    # exit button: background (0.18)
A_EXIT_BORDER   = 115   # exit button: border (0.45)
A_CHIP_BG       = 56    # date chip: background (0.22)
A_CHIP_BORDER   = 115   # date chip: border (0.45)
A_CHIP_HOVER_BG = 61    # date chip hover: background (0.24)
A_DEL_HOVER     = 56    # delete button hover: background (0.22)
A_EDIT_HOVER    = 61    # edit button hover: background (0.24)
A_SNOOZE_BG     = 51    # snooze: background (0.20)
A_SNOOZE_BRD    = 140   # snooze: border (0.55)
A_SNOOZE_HOVER  = 87    # snooze hover: background (0.34)
A_TABLE_BG      = 230   # QTableWidget: background (0.90)
A_TABLE_ALT_BG  = 217   # QTableWidget: alternate row background (0.85)
A_TABLE_SEL     = 115   # QTableWidget: selection area (0.45)

STYLE = None

def build_style():
    return f"""
    QWidget#dialog_bg {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:1,
            stop:0 rgba(13, 16, 36, {A_BG_START}),
            stop:1 rgba(29, 20, 69, {A_BG_END})
        );
    }}

    QLabel {{
        color: white;
        background: transparent;
    }}

    QLabel#clock {{
        font-size: 54px;
        font-weight: 600;
    }}

    QLabel#date {{
        font-size: 14px;
        color: #b4b9e2;
    }}

    QLabel#next {{
        font-size: 12px;
        color: #00d4ff;
        background: rgba(0, 212, 255, {A_NEXT_BG});
        border: 1px solid rgba(0, 212, 255, {A_NEXT_BORDER});
        border-radius: 12px;
        padding: 7px 15px;
    }}

    QLabel#section {{
        font-size: 19px;
        font-weight: 600;
    }}

    QLabel#count {{
        color: #c1bbff;
        font-size: 12px;
    }}

    QFrame#row {{
        background: rgba(16, 20, 46, {A_ROW_BG});
        border: 1px solid rgba(255, 255, 255, {A_ROW_BORDER});
        border-radius: 16px;
    }}

    QFrame#row:hover {{
        background: rgba(24, 28, 62, {A_ROW_HOVER_BG});
        border: 1px solid rgba(124, 92, 255, {A_ROW_HOVER_BRD});
    }}

    QLabel#row_time {{
        font-size: 30px;
        font-weight: bold;
    }}

    QLabel#row_name {{
        font-size: 13px;
        color: #c3c7eb;
    }}

    QLabel#row_meta {{
        font-size: 11px;
        color: #8f98c9;
    }}

    QLabel#row_snooze {{
        font-size: 11px;
        color: #00d4ff;
        font-weight: 600;
    }}

    QGroupBox {{
        color: #c9ceff;
        font-size: 13px;
        font-weight: bold;
        border: 1px solid #2e3461;
        border-radius: 12px;
        margin-top: 10px;
        padding-top: 14px;
        background: rgba(16, 20, 46, {A_GROUP_BG});
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
    }}

    QListWidget {{
        background: rgba(20, 24, 52, {A_LIST_BG});
        border: 1px solid #343a68;
        border-radius: 10px;
        color: white;
        font-size: 12px;
        padding: 4px;
    }}

    QListWidget::item {{
        padding: 6px 8px;
        border-radius: 6px;
    }}

    QListWidget::item:selected {{
        background: #7c5cff;
        color: white;
    }}

    QLineEdit, QTimeEdit, QDateEdit, QSpinBox, QComboBox {{
        background: #1b1f40;
        border: 1px solid #343a68;
        border-radius: 10px;
        padding: 8px 11px;
        color: white;
        font-size: 14px;
        selection-background-color: #7c5cff;
    }}

    QComboBox {{
        font-size: 12px;
        padding: 6px 10px;
    }}

    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}

    QComboBox QAbstractItemView {{
        background: #161a38;
        color: white;
        border: 1px solid #343a68;
        selection-background-color: #7c5cff;
    }}

    QTimeEdit {{
        font-size: 26px;
        font-weight: bold;
        min-height: 36px;
    }}

    QTimeEdit:focus, QDateEdit:focus, QSpinBox:focus, QLineEdit:focus, QComboBox:focus {{
        border: 1px solid #7c5cff;
    }}

    QSpinBox:disabled, QDateEdit:disabled, QComboBox:disabled {{
        background: #141730;
        color: #5b6188;
        border-color: #262b4d;
    }}

    QPushButton#add_button {{
        background: #7c5cff;
        color: white;
        font-size: 15px;
        font-weight: bold;
        border: none;
        border-radius: 6px;
        padding: 5px 5px;
    }}

    QPushButton#add_button:hover {{
        background: #9179ff;
    }}

    QPushButton#add_button:pressed {{
        background: #6847ee;
    }}

    QPushButton#browsef_btn, QPushButton#small_btn {{
        background: rgba(41, 46, 86, {A_SETTINGS_BG});
        color: white;
        border: 1px solid #414875;
        border-radius: 10px;
        padding: 8px 12px;
        font-size: 12px;
    }}

    QPushButton#browsef_btn:hover, QPushButton#small_btn:hover {{
        background: #3a326e;
        border-color: #7c5cff;
    }}

    QPushButton#small_btn:disabled {{
        background: #141730;
        color: #5b6188;
        border-color: #262b4d;
    }}

    QPushButton#settings_btn {{
        background: rgba(41, 46, 86, {A_SETTINGS_BG});
        color: white;
        border: 1px solid #414875;
        border-radius: 10px;
        padding: 0px;
    }}

    QPushButton#settings_btn:hover {{
        background: #3a326e;
        border-color: #7c5cff;
    }}

    QPushButton#exit_btn {{
        background: rgba(255, 77, 109, {A_EXIT_BG});
        color: #ff8aa0;
        border: 1px solid rgba(255, 77, 109, {A_EXIT_BORDER});
        border-radius: 10px;
        padding: 0px 12px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton#exit_btn:hover {{
        background: #ff4d6d;
        color: white;
        border-color: #ff4d6d;
    }}

    QPushButton#day_btn {{
        background: #1b1f40;
        color: #9ba1cc;
        border: 1px solid #343a68;
        border-radius: 9px;
        font-size: 12px;
        font-weight: 600;
        padding: 6px 0px;
    }}

    QPushButton#day_btn:checked {{
        background: #7c5cff;
        color: white;
        border: 1px solid #967dff;
    }}

    QPushButton#day_btn:hover {{
        border-color: #7c5cff;
    }}

    QPushButton#date_chip {{
        background: rgba(124, 92, 255, {A_CHIP_BG});
        color: #dfd8ff;
        border: 1px solid rgba(124, 92, 255, {A_CHIP_BORDER});
        border-radius: 8px;
        padding: 4px 9px;
        font-size: 11px;
    }}

    QPushButton#date_chip:hover {{
        background: rgba(255, 80, 100, {A_CHIP_HOVER_BG});
        border-color: #ff5064;
        color: #ffd6db;
    }}

    QPushButton#del_button,
    QPushButton#edit_btn {{
        background: transparent;
        color: #9aa0c4;
        border: none;
        border-radius: 10px;
        font-size: 16px;
    }}

    QPushButton#del_button:hover {{
        background: rgba(255, 80, 100, {A_DEL_HOVER});
        color: #ff5064;
    }}

    QPushButton#edit_btn:hover {{
        background: rgba(124, 92, 255, {A_EDIT_HOVER});
        color: white;
    }}

    QCheckBox {{
        color: #dce0ff;
        background: transparent;
        spacing: 8px;
        font-size: 13px;
    }}

    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 5px;
        border: 1px solid #485085;
        background: #1b1f40;
    }}

    QCheckBox::indicator:checked {{
        background: #7c5cff;
        border: 1px solid #967dff;
    }}

    QTableWidget {{
        background: rgba(20, 24, 52, {A_TABLE_BG});
        alternate-background-color: rgba(28, 33, 70, {A_TABLE_ALT_BG});
        color: white;
        gridline-color: #343a68;
        border: 1px solid #343a68;
        border-radius: 10px;
        font-size: 12px;
        selection-background-color: rgba(124, 92, 255, {A_TABLE_SEL});
        selection-color: white;
    }}

    QTableWidget::item {{
        padding: 5px 8px;
    }}

    QHeaderView::section {{
        background: #232852;
        color: #dce0ff;
        font-weight: 600;
        font-size: 12px;
        border: none;
        border-right: 1px solid #343a68;
        border-bottom: 1px solid #343a68;
        padding: 6px 8px;
    }}

    QTableCornerButton::section {{
        background: #232852;
        border: none;
        border-right: 1px solid #343a68;
        border-bottom: 1px solid #343a68;
    }}

    QLabel#empty {{
        color: #9096be;
        font-size: 14px;
        padding: 35px;
    }}

    QScrollArea {{
        background: transparent;
        border: none;
    }}

    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    QScrollBar:vertical, QScrollBar:horizontal {{
        background: transparent;
        width: 7px;
        height: 7px;
    }}

    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
        background: #464e85;
        border-radius: 4px;
        min-height: 30px;
        min-width: 30px;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        height: 0;
        width: 0;
    }}

    QDialog#ring_dialog {{
        background: transparent;
    }}

    QPushButton#snooze_btn {{
        background: rgba(0, 212, 255, {A_SNOOZE_BG});
        color: #5ee6ff;
        border: 1px solid rgba(0, 212, 255, {A_SNOOZE_BRD});
        border-radius: 0px;
        padding: 12px 18px;
        font-size: 14px;
        font-weight: bold;
    }}

    QPushButton#snooze_btn:hover {{
        background: rgba(0, 212, 255, {A_SNOOZE_HOVER});
    }}

    QPushButton#stop_btn {{
        background: #ff4d6d;
        color: white;
        border: none;
        border-radius: 0px;
        padding: 12px 22px;
        font-size: 14px;
        font-weight: bold;
    }}

    QPushButton#stop_btn:hover {{
        background: #ff6b85;
    }}

    QMenu {{
        background-color: #161a38;
        color: white;
        border: 1px solid #343a68;
        border-radius: 8px;
        padding: 6px;
    }}

    QMenu::item {{
        padding: 8px 18px;
        border-radius: 6px;
    }}

    QMenu::item:selected {{
        background-color: #7c5cff;
    }}

    QMessageBox {{
        background-color: #161a38;
        color: white;
    }}

    QMessageBox QLabel {{
        color: white;
    }}

    QMessageBox QPushButton {{
        background: #7c5cff;
        color: white;
        border-radius: 8px;
        padding: 6px 16px;
        min-width: 70px;
    }}
    """
# ==============================================================================
# PART 1: CORE / PLATFORM LOGIC (CONSTANTS, CONFIG, TABLE & SCHEDULE LOGIC)
# ==============================================================================

ACCENT = "#7c5cff"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "alarms_data.json")
CONFIG_PATH_POINTER_FILE = os.path.join(BASE_DIR, "alarms_config_path.txt")
ICON_FILE = os.path.join(BASE_DIR, "clock.png")
SETTING_ICON_FILE = os.path.join(BASE_DIR, "setting.png")
PIPER_VOICES_DIR = os.path.join(BASE_DIR, "piper_voices")
DEFAULT_PIPER_VI_MODEL = "vi_VN-vais1000-medium"

PIPER_VI_ONNX_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx?download=true"
)
PIPER_VI_JSON_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx.json?download=true"
)

WEEKDAY_KEYS = [1, 2, 3, 4, 5, 6, 7]
BASE_ALARM_VOLUME = 0.50
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

TRANSLATIONS = {
    "en": {
        "app_title": "PyAlarm",
        "settings_tooltip": "Settings",
        "exit_btn": "Exit",
        "exit_tooltip": "Exit application completely",
        "settings_title": "Settings",
        "settings_general": "General",
        "settings_lang_lbl": "Language:",
        "settings_ontop_chk": "Always keep ringing alarm window on top",
        "settings_bg_group": "Background",
        "settings_bg_default": "Default gradient",
        "settings_change_bg": "🖼 Choose Image",
        "settings_choose_bg_folder": "📁 Choose Folder",
        "settings_bg_next": "⏭ Next",
        "settings_reset_bg": "✕ Reset",
        "settings_bg_pin": "📌 Pin / Fix current background (disable rotation)",
        "settings_bg_interval_lbl": "Rotate every:",
        "settings_bg_opacity_lbl" : "Background opacity",
        "settings_alr_opacity_lbl" : "Alarm row opacity",
        "sec_suffix": " sec",
        "choose_bg_folder_title": "Choose background images folder",
        "bg_folder_empty": "No supported image files found in the selected folder.",
        "settings_bg_folder_status": "📁 {folder} ({idx}/{total}): {file}",
        "settings_bg_pinned_folder_status": "📌 {file}  (folder: {folder})",
        "settings_voices_group": "Piper ONNX Voices",
        "settings_add_onnx": "+ Add ONNX...",
        "settings_download_vi": "⬇ Download VI Piper",
        "settings_remove_voice": "Remove",
        "settings_test_voice": "▶ Test",
        "settings_close": "Close",
        "voice_name_title": "Voice display name",
        "voice_name_prompt": "Enter a name for this ONNX voice:",
        "voice_missing_tag": "[Missing file]",
        "voice_select_first": "Please select a voice from the list first.",
        "add_btn": "+  Add alarm",
        "section_alarms": "Your alarms",
        "alarm_one": "{n} alarm",
        "alarm_many": "{n} alarms",
        "empty_alarms": "No alarms yet\nCreate your first alarm!",
        "no_active_alarms": "No active alarms",
        "next_in_s": "Next alarm in {s}s",
        "next_in_dhm": "Next alarm in {d}d {h}h {m}m",
        "next_in_hms": "Next alarm in {h}h {m}m {s}s",
        "next_in_ms": "Next alarm in {m}m {s}s",
        "new_alarm_title": "New alarm",
        "create_alarm_btn": "+  Create alarm",
        "edit_alarm_title": "Edit alarm",
        "save_changes_btn": "Save changes",
        "cancel_btn": "Cancel",
        "time_tooltip": "Type numbers or scroll mouse wheel to change time",
        "name_label": "Alarm note / name",
        "name_placeholder": "e.g. Wake up, Drink water...",
        "default_alarm_name": "Alarm",
        "weekdays_label": "Repeat on weekdays (optional)",
        "weekdays_short": {
            1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"
        },
        "weekdays_full": {
            1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday",
            5: "Friday", 6: "Saturday", 7: "Sunday"
        },
        "every_day": "Every day",
        "sel_all_chkbox": "Select all",
        "sel_even_day": "Even day",
        "sel_odd_day": "Odd day",
        "custom_dates_chk": "Custom specific dates",
        "add_date_btn": "+ Add date",
        "repeat_chk": "Repeat ring every N minutes",
        "every_lbl": "Every",
        "max_lbl": "Max",
        "min_suffix": " min",
        "times_suffix": " times",
        "spin_tooltip": "Type or scroll wheel",
        "forever_chk": "Forever",
        "final_ring_lbl": "Final ring max:",
        "browse_music_btn": "♫  Browse music",
        "clear_music_tooltip": "Clear music",
        "no_music": "No music selected",
        "alarm_volume" : "Alarm volume",
        "master_volume": "Master volume (all alarms)",
        "settings_default_tts": "Set default TTS voice for all alarms",
        "default_tts_apply_existing": "Apply to existing alarms",
        "default_tts_apply_new": "Apply to new alarms",
        "settings_default_tts_group": "Default TTS Voice",
        "settings_default_music_group": "Default Alarm Music",
        "settings_default_music": "Set default alarm music",
        "default_music_apply_existing": "Apply to existing alarms",
        "default_music_apply_new": "Apply to new alarms",
        "choose_default_music_title": "Choose default alarm music",
        "no_default_music": "No default music selected",
        "settings_max_instance_chk": "Only allow one active instance per alarm",
        "settings_config_path_lbl": "Config file path:",
        "settings_config_path_browse": "📂 Browse...",
        "settings_config_path_title": "Choose config file",
        "settings_config_path_filter": "JSON files (*.json);;All files (*)",
        "speak_chk": "🔊 Speak time and content when ringing",
        "tts_voice_lbl": "Voice:",
        "tts_mode_auto": "Auto (Piper VI when VI / System TTS)",
        "tts_mode_piper_vi": "Piper TTS (Default VI)",
        "tts_mode_system": "System TTS",
        "tts_test_btn": "▶ Test",
        "table_chk": "📋 Attach content table (timetable / custom data)",
        "table_title_lbl": "Table title:",
        "table_title_placeholder": "e.g. Weekly Timetable, Study Plan...",
        "table_add_row": "+ Row",
        "table_del_row": "- Row",
        "table_rename_row": "Rename row",
        "table_add_col": "+ Col",
        "table_del_col": "- Col",
        "table_rename_col": "Rename col",
        "table_template_btn": "Templates ▾",
        "table_clear_btn": "Clear",
        "table_tpl_periods": "Timetable (Time / Subject / Room)",
        "table_tpl_weekly": "Weekly Timetable (Mon - Sat)",
        "table_tpl_tasks": "Checklist / Tasks",
        "table_speak_chk": "🔊 Read table content aloud when ringing",
        "table_primary_lbl": "Main item axis:",
        "table_axis_row": "Rows (read row title + columns)",
        "table_axis_col": "Columns (read column title + rows)",
        "table_read_mode_lbl": "Read mode:",
        "table_mode_all": "Read entire table",
        "table_mode_day_col": "By today's date/day (match Column)",
        "table_mode_day_row": "By today's date/day (match Row)",
        "table_col_default": "Column {i}",
        "table_row_default": "Row {i}",
        "table_header_tooltip": "Double-click a column or row header to rename it",
        "table_rename_title": "Rename column",
        "table_rename_prompt": "Enter new column title:",
        "table_rename_row_title": "Rename row",
        "table_rename_row_prompt": "Enter new row title:",
        "dates_prefix": "Dates: ",
        "once": "Once",
        "default_beep": "Default beep",
        "voice_tag": "🔊 Voice",
        "table_tag": "📋 Table {r}×{c}",
        "snoozed_status": "⏳ Snoozed → {time} (next {cur}/{total})",
        "ring_badge": "⏰  ALARM RINGING",
        "snooze_btn": "Snooze (+{m}m)",
        "stop_btn": "Stop",
        "ring_auto_snooze": "Ring {cur}/{total}  •  Auto-snooze in {s}s",
        "ring_final": "Ring {cur}/{total}  •  Final ring",
        "ring_final_countdown": "Ring {cur}/{total}  •  Final ring (auto-stop in {t})",
        "alarm_card_tooltip": "Click anywhere on this card to edit alarm",
        "ring_scheduled": "Scheduled alarm",
        "choose_music_title": "Choose music",
        "audio_filter": "Audio Files (*.mp3 *.wav *.ogg *.flac)",
        "choose_bg_title": "Choose background image",
        "image_filter": "Images (*.png *.jpg *.jpeg *.webp *.bmp)",
        "choose_piper_title": "Choose Piper ONNX model",
        "onnx_filter": "Piper ONNX Model (*.onnx)",
        "piper_title": "Piper TTS (ONNX)",
        "piper_missing_pkg": "The 'piper-tts' library is not installed.\nInstall it with:\npip install piper-tts",
        "piper_downloading": "Downloading Vietnamese Piper voice...",
        "piper_download_ok": "Vietnamese Piper voice downloaded successfully:\n{path}",
        "piper_download_fail": "Failed to download Piper voice:\n{err}",
        "piper_model_missing": "No Piper ONNX voice model found.\nWould you like to download the default Vietnamese voice now?",
        "piper_test_sample": "Xin chào! Đây là giọng đọc Piper TTS cho báo thức của bạn.",
        "piper_synth_err": "Piper TTS synthesis error:\n{err}",
        "tray_show": "Open Alarm",
        "tray_add": "+ New alarm",
        "tray_exit": "Exit",
    },
    "vi": {
        "app_title": "Báo thức",
        "settings_tooltip": "Cài đặt",
        "exit_btn": "Thoát",
        "exit_tooltip": "Thoát hoàn toàn ứng dụng",
        "settings_title": "Cài đặt",
        "settings_general": "Chung",
        "settings_lang_lbl": "Ngôn ngữ:",
        "settings_ontop_chk": "Luôn hiển thị cửa sổ báo thức trên cùng (On top)",
        "settings_bg_group": "Hình nền",
        "settings_bg_default": "Nền chuyển sắc mặc định",
        "settings_change_bg": "🖼 Chọn 1 ảnh",
        "settings_choose_bg_folder": "📁 Chọn thư mục",
        "settings_bg_next": "⏭ Ảnh tiếp",
        "settings_reset_bg": "✕ Đặt lại",
        "settings_bg_pin": "📌 Cố định hình nền hiện tại (tắt tự xoay vòng)",
        "settings_bg_interval_lbl": "Xoay vòng sau:",
        "settings_bg_opacity_lbl": "Độ mờ nền",
        "settings_alr_opacity_lbl" : "Độ mờ của hàng báo thức",
        "sec_suffix": " giây",
        "choose_bg_folder_title": "Chọn thư mục ảnh nền",
        "bg_folder_empty": "Không tìm thấy tệp ảnh hợp lệ nào trong thư mục đã chọn.",
        "settings_bg_folder_status": "📁 {folder} ({idx}/{total}): {file}",
        "settings_bg_pinned_folder_status": "📌 {file}  (thư mục: {folder})",
        "settings_voices_group": "Giọng đọc Piper ONNX",
        "settings_add_onnx": "+ Thêm ONNX...",
        "settings_download_vi": "⬇ Tải Piper Tiếng Việt",
        "settings_remove_voice": "Xóa",
        "settings_test_voice": "▶ Nghe thử",
        "settings_close": "Đóng",
        "voice_name_title": "Tên hiển thị giọng đọc",
        "voice_name_prompt": "Nhập tên gợi nhớ cho giọng ONNX này:",
        "voice_missing_tag": "[Thiếu tệp]",
        "voice_select_first": "Vui lòng chọn một giọng đọc trong danh sách trước.",
        "add_btn": "+  Thêm báo thức",
        "section_alarms": "Danh sách báo thức",
        "alarm_one": "{n} báo thức",
        "alarm_many": "{n} báo thức",
        "empty_alarms": "Chưa có báo thức nào\nHãy tạo báo thức đầu tiên!",
        "no_active_alarms": "Không có báo thức nào đang bật",
        "next_in_s": "Báo thức sau {s} giây",
        "next_in_dhm": "Báo thức sau {d} ngày {h} giờ {m} phút",
        "next_in_hms": "Báo thức sau {h} giờ {m} phút {s} giây",
        "next_in_ms": "Báo thức sau {m} phút {s} giây",
        "new_alarm_title": "Tạo báo thức mới",
        "create_alarm_btn": "+  Tạo báo thức",
        "edit_alarm_title": "Chỉnh sửa báo thức",
        "save_changes_btn": "Lưu thay đổi",
        "cancel_btn": "Hủy",
        "time_tooltip": "Nhập số hoặc cuộn chuột để chỉnh giờ",
        "name_label": "Tên / ghi chú báo thức",
        "name_placeholder": "VD: Thức dậy, Uống nước...",
        "default_alarm_name": "Báo thức",
        "weekdays_label": "Lặp lại theo thứ (tùy chọn)",
        "weekdays_short": {
            1: "T2", 2: "T3", 3: "T4", 4: "T5", 5: "T6", 6: "T7", 7: "CN"
        },
        "weekdays_full": {
            1: "Thứ Hai", 2: "Thứ Ba", 3: "Thứ Tư", 4: "Thứ Năm",
            5: "Thứ Sáu", 6: "Thứ Bảy", 7: "Chủ Nhật"
        },
        "every_day": "Mỗi ngày",
        "sel_all_chkbox": "Chọn tất cả",
        "sel_even_day": "Ngày chẵn",
        "sel_odd_day": "Ngày lẻ",
        "custom_dates_chk": "Chọn ngày cụ thể",
        "add_date_btn": "+ Thêm ngày",
        "repeat_chk": "Báo lại sau mỗi N phút",
        "every_lbl": "Mỗi",
        "max_lbl": "Tối đa",
        "min_suffix": " phút",
        "times_suffix": " lần",
        "spin_tooltip": "Nhập số hoặc cuộn chuột",
        "forever_chk": "Vô hạn",
        "final_ring_lbl": "Lần cuối reo tối đa:",
        "browse_music_btn": "♫  Chọn nhạc chuông",
        "clear_music_tooltip": "Xóa nhạc",
        "no_music": "Chưa chọn nhạc",
        "alarm_volume" : "Âm lượng chuông báo",
        "master_volume": "Tổng âm lượng (tất cả báo thức)",
        "settings_default_tts": "Đặt giọng đọc TTS mặc định cho tất cả báo thức",
        "default_tts_apply_existing": "Áp dụng cho báo thức đã tạo",
        "default_tts_apply_new": "Áp dụng cho báo thức mới",
        "settings_default_tts_group": "Giọng đọc TTS mặc định",
        "settings_default_music_group": "Nhạc báo thức mặc định",
        "settings_default_music": "Đặt nhạc báo thức mặc định",
        "default_music_apply_existing": "Áp dụng cho báo thức đã tạo",
        "default_music_apply_new": "Áp dụng cho báo thức mới",
        "choose_default_music_title": "Chọn nhạc báo thức mặc định",
        "no_default_music": "Chưa chọn nhạc mặc định",
        "settings_max_instance_chk": "Chỉ cho phép một thể hiện đang chạy cho mỗi báo thức",
        "settings_config_path_lbl": "Đường dẫn tệp cấu hình:",
        "settings_config_path_browse": "📂 Duyệt...",
        "settings_config_path_title": "Chọn tệp cấu hình",
        "settings_config_path_filter": "Tệp JSON (*.json);;Tất cả tệp (*)",
        "speak_chk": "🔊 Đọc giờ và nội dung khi reo",
        "tts_voice_lbl": "Giọng đọc:",
        "tts_mode_auto": "Tự động (Piper VI khi dùng Tiếng Việt)",
        "tts_mode_piper_vi": "Piper TTS (Tiếng Việt mặc định)",
        "tts_mode_system": "Giọng hệ thống (System TTS)",
        "tts_test_btn": "▶ Nghe thử",
        "table_chk": "📋 Kèm bảng nội dung (thời khóa biểu / dữ liệu bảng)",
        "table_title_lbl": "Tiêu đề bảng biểu:",
        "table_title_placeholder": "VD: Thời khóa biểu học kỳ, Lịch làm việc...",
        "table_add_row": "+ Hàng",
        "table_del_row": "- Hàng",
        "table_rename_row": "Đổi tên hàng",
        "table_add_col": "+ Cột",
        "table_del_col": "- Cột",
        "table_rename_col": "Đổi tên cột",
        "table_template_btn": "Mẫu bảng ▾",
        "table_clear_btn": "Xóa bảng",
        "table_tpl_periods": "Thời khóa biểu (Giờ / Môn / Phòng)",
        "table_tpl_weekly": "Thời khóa biểu theo tuần (T2 - T7)",
        "table_tpl_tasks": "Danh sách công việc / Ghi chú",
        "table_speak_chk": "🔊 Đọc nội dung bảng khi báo thức reo",
        "table_primary_lbl": "Nơi chứa mục chính:",
        "table_axis_row": "Theo Hàng (đọc tên hàng rồi các cột)",
        "table_axis_col": "Theo Cột (đọc tên cột rồi các hàng)",
        "table_read_mode_lbl": "Chế độ đọc bảng:",
        "table_mode_all": "Đọc toàn bộ bảng",
        "table_mode_day_col": "Đọc theo ngày hôm nay (lọc Cột)",
        "table_mode_day_row": "Đọc theo ngày hôm nay (lọc Hàng)",
        "table_col_default": "Cột {i}",
        "table_row_default": "Hàng {i}",
        "table_header_tooltip": "Nhấp đúp vào tiêu đề cột hoặc hàng để đổi tên",
        "table_rename_title": "Đổi tên cột",
        "table_rename_prompt": "Nhập tên mới cho cột:",
        "table_rename_row_title": "Đổi tên hàng",
        "table_rename_row_prompt": "Nhập tên mới cho hàng:",
        "dates_prefix": "Ngày: ",
        "once": "Một lần",
        "default_beep": "Tiếng bíp mặc định",
        "voice_tag": "🔊 Đọc giờ",
        "table_tag": "📋 Bảng {r}×{c}",
        "snoozed_status": "⏳ Báo lại → {time} (lần {cur}/{total})",
        "ring_badge": "⏰  ĐẾN GIỜ BÁO THỨC",
        "snooze_btn": "Báo lại (+{m} phút)",
        "stop_btn": "Tắt",
        "ring_auto_snooze": "Lần {cur}/{total}  •  Tự báo lại sau {s} giây",
        "ring_final": "Lần {cur}/{total}  •  Lần cuối",
        "ring_final_countdown": "Lần {cur}/{total}  •  Lần cuối (tự tắt sau {t})",
        "alarm_card_tooltip": "Nhấp vào thẻ báo thức để chỉnh sửa",
        "ring_scheduled": "Báo thức đã hẹn",
        "choose_music_title": "Chọn file nhạc",
        "audio_filter": "Tệp âm thanh (*.mp3 *.wav *.ogg *.flac)",
        "choose_bg_title": "Chọn ảnh nền",
        "image_filter": "Hình ảnh (*.png *.jpg *.jpeg *.webp *.bmp)",
        "choose_piper_title": "Chọn file model Piper (.onnx)",
        "onnx_filter": "Piper ONNX Model (*.onnx)",
        "piper_title": "Piper TTS (ONNX)",
        "piper_missing_pkg": "Chưa cài đặt thư viện 'piper-tts'.\nHãy cài bằng lệnh:\npip install piper-tts",
        "piper_downloading": "Đang tải giọng tiếng Việt Piper...",
        "piper_download_ok": "Đã tải xong giọng tiếng Việt Piper:\n{path}",
        "piper_download_fail": "Tải giọng Piper thất bại:\n{err}",
        "piper_model_missing": "Chưa tìm thấy model giọng Piper ONNX.\nBạn có muốn tải giọng tiếng Việt mặc định ngay bây giờ không?",
        "piper_test_sample": "Xin chào! Đây là giọng đọc Piper TTS cho báo thức của bạn.",
        "piper_synth_err": "Lỗi tạo giọng nói Piper TTS:\n{err}",
        "tray_show": "Mở Báo thức",
        "tray_add": "+ Thêm báo thức",
        "tray_exit": "Thoát",
    },
}


def tr(lang: str, key: str, **kwargs):
    table = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    val = table.get(key, TRANSLATIONS["en"].get(key, key))
    if isinstance(val, str) and kwargs:
        return val.format(**kwargs)
    return val


def normalize_voice_entries(raw_voices) -> list:
    """Normalize saved ONNX voice list and auto-discover models in PIPER_VOICES_DIR."""
    voices = []
    seen = set()

    def _add(name: str, path: str):
        if not path:
            return
        norm = os.path.normcase(os.path.abspath(path))
        if norm in seen:
            return
        seen.add(norm)
        display = (name or "").strip() or Path(path).stem
        voices.append({"name": display, "path": path})

    for item in (raw_voices or []):
        if isinstance(item, dict):
            _add(item.get("name", ""), item.get("path", ""))
        elif isinstance(item, str):
            _add(Path(item).stem, item)

    if os.path.isdir(PIPER_VOICES_DIR):
        for fname in sorted(os.listdir(PIPER_VOICES_DIR)):
            if fname.lower().endswith(".onnx"):
                fpath = os.path.join(PIPER_VOICES_DIR, fname)
                _add(Path(fname).stem, fpath)

    return voices


def find_piper_vi_model(custom_path: str = "", voices: list = None) -> str:
    if custom_path and os.path.isfile(custom_path):
        return custom_path
    candidates = [
        os.path.join(PIPER_VOICES_DIR, f"{DEFAULT_PIPER_VI_MODEL}.onnx"),
        os.path.join(BASE_DIR, f"{DEFAULT_PIPER_VI_MODEL}.onnx"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    for v in (voices or []):
        p = v.get("path", "")
        if p and os.path.isfile(p):
            return p
    if os.path.isdir(PIPER_VOICES_DIR):
        for fname in sorted(os.listdir(PIPER_VOICES_DIR)):
            if fname.lower().endswith(".onnx"):
                return os.path.join(PIPER_VOICES_DIR, fname)
    return ""


def _is_generic_header(hdr: str) -> bool:
    s = (hdr or "").strip().lower()
    if not s:
        return True
    if re.fullmatch(r"(column|col|cột|row|hàng)\s*\d+", s):
        return True
    if re.fullmatch(r"\d+", s):
        return True
    return False


_DAY_SYNONYMS = {
    1: ["thứ 2", "thứ hai", "thu 2", "thu hai", "t2", "monday", "mon"],
    2: ["thứ 3", "thứ ba", "thu 3", "thu ba", "t3", "tuesday", "tue"],
    3: ["thứ 4", "thứ tư", "thu 4", "thu tu", "t4", "wednesday", "wed"],
    4: ["thứ 5", "thứ năm", "thu 5", "thu nam", "t5", "thursday", "thu"],
    5: ["thứ 6", "thứ sáu", "thu 6", "thu sau", "t6", "friday", "fri"],
    6: ["thứ 7", "thứ bảy", "thu 7", "thu bay", "t7", "saturday", "sat"],
    7: ["chủ nhật", "chu nhat", "cn", "sunday", "sun"],
}


def text_matches_date(text: str, target_date: QDate) -> bool:
    s = re.sub(r"\s+", " ", (text or "").strip().lower())
    if not s:
        return False

    date_tokens = [
        target_date.toString("dd/MM/yyyy").lower(),
        target_date.toString("d/M/yyyy").lower(),
        target_date.toString("dd/MM").lower(),
        target_date.toString("d/M").lower(),
        target_date.toString("dd-MM-yyyy").lower(),
        target_date.toString("dd-MM").lower(),
        target_date.toString(Qt.ISODate).lower(),
    ]
    for dt_tok in date_tokens:
        if dt_tok and dt_tok in s:
            return True

    dow = target_date.dayOfWeek()
    for syn in _DAY_SYNONYMS.get(dow, []):
        if re.search(rf"(?<!\w){re.escape(syn)}(?!\w)", s):
            return True
    return False


def get_table_day_matches(
    headers: list,
    row_headers: list,
    trows: list,
    read_mode: str,
    target_date: QDate,
):
    """Return (matched_col_indices, matched_row_indices) for day-filtered modes."""
    num_rows = len(trows)
    num_cols = max(len(headers), max((len(r) for r in trows), default=0))

    if read_mode == "day_col":
        matched_cols = [
            c for c in range(num_cols)
            if c < len(headers) and text_matches_date(headers[c], target_date)
        ]
        return matched_cols, list(range(num_rows))

    if read_mode == "day_row":
        matched_rows = []
        for r in range(num_rows):
            rh = row_headers[r] if r < len(row_headers) else ""
            if text_matches_date(rh, target_date):
                matched_rows.append(r)
            elif _is_generic_header(rh) and trows[r] and text_matches_date(trows[r][0], target_date):
                matched_rows.append(r)
        return list(range(num_cols)), matched_rows

    return list(range(num_cols)), list(range(num_rows))


def build_alarm_speech_text(
    row,
    lang: str,
    force_vi: bool = False,
    target_dt: QDateTime = None,
) -> str:
    use_vi = force_vi or (lang == "vi")
    now = target_dt if target_dt is not None else QDateTime.currentDateTime()
    note = (getattr(row, "name", "") or "").strip()
    has_note = bool(note and note.lower() not in ("alarm", "báo thức"))

    parts = []
    if use_vi:
        parts.append(f"Bây giờ là {now.toString('HH')} giờ {now.toString('mm')} phút.")
    else:
        parts.append(f"It is {now.toString('HH:mm')}.")

    if has_note:
        parts.append(f"{note}.")

    if getattr(row, "table_enabled", False) and getattr(row, "speak_table", True):
        table_title = (getattr(row, "table_title", "") or "").strip()
        if table_title:
            parts.append(f"{table_title}.")

        headers = getattr(row, "table_headers", []) or []
        row_headers = getattr(row, "table_row_headers", []) or []
        trows = getattr(row, "table_rows", []) or []
        primary_axis = getattr(row, "table_primary_axis", "row") or "row"
        read_mode = getattr(row, "table_read_mode", "all") or "all"

        num_rows = len(trows)
        num_cols = max(len(headers), max((len(r) for r in trows), default=0))

        if read_mode in ("day_col", "day_row"):
            sel_cols, sel_rows = get_table_day_matches(
                headers, row_headers, trows, read_mode, now.date()
            )
            if (read_mode == "day_col" and not sel_cols) or (read_mode == "day_row" and not sel_rows):
                parts.append(
                    "Hôm nay không có mục nào trong bảng."
                    if use_vi else
                    "There are no table entries for today."
                )
                return " ".join(parts)
        else:
            sel_cols = list(range(num_cols))
            sel_rows = list(range(num_rows))

        row_sentences = []
        if primary_axis == "col":
            for c in sel_cols:
                ch = headers[c].strip() if c < len(headers) else ""
                cell_phrases = []
                for r in sel_rows:
                    raw_val = trows[r][c] if (r < len(trows) and c < len(trows[r])) else ""
                    val = (raw_val or "").strip()
                    if not val:
                        continue
                    rh = row_headers[r].strip() if r < len(row_headers) else ""
                    if not _is_generic_header(rh):
                        cell_phrases.append(f"{rh}: {val}")
                    else:
                        cell_phrases.append(val)
                if cell_phrases:
                    joined = ", ".join(cell_phrases)
                    if not _is_generic_header(ch):
                        row_sentences.append(f"{ch}: {joined}.")
                    else:
                        row_sentences.append(f"{joined}.")
        else:
            for r in sel_rows:
                rh = row_headers[r].strip() if r < len(row_headers) else ""
                cell_phrases = []
                for c in sel_cols:
                    raw_val = trows[r][c] if (r < len(trows) and c < len(trows[r])) else ""
                    val = (raw_val or "").strip()
                    if not val:
                        continue
                    ch = headers[c].strip() if c < len(headers) else ""
                    if not _is_generic_header(ch):
                        cell_phrases.append(f"{ch}: {val}")
                    else:
                        cell_phrases.append(val)
                if cell_phrases:
                    joined = ", ".join(cell_phrases)
                    if not _is_generic_header(rh):
                        row_sentences.append(f"{rh}: {joined}.")
                    else:
                        row_sentences.append(f"{joined}.")

        if row_sentences:
            parts.extend(row_sentences)

    return " ".join(parts)


def compute_next_trigger_dt(alarm_dict: dict, current_dt: QDateTime):
    """Pure schedule calculation usable by both GUI AlarmRow and CLI."""
    if not alarm_dict.get("enabled", True):
        return None
    t = alarm_dict.get("time")
    if isinstance(t, str):
        t = QTime.fromString(t, "HH:mm")
    if not isinstance(t, QTime) or not t.isValid():
        return None

    weekdays = list(alarm_dict.get("weekdays", []))
    custom_dates = list(alarm_dict.get("custom_dates", []))
    today = current_dt.date()
    now_time = current_dt.time()

    if not weekdays and not custom_dates:
        target_date = today if t > now_time else today.addDays(1)
        return QDateTime(target_date, t)

    best = None
    if weekdays:
        for offset in range(0, 8):
            d = today.addDays(offset)
            if d.dayOfWeek() in weekdays:
                if offset == 0 and t <= now_time:
                    continue
                cand = QDateTime(d, t)
                if best is None or cand < best:
                    best = cand
                break

    for iso in custom_dates:
        d = QDate.fromString(iso, Qt.ISODate)
        if not d.isValid():
            continue
        cand = QDateTime(d, t)
        if cand > current_dt:
            if best is None or cand < best:
                best = cand

    return best


def list_folder_images(folder_path: str) -> list:
    if not folder_path or not os.path.isdir(folder_path):
        return []
    files = []
    try:
        for name in sorted(os.listdir(folder_path), key=lambda s: s.lower()):
            full = os.path.join(folder_path, name)
            if os.path.isfile(full) and Path(name).suffix.lower() in IMAGE_EXTENSIONS:
                files.append(full)
    except OSError:
        return []
    return files


def sort_alarm_dicts(alarms: list) -> list:
    def _key(item: dict):
        parts = str(item.get("time", "99:99")).split(":")
        try:
            return (int(parts[0]), int(parts[1]))
        except (ValueError, IndexError):
            return (99, 99)

    return sorted(alarms, key=_key)


def is_valid_config_path(path: str) -> bool:
    if not path or "\x00" in path:
        return False
    directory = os.path.dirname(path)
    return not directory or os.path.isdir(directory)


_active_config_file = CONFIG_FILE


def init_config_file():
    global _active_config_file
    _active_config_file = CONFIG_FILE
    try:
        with open(CONFIG_PATH_POINTER_FILE, "r", encoding="utf-8") as f:
            candidate = f.read().strip()
    except (OSError, ValueError):
        candidate = ""
    if is_valid_config_path(candidate):
        _active_config_file = candidate


def get_config_file() -> str:
    return _active_config_file


def set_config_file(path: str) -> str:
    global _active_config_file
    path = (path or "").strip()
    if not is_valid_config_path(path):
        path = CONFIG_FILE
    _active_config_file = path
    try:
        with open(CONFIG_PATH_POINTER_FILE, "w", encoding="utf-8") as f:
            f.write(path)
    except (OSError, ValueError):
        pass
    return path


init_config_file()


def load_config_data() -> dict:
    default_cfg = {
        "language": "en",
        "background_image": "",
        "background_folder": "",
        "background_pinned": False,
        "background_rotate_interval": 30,
        "background_opacity": 100,
        "alarm_row_opacity" : A_ROW_BG,
        "master_volume": 100,
        "default_tts_mode": "auto",
        "default_tts_apply_existing": False,
        "default_tts_apply_new": False,
        "default_alarm_music": "",
        "default_music_apply_existing": False,
        "default_music_apply_new": False,
        "max_one_instance_per_alarm": False,
        "alarm_on_top": True,
        "piper_model_path": "",
        "piper_voices": [],
        "alarms": [],
    }
    if not os.path.isfile(get_config_file()):
        default_cfg["piper_voices"] = normalize_voice_entries([])
        return default_cfg

    try:
        with open(get_config_file(), "r", encoding="utf-8") as f:
            payload = json.load(f)
    except (OSError, json.JSONDecodeError):
        default_cfg["piper_voices"] = normalize_voice_entries([])
        return default_cfg

    cfg = dict(default_cfg)
    if payload.get("language") in TRANSLATIONS:
        cfg["language"] = payload["language"]
    cfg["background_image"] = payload.get("background_image", "")
    cfg["background_folder"] = payload.get("background_folder", "")
    cfg["background_pinned"] = bool(payload.get("background_pinned", False))
    try:
        rot_iv = int(payload.get("background_rotate_interval", 30))
    except (TypeError, ValueError):
        rot_iv = 30
    cfg["background_rotate_interval"] = max(5, min(86400, rot_iv))

    try:
        bg_opacity = float(payload.get("background_opacity", 1.0))
    except (TypeError, ValueError):
        bg_opacity = 1.0
    cfg["background_opacity"] = max(0, min(255, bg_opacity))

    try:
        al_row_opacity = float(payload.get("alarm_row_opacity", 1.0))
    except (TypeError, ValueError):
        al_row_opacity = 1.0
    cfg["alarm_row_opacity"] = max(0, min(255, al_row_opacity))

    try:
        master_vol = float(payload.get("master_volume", 100))
    except (TypeError, ValueError):
        master_vol = 100
    cfg["master_volume"] = max(0, min(100, master_vol))

    default_tts_mode = payload.get("default_tts_mode", "auto")
    cfg["default_tts_mode"] = default_tts_mode if isinstance(default_tts_mode, str) else "auto"
    cfg["default_tts_apply_existing"] = bool(payload.get("default_tts_apply_existing", False))
    cfg["default_tts_apply_new"] = bool(payload.get("default_tts_apply_new", False))
    cfg["default_alarm_music"] = payload.get("default_alarm_music", "")
    cfg["default_music_apply_existing"] = bool(payload.get("default_music_apply_existing", False))
    cfg["default_music_apply_new"] = bool(payload.get("default_music_apply_new", False))
    cfg["max_one_instance_per_alarm"] = bool(payload.get("max_one_instance_per_alarm", False))

    cfg["alarm_on_top"] = bool(payload.get("alarm_on_top", True))
    cfg["piper_model_path"] = payload.get("piper_model_path", "")
    cfg["piper_voices"] = normalize_voice_entries(payload.get("piper_voices", []))
    if cfg["piper_model_path"] and os.path.isfile(cfg["piper_model_path"]):
        cfg["piper_voices"] = normalize_voice_entries(
            cfg["piper_voices"] + [{"name": Path(cfg["piper_model_path"]).stem, "path": cfg["piper_model_path"]}]
        )
    raw_alarms = payload.get("alarms", []) if isinstance(payload.get("alarms"), list) else []
    cfg["alarms"] = sort_alarm_dicts(raw_alarms)
    return cfg


def save_config_data(payload: dict):
    try:
        with open(get_config_file(), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


# ==============================================================================
# PART 2: STANDALONE TTS / PIPER ENGINE (DECOUPLED FROM AlarmWindow)
# ==============================================================================

class PiperDownloadThread(QThread):

    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, target_dir: str, model_name: str = DEFAULT_PIPER_VI_MODEL, parent=None):
        super().__init__(parent)
        self.target_dir = target_dir
        self.model_name = model_name

    def run(self):
        try:
            os.makedirs(self.target_dir, exist_ok=True)
            if HAS_PIPER_DOWNLOAD and piper_download_voice is not None:
                piper_download_voice(self.model_name, Path(self.target_dir))
                onnx_path = os.path.join(self.target_dir, f"{self.model_name}.onnx")
                if os.path.isfile(onnx_path):
                    self.finished_ok.emit(onnx_path)
                    return

            onnx_path = os.path.join(self.target_dir, f"{self.model_name}.onnx")
            json_path = os.path.join(self.target_dir, f"{self.model_name}.onnx.json")

            for url, dst in (
                (PIPER_VI_ONNX_URL, onnx_path),
                (PIPER_VI_JSON_URL, json_path),
            ):
                tmp_dst = dst + ".part"
                urllib.request.urlretrieve(url, tmp_dst)
                os.replace(tmp_dst, dst)

            self.finished_ok.emit(onnx_path)
        except Exception as exc:
            self.failed.emit(str(exc))


class PiperSynthThread(QThread):

    finished_wav = Signal(str, int, object)
    failed = Signal(str, int)

    def __init__(
        self,
        model_path: str,
        text: str,
        out_wav: str,
        request_id: int,
        cached_voice=None,
        parent=None,
    ):
        super().__init__(parent)
        self.model_path = model_path
        self.text = text
        self.out_wav = out_wav
        self.request_id = request_id
        self.cached_voice = cached_voice

    def run(self):
        try:
            if not HAS_PIPER or PiperVoice is None:
                raise RuntimeError("piper-tts is not installed")

            voice = self.cached_voice
            if voice is None:
                cfg_path = self.model_path + ".json"
                if os.path.isfile(cfg_path):
                    try:
                        voice = PiperVoice.load(self.model_path, config_path=cfg_path)
                    except TypeError:
                        voice = PiperVoice.load(self.model_path, cfg_path)
                else:
                    voice = PiperVoice.load(self.model_path)

            with wave.open(self.out_wav, "wb") as wav_file:
                if hasattr(voice, "synthesize_wav"):
                    voice.synthesize_wav(self.text, wav_file)
                else:
                    voice.synthesize(self.text, wav_file)

            self.finished_wav.emit(self.out_wav, self.request_id, voice)
        except Exception as exc:
            self.failed.emit(str(exc), self.request_id)


class AlarmTTSEngine(QObject):
    """Independent TTS & Piper voice manager decoupled from UI windows."""

    speaking_started = Signal(bool)       # is_preview
    speaking_finished = Signal(bool)      # is_preview
    synth_failed = Signal(str, bool)      # err, is_preview
    download_finished = Signal(str)       # onnx_path
    download_failed = Signal(str)         # err
    voices_changed = Signal(list)         # list of {"name", "path"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.voices = normalize_voice_entries([])
        self.default_model_path = ""

        self._voice_cache = {}
        self._piper_synth_thread = None
        self._piper_download_thread = None
        self._synth_request_id = 0
        self._active_is_preview = False

        self._tts_wav_idx = 0
        self._tts_wav_files = [
            os.path.join(tempfile.gettempdir(), "pyalarm_piper_0.wav"),
            os.path.join(tempfile.gettempdir(), "pyalarm_piper_1.wav"),
        ]

        self.tts_player = QMediaPlayer(self)
        self.tts_audio = QAudioOutput(self)
        self.tts_player.setAudioOutput(self.tts_audio)
        self.tts_audio.setVolume(1.0)
        self._pending_volume = 1.0
        self.tts_player.playbackStateChanged.connect(self._on_piper_playback_changed)

        self.system_tts = None
        if HAS_TTS:
            try:
                self.system_tts = QTextToSpeech("winrt", self)
                self.system_tts.stateChanged.connect(self._on_system_tts_state_changed)
            except Exception:
                try:
                    self.system_tts = QTextToSpeech(self)
                    self.system_tts.stateChanged.connect(self._on_system_tts_state_changed)
                except Exception:
                    self.system_tts = None

    def configure(self, voices: list, default_model_path: str = ""):
        self.voices = normalize_voice_entries(voices)
        self.default_model_path = default_model_path or find_piper_vi_model("", self.voices)
        self.voices_changed.emit(self.voices)

    def add_onnx_voice(self, path: str, name: str = "") -> bool:
        if not path or not os.path.isfile(path):
            return False
        display = (name or "").strip() or Path(path).stem
        norm_new = os.path.normcase(os.path.abspath(path))
        updated = []
        replaced = False
        for v in self.voices:
            if os.path.normcase(os.path.abspath(v["path"])) == norm_new:
                updated.append({"name": display, "path": path})
                replaced = True
            else:
                updated.append(v)
        if not replaced:
            updated.append({"name": display, "path": path})
        self.voices = updated
        if not self.default_model_path:
            self.default_model_path = path
        self.voices_changed.emit(self.voices)
        return True

    def remove_onnx_voice(self, path: str):
        norm_target = os.path.normcase(os.path.abspath(path))
        self.voices = [
            v for v in self.voices
            if os.path.normcase(os.path.abspath(v["path"])) != norm_target
        ]
        self._voice_cache.pop(norm_target, None)
        if self.default_model_path and os.path.normcase(os.path.abspath(self.default_model_path)) == norm_target:
            self.default_model_path = find_piper_vi_model("", self.voices)
        self.voices_changed.emit(self.voices)

    def resolve_piper_model(self, tts_mode: str, lang: str) -> str:
        """Resolve which ONNX model path to use, or empty string for System TTS."""
        if tts_mode == "system":
            return ""
        if not HAS_PIPER:
            return ""
        if tts_mode and tts_mode.startswith("piper:"):
            explicit_path = tts_mode[6:]
            if os.path.isfile(explicit_path):
                return explicit_path
            return find_piper_vi_model(self.default_model_path, self.voices)
        if tts_mode == "piper_vi":
            return find_piper_vi_model(self.default_model_path, self.voices)
        if lang == "vi":
            return find_piper_vi_model(self.default_model_path, self.voices)
        return ""

    def can_speak(self, tts_mode: str, lang: str) -> bool:
        if self.resolve_piper_model(tts_mode, lang):
            return True
        return self.system_tts is not None

    def is_busy(self) -> bool:
        if self._piper_synth_thread is not None and self._piper_synth_thread.isRunning():
            return True
        if self.tts_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            return True
        if (
            self.system_tts is not None
            and QTextToSpeech is not None
            and self.system_tts.state() == QTextToSpeech.State.Speaking
        ):
            return True
        return False

    def is_downloading(self) -> bool:
        return self._piper_download_thread is not None and self._piper_download_thread.isRunning()

    def download_default_vi(self):
        if self.is_downloading():
            return
        t = PiperDownloadThread(PIPER_VOICES_DIR, DEFAULT_PIPER_VI_MODEL, self)
        t.finished_ok.connect(self._on_download_ok)
        t.failed.connect(self.download_failed.emit)
        t.finished.connect(lambda th=t: self._on_download_thread_finished(th))
        self._piper_download_thread = t
        t.start()

    def _on_download_ok(self, onnx_path: str):
        self.add_onnx_voice(onnx_path, Path(onnx_path).stem)
        self.default_model_path = onnx_path
        self.download_finished.emit(onnx_path)

    def _on_download_thread_finished(self, th):
        if self._piper_download_thread is th:
            self._piper_download_thread = None
        th.deleteLater()

    def _on_synth_thread_finished(self, th):
        if self._piper_synth_thread is th:
            self._piper_synth_thread = None
        th.deleteLater()

    def speak_alarm(self, row, lang: str, is_preview: bool = False, volume: float = 1.0):
        tts_mode = getattr(row, "tts_mode", "auto")
        model_path = self.resolve_piper_model(tts_mode, lang)
        if model_path:
            force_vi = (lang == "vi") or ("vi_" in os.path.basename(model_path).lower()) or (tts_mode == "piper_vi")
            msg = build_alarm_speech_text(row, lang, force_vi=force_vi)
            self.speak_piper_text(msg, model_path, is_preview=is_preview, volume=volume)
        else:
            msg = build_alarm_speech_text(row, lang, force_vi=False)
            self.speak_system_text(msg, lang, is_preview=is_preview, volume=volume)

    def speak_piper_text(self, text: str, model_path: str, is_preview: bool = False, volume: float = 1.0):
        if self._piper_synth_thread is not None and self._piper_synth_thread.isRunning():
            return

        self._pending_volume = max(0.0, min(1.0, volume))
        self._synth_request_id += 1
        req_id = self._synth_request_id
        self._active_is_preview = is_preview

        self.tts_player.stop()
        self.tts_player.setSource(QUrl())
        self._tts_wav_idx = 1 - self._tts_wav_idx
        out_wav = self._tts_wav_files[self._tts_wav_idx]

        norm_key = os.path.normcase(os.path.abspath(model_path))
        cached = self._voice_cache.get(norm_key)
        t = PiperSynthThread(
            model_path=model_path,
            text=text,
            out_wav=out_wav,
            request_id=req_id,
            cached_voice=cached,
            parent=self,
        )
        t.finished_wav.connect(
            lambda wav, rid, voice, nk=norm_key, prev=is_preview:
            self._on_piper_synth_done(wav, rid, voice, nk, prev)
        )
        t.failed.connect(self._on_piper_synth_failed)
        t.finished.connect(lambda th=t: self._on_synth_thread_finished(th))
        self._piper_synth_thread = t
        t.start()

    def _on_piper_synth_done(
        self, wav_path: str, request_id: int, voice, norm_key: str, is_preview: bool
    ):
        self._voice_cache[norm_key] = voice
        if request_id != self._synth_request_id:
            return
        self._active_is_preview = is_preview
        self.speaking_started.emit(is_preview)
        self.tts_audio.setVolume(self._pending_volume)
        self.tts_player.setSource(QUrl.fromLocalFile(wav_path))
        self.tts_player.play()

    def _on_piper_synth_failed(self, err: str, request_id: int):
        if request_id != self._synth_request_id:
            return
        self.synth_failed.emit(err, self._active_is_preview)

    def _on_piper_playback_changed(self, state):
        if state == QMediaPlayer.PlaybackState.StoppedState:
            self.speaking_finished.emit(self._active_is_preview)

    def speak_system_text(self, text: str, lang: str = "en", is_preview: bool = False, volume: float = 1.0):
        if self.system_tts is None:
            self.synth_failed.emit("System TTS unavailable", is_preview)
            return
        try:
            voices = self.system_tts.availableVoices()
            if not voices:
                self.synth_failed.emit("No System TTS voices available", is_preview)
                return

            vi_voice = None
            en_voice = None
            for v in voices:
                loc = v.locale().name().lower()
                if vi_voice is None and loc.startswith("vi"):
                    vi_voice = v
                elif en_voice is None and loc.startswith("en"):
                    en_voice = v

            if lang == "vi" and vi_voice is not None:
                self.system_tts.setVoice(vi_voice)
            elif en_voice is not None:
                self.system_tts.setVoice(en_voice)

            self._active_is_preview = is_preview
            self.speaking_started.emit(is_preview)
            self.system_tts.setVolume(max(0.0, min(1.0, volume)))
            self.system_tts.say(text)
        except Exception as exc:
            self.synth_failed.emit(str(exc), is_preview)

    def _on_system_tts_state_changed(self, state):
        if QTextToSpeech is not None and state == QTextToSpeech.State.Ready:
            self.speaking_finished.emit(self._active_is_preview)

    def stop(self):
        self._synth_request_id += 1
        self.tts_player.stop()
        self.tts_player.setSource(QUrl())
        if self.system_tts is not None:
            try:
                self.system_tts.stop()
            except Exception:
                pass

    def shutdown(self):
        self.stop()
        for attr in ("_piper_synth_thread", "_piper_download_thread"):
            th = getattr(self, attr, None)
            if th is not None:
                try:
                    if th.isRunning():
                        th.wait(2000)
                except RuntimeError:
                    pass
        for p in self._tts_wav_files:
            if os.path.isfile(p):
                try:
                    os.remove(p)
                except OSError:
                    pass


# ==============================================================================
# PART 3: CLI LOGIC & COMMAND HANDLER
# ==============================================================================

CLI_HELP_TEXT = """PyAlarm CLI - Command Line Interface
====================================
Usage:
  python alarm.py                     Launch GUI window
  python alarm.py gui                 Launch GUI window
  python alarm.py help                Show this CLI help & conventions

Alarm Management (1-based <ID> from `list`):
  python alarm.py list
  python alarm.py add --time HH:MM [--name TEXT] [--days 1,2|mon,tue|all]
                      [--dates YYYY-MM-DD,...] [--music PATH]
                      [--repeat MIN:COUNT|MIN:forever] [--final-min N]
                      [--speak] [--voice VOICE]
  python alarm.py edit <ID> [--time HH:MM] [--name TEXT] [--days ...]
                       [--dates ...] [--music PATH] [--repeat ...] [--final-min N]
                       [--speak | --no-speak] [--voice VOICE]
                       [--enable | --disable]
  python alarm.py enable <ID>
  python alarm.py disable <ID>
  python alarm.py delete <ID>
  python alarm.py next

Voices & TTS:
  python alarm.py voices
  python alarm.py add-voice <PATH.onnx> [--name DISPLAY_NAME]
  python alarm.py remove-voice <ID_OR_NAME_OR_PATH>
  python alarm.py speak "TEXT" [--voice auto|system|NAME|PATH]

Settings:
  python alarm.py settings [--lang en|vi] [--ontop on|off] [--bg PATH|reset]
                           [--bg-folder PATH] [--bg-pin on|off] [--bg-interval SEC]

Conventions:
  - <ID> starts at 1 matching `python alarm.py list`.
  - --days accepts 1..7 (1=Mon .. 7=Sun), mon..sun, t2..cn, or `all`.
  - --repeat accepts MIN:COUNT (e.g. 5:3) or MIN:forever (e.g. 10:forever).
  - --voice accepts `auto`, `system`, a registered ONNX voice name, or a .onnx path.
"""


def _parse_days_arg(days_str: str) -> list:
    if not days_str or days_str.strip().lower() in ("none", "clear"):
        return []
    raw = days_str.strip().lower()
    if raw in ("all", "everyday", "daily"):
        return [1, 2, 3, 4, 5, 6, 7]
    mapping = {
        "1": 1, "mon": 1, "monday": 1, "t2": 1,
        "2": 2, "tue": 2, "tuesday": 2, "t3": 2,
        "3": 3, "wed": 3, "wednesday": 3, "t4": 3,
        "4": 4, "thu": 4, "thursday": 4, "t5": 4,
        "5": 5, "fri": 5, "friday": 5, "t6": 5,
        "6": 6, "sat": 6, "saturday": 6, "t7": 6,
        "7": 7, "sun": 7, "sunday": 7, "cn": 7,
    }
    res = set()
    for tok in raw.split(","):
        tok = tok.strip()
        if tok in mapping:
            res.add(mapping[tok])
        else:
            raise ValueError(f"Invalid weekday token: '{tok}'")
    return sorted(res)


def _parse_dates_arg(dates_str: str) -> list:
    if not dates_str or dates_str.strip().lower() in ("none", "clear"):
        return []
    res = []
    for tok in dates_str.split(","):
        tok = tok.strip()
        d = QDate.fromString(tok, Qt.ISODate)
        if not d.isValid():
            d = QDate.fromString(tok, "dd/MM/yyyy")
        if not d.isValid():
            raise ValueError(f"Invalid date '{tok}'. Use YYYY-MM-DD or dd/MM/yyyy.")
        iso = d.toString(Qt.ISODate)
        if iso not in res:
            res.append(iso)
    return sorted(res)


def _parse_repeat_arg(rep_str: str):
    if not rep_str or rep_str.strip().lower() in ("off", "none"):
        return False, 5, False, 3
    parts = rep_str.strip().lower().split(":")
    if len(parts) != 2:
        raise ValueError("Use MIN:COUNT (e.g. 5:3) or MIN:forever")
    interval = max(1, min(180, int(parts[0])))
    if parts[1] in ("forever", "inf", "∞"):
        return True, interval, True, 3
    count = max(1, min(99, int(parts[1])))
    return True, interval, False, count


def _resolve_cli_voice_arg(voice_arg: str, cfg: dict) -> str:
    if not voice_arg:
        return "auto"
    v = voice_arg.strip()
    low = v.lower()
    if low in ("auto", "system", "piper_vi"):
        return low
    if v.startswith("piper:") and os.path.isfile(v[6:]):
        return v
    if os.path.isfile(v):
        return f"piper:{os.path.abspath(v)}"
    for entry in cfg.get("piper_voices", []):
        if entry["name"].lower() == low or os.path.basename(entry["path"]).lower() == low:
            return f"piper:{entry['path']}"
    raise ValueError(f"Voice '{voice_arg}' not found. Run `python alarm.py voices` to inspect.")


def run_cli(argv: list):
    """Execute CLI commands. Returns exit code int, or None to launch GUI."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if not argv:
        return None

    first = argv[0].strip().lower()
    if first == "gui":
        return None
    if first in ("help", "-h", "--help", "/?"):
        print(CLI_HELP_TEXT)
        return 0

    parser = argparse.ArgumentParser(prog="alarm.py", add_help=False)
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("help")
    sub.add_parser("list")
    sub.add_parser("next")
    sub.add_parser("voices")

    p_add = sub.add_parser("add")
    p_add.add_argument("--time", required=True)
    p_add.add_argument("--name", default="")
    p_add.add_argument("--days", default="")
    p_add.add_argument("--dates", default="")
    p_add.add_argument("--music", default="")
    p_add.add_argument("--repeat", default="")
    p_add.add_argument("--final-min", type=int, default=2)
    p_add.add_argument("--speak", action="store_true")
    p_add.add_argument("--voice", default="auto")

    p_edit = sub.add_parser("edit")
    p_edit.add_argument("id", type=int)
    p_edit.add_argument("--time")
    p_edit.add_argument("--name")
    p_edit.add_argument("--days")
    p_edit.add_argument("--dates")
    p_edit.add_argument("--music")
    p_edit.add_argument("--repeat")
    p_edit.add_argument("--final-min", type=int)
    p_edit.add_argument("--speak", dest="speak", action="store_true", default=None)
    p_edit.add_argument("--no-speak", dest="speak", action="store_false")
    p_edit.add_argument("--voice")
    p_edit.add_argument("--enable", dest="enabled", action="store_true", default=None)
    p_edit.add_argument("--disable", dest="enabled", action="store_false")

    for cname in ("enable", "disable", "delete"):
        pc = sub.add_parser(cname)
        pc.add_argument("id", type=int)

    p_av = sub.add_parser("add-voice")
    p_av.add_argument("path")
    p_av.add_argument("--name", default="")

    p_rv = sub.add_parser("remove-voice")
    p_rv.add_argument("target")

    p_sp = sub.add_parser("speak")
    p_sp.add_argument("text")
    p_sp.add_argument("--voice", default="auto")

    p_set = sub.add_parser("settings")
    p_set.add_argument("--lang", choices=["en", "vi"])
    p_set.add_argument("--ontop", choices=["on", "off"])
    p_set.add_argument("--bg")
    p_set.add_argument("--bg-folder")
    p_set.add_argument("--bg-pin", choices=["on", "off"])
    p_set.add_argument("--bg-interval", type=int)

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        print("Invalid CLI arguments. Run `python alarm.py help` for usage.")
        return exc.code or 2

    if not args.cmd or args.cmd == "help":
        print(CLI_HELP_TEXT)
        return 0

    cfg = load_config_data()
    alarms = cfg["alarms"]

    try:
        if args.cmd == "list":
            if not alarms:
                print("No alarms configured.")
                return 0
            for idx, item in enumerate(alarms, start=1):
                state = "ON " if item.get("enabled", True) else "OFF"
                days = item.get("weekdays", [])
                day_txt = ",".join(str(d) for d in days) if days else "-"
                dates_txt = ",".join(item.get("custom_dates", [])) or "-"
                voice_txt = item.get("tts_mode", "auto") if item.get("speak_enabled") else "off"
                tbl = (
                    f"{len(item.get('table_rows', []))}x{len(item.get('table_headers', []))}"
                    if item.get("table_enabled") else "no"
                )
                print(
                    f"[{idx}] [{state}] {item.get('time', '??:??')} | {item.get('name', 'Alarm')} "
                    f"| days={day_txt} | dates={dates_txt} | voice={voice_txt} | table={tbl}"
                )
            return 0

        if args.cmd == "add":
            t = QTime.fromString(args.time.strip(), "HH:mm")
            if not t.isValid():
                raise ValueError("Invalid --time format. Use HH:MM (24-hour, e.g. 07:30).")
            rep_on, rep_int, rep_for, rep_cnt = _parse_repeat_arg(args.repeat)
            default_music = args.music.strip()
            if not default_music and cfg.get("default_music_apply_new") and cfg.get("default_alarm_music"):
                default_music = cfg["default_alarm_music"]
            new_alarm = {
                "time": t.toString("HH:mm"),
                "name": args.name.strip() or tr(cfg["language"], "default_alarm_name"),
                "music_path": default_music,
                "enabled": True,
                "weekdays": _parse_days_arg(args.days),
                "custom_dates": _parse_dates_arg(args.dates),
                "repeat_enabled": rep_on,
                "repeat_interval": rep_int,
                "repeat_forever": rep_for,
                "repeat_count": rep_cnt,
                "final_ring_minutes": max(1, min(120, args.final_min)),
                "speak_enabled": bool(args.speak),
                "tts_mode": _resolve_cli_voice_arg(args.voice, cfg),
                "table_enabled": False,
                "table_title": "",
                "table_headers": [],
                "table_row_headers": [],
                "table_rows": [],
                "table_primary_axis": "row",
                "table_read_mode": "all",
                "speak_table": True,
            }
            alarms.append(new_alarm)
            cfg["alarms"] = sort_alarm_dicts(alarms)
            save_config_data(cfg)
            new_idx = cfg["alarms"].index(new_alarm) + 1
            print(f"Added alarm [{new_idx}]: {new_alarm['time']} - {new_alarm['name']}")
            return 0

        if args.cmd in ("edit", "enable", "disable", "delete"):
            idx = args.id - 1
            if idx < 0 or idx >= len(alarms):
                raise ValueError(f"Alarm ID {args.id} out of range (1..{len(alarms)}).")
            item = alarms[idx]

            if args.cmd == "delete":
                removed = alarms.pop(idx)
                save_config_data(cfg)
                print(f"Deleted alarm [{args.id}]: {removed.get('time')} - {removed.get('name')}")
                return 0

            if args.cmd == "enable":
                item["enabled"] = True
                save_config_data(cfg)
                print(f"Enabled alarm [{args.id}].")
                return 0

            if args.cmd == "disable":
                item["enabled"] = False
                save_config_data(cfg)
                print(f"Disabled alarm [{args.id}].")
                return 0

            if args.time is not None:
                t = QTime.fromString(args.time.strip(), "HH:mm")
                if not t.isValid():
                    raise ValueError("Invalid --time format. Use HH:MM.")
                item["time"] = t.toString("HH:mm")
            if args.name is not None:
                item["name"] = args.name.strip() or item.get("name", "Alarm")
            if args.days is not None:
                item["weekdays"] = _parse_days_arg(args.days)
            if args.dates is not None:
                item["custom_dates"] = _parse_dates_arg(args.dates)
            if args.music is not None:
                item["music_path"] = "" if args.music.lower() in ("none", "clear") else args.music
            if args.repeat is not None:
                ro, ri, rf, rc = _parse_repeat_arg(args.repeat)
                item["repeat_enabled"] = ro
                item["repeat_interval"] = ri
                item["repeat_forever"] = rf
                item["repeat_count"] = rc
            if args.speak is not None:
                item["speak_enabled"] = args.speak
            if args.voice is not None:
                item["tts_mode"] = _resolve_cli_voice_arg(args.voice, cfg)
            if args.final_min is not None:
                item["final_ring_minutes"] = max(1, min(120, args.final_min))
            if args.enabled is not None:
                item["enabled"] = args.enabled

            cfg["alarms"] = sort_alarm_dicts(alarms)
            save_config_data(cfg)
            new_idx = cfg["alarms"].index(item) + 1
            print(f"Updated alarm [{new_idx}]: {item.get('time')} - {item.get('name')}")
            return 0

        if args.cmd == "next":
            now = QDateTime.currentDateTime()
            best_dt = None
            best_item = None
            for item in alarms:
                nxt = compute_next_trigger_dt(item, now)
                if nxt is not None and (best_dt is None or nxt < best_dt):
                    best_dt = nxt
                    best_item = item
            if best_dt is None:
                print("No active alarms.")
                return 0
            secs = max(0, now.secsTo(best_dt))
            h, rem = divmod(secs, 3600)
            m, s = divmod(rem, 60)
            print(
                f"Next alarm: {best_dt.toString('yyyy-MM-dd HH:mm')} "
                f"({best_item.get('name', 'Alarm')}) in {h}h {m}m {s}s"
            )
            return 0

        if args.cmd == "voices":
            print(f"Piper TTS package available: {HAS_PIPER}")
            print("Registered / Discovered ONNX voices:")
            if not cfg["piper_voices"]:
                print("  (none)")
            for idx, v in enumerate(cfg["piper_voices"], start=1):
                exists = "OK" if os.path.isfile(v["path"]) else "MISSING"
                print(f"  [{idx}] {v['name']} -> {v['path']} ({exists})")
            print(f"System TTS (QtTextToSpeech) available: {HAS_TTS}")
            return 0

        if args.cmd == "add-voice":
            path = os.path.abspath(args.path)
            if not os.path.isfile(path):
                raise ValueError(f"ONNX file not found: {path}")
            name = args.name.strip() or Path(path).stem
            cfg["piper_voices"] = normalize_voice_entries(
                cfg["piper_voices"] + [{"name": name, "path": path}]
            )
            if not cfg["piper_model_path"]:
                cfg["piper_model_path"] = path
            save_config_data(cfg)
            print(f"Added ONNX voice '{name}': {path}")
            return 0

        if args.cmd == "remove-voice":
            target = args.target.strip()
            voices = cfg["piper_voices"]
            removed = None
            if target.isdigit():
                i = int(target) - 1
                if 0 <= i < len(voices):
                    removed = voices.pop(i)
            else:
                for i, v in enumerate(voices):
                    if v["name"].lower() == target.lower() or os.path.abspath(v["path"]) == os.path.abspath(target):
                        removed = voices.pop(i)
                        break
            if removed is None:
                raise ValueError(f"Voice '{target}' not found.")
            cfg["piper_voices"] = voices
            save_config_data(cfg)
            print(f"Removed voice: {removed['name']}")
            return 0

        if args.cmd == "settings":
            changed = False
            if args.lang is not None:
                cfg["language"] = args.lang
                changed = True
            if args.ontop is not None:
                cfg["alarm_on_top"] = (args.ontop == "on")
                changed = True
            if args.bg is not None:
                if args.bg.lower() in ("reset", "none", "clear"):
                    cfg["background_image"] = ""
                    cfg["background_folder"] = ""
                    cfg["background_pinned"] = False
                else:
                    if not os.path.isfile(args.bg):
                        raise ValueError(f"Background file not found: {args.bg}")
                    cfg["background_image"] = os.path.abspath(args.bg)
                    cfg["background_folder"] = ""
                    cfg["background_pinned"] = True
                changed = True
            if args.bg_folder is not None:
                if not os.path.isdir(args.bg_folder):
                    raise ValueError(f"Background folder not found: {args.bg_folder}")
                folder_abs = os.path.abspath(args.bg_folder)
                imgs = list_folder_images(folder_abs)
                if not imgs:
                    raise ValueError(f"No supported images found in folder: {folder_abs}")
                cfg["background_folder"] = folder_abs
                cfg["background_image"] = imgs[0]
                cfg["background_pinned"] = False
                changed = True
            if args.bg_pin is not None:
                cfg["background_pinned"] = (args.bg_pin == "on")
                changed = True
            if args.bg_interval is not None:
                cfg["background_rotate_interval"] = max(5, min(86400, args.bg_interval))
                changed = True
            if changed:
                save_config_data(cfg)
            print(
                f"Settings: language={cfg['language']}, "
                f"alarm_on_top={cfg['alarm_on_top']}, "
                f"background_image={cfg['background_image'] or '(default)'}, "
                f"background_folder={cfg['background_folder'] or '(none)'}, "
                f"background_pinned={cfg['background_pinned']}, "
                f"background_rotate_interval={cfg['background_rotate_interval']}s"
            )
            return 0

        if args.cmd == "speak":
            tts_mode = _resolve_cli_voice_arg(args.voice, cfg)
            app = QApplication.instance() or QApplication(["alarm.py"])
            engine = AlarmTTSEngine()
            engine.configure(cfg["piper_voices"], cfg["piper_model_path"])
            model_path = engine.resolve_piper_model(tts_mode, cfg["language"])

            status = {"code": 0}

            def _done(_):
                QTimer.singleShot(100, app.quit)

            def _fail(err, _):
                print(f"TTS error: {err}")
                status["code"] = 1
                app.quit()

            engine.speaking_finished.connect(_done)
            engine.synth_failed.connect(_fail)
            QTimer.singleShot(30000, app.quit)

            if model_path:
                engine.speak_piper_text(args.text, model_path, is_preview=True)
            else:
                engine.speak_system_text(args.text, cfg["language"], is_preview=True)

            app.exec()
            engine.shutdown()
            return status["code"]

    except Exception as exc:
        print(f"Error: {exc}")
        return 1

    return 0


# ==============================================================================
# PART 4: USER INTERFACE (PySide6 STYLE, WIDGETS & WINDOWS)
# ==============================================================================


def get_app_icon() -> QIcon:
    if os.path.isfile(ICON_FILE):
        icon = QIcon(ICON_FILE)
        if not icon.isNull():
            return icon

    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)

    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawEllipse(4, 4, 56, 56)

    p.setPen(QPen(QColor("white"), 4, Qt.SolidLine, Qt.RoundCap))
    p.drawEllipse(12, 12, 40, 40)
    p.drawLine(32, 32, 32, 20)
    p.drawLine(32, 32, 42, 36)
    p.end()

    return QIcon(pix)


def get_settings_icon() -> QIcon:
    if os.path.isfile(SETTING_ICON_FILE):
        icon = QIcon(SETTING_ICON_FILE)
        if not icon.isNull():
            return icon

    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)

    p.translate(32, 32)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#dce0ff"))
    for i in range(8):
        p.save()
        p.rotate(i * 45)
        p.drawRoundedRect(-4, -26, 8, 10, 3, 3)
        p.restore()
    p.drawEllipse(-18, -18, 36, 36)

    p.setCompositionMode(QPainter.CompositionMode_Clear)
    p.drawEllipse(-8, -8, 16, 16)
    p.end()

    return QIcon(pix)


class ToggleSwitch(QCheckBox):

    def __init__(self):
        super().__init__()
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)

        p.setBrush(QColor(ACCENT) if self.isChecked() else QColor("#343958"))
        p.drawRoundedRect(self.rect(), 13, 13)

        p.setBrush(QColor("white"))
        p.drawEllipse(23 if self.isChecked() else 3, 3, 20, 20)


# ==============================================================================
# RINGING POPUP DIALOG
# ==============================================================================

class AlarmRingDialog(QDialog):

    snoozed = Signal(object)
    stopped = Signal(object)

    def __init__(self, row, bg_pixmap=None, lang="en", on_top=True, parent=None):
        super().__init__(parent)
        self.row = row
        self.lang = lang
        self.bg_pixmap = bg_pixmap if bg_pixmap is not None else QPixmap()
        self._drag_pos = None
        self.auto_snooze_secs = 45
        self.auto_stop_secs = max(1, int(getattr(row, "final_ring_minutes", 2))) * 60
        self.is_final_timed = False
        self._handled = False

        has_table = row.has_table_content()

        self.setObjectName("ring_dialog")
        flags = Qt.Dialog | Qt.FramelessWindowHint
        if on_top:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_DeleteOnClose, True)

        card_layout = QVBoxLayout(self)
        card_layout.setContentsMargins(28, 22, 28, 22)
        card_layout.setSpacing(10)

        self.badge = QLabel()
        self.badge.setAlignment(Qt.AlignCenter)
        self.badge.setStyleSheet(
            "color: #00d4ff; font-size: 12px; font-weight: bold; letter-spacing: 1px;"
        )

        self.time_lbl = QLabel(QTime.currentTime().toString("HH:mm"))
        self.time_lbl.setAlignment(Qt.AlignCenter)
        self.time_lbl.setStyleSheet("font-size: 46px; font-weight: bold; color: white;")

        self.name_lbl = QLabel(row.name or tr(self.lang, "default_alarm_name"))
        self.name_lbl.setAlignment(Qt.AlignCenter)
        self.name_lbl.setWordWrap(True)
        self.name_lbl.setStyleSheet("font-size: 16px; color: #e8ebff;")

        self.table_title_lbl = None
        self.table_view = None
        if has_table:
            t_title = (getattr(row, "table_title", "") or "").strip()
            if t_title:
                self.table_title_lbl = QLabel(t_title)
                self.table_title_lbl.setAlignment(Qt.AlignCenter)
                self.table_title_lbl.setStyleSheet(
                    "font-size: 14px; font-weight: bold; color: #c9ceff;"
                )

            self.table_view = QTableWidget()
            self.table_view.setEditTriggers(QAbstractItemView.NoEditTriggers)
            self.table_view.setSelectionMode(QAbstractItemView.NoSelection)
            self.table_view.setAlternatingRowColors(True)
            self.table_view.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

            headers = row.table_headers
            r_headers = getattr(row, "table_row_headers", []) or []
            indexed_rows = [
                (idx, r) for idx, r in enumerate(row.table_rows)
                if any((c or "").strip() for c in r)
            ]
            cols = max(len(headers), max((len(r) for _, r in indexed_rows), default=0))
            self.table_view.setColumnCount(cols)
            self.table_view.setRowCount(len(indexed_rows))

            padded_headers = [
                headers[i] if i < len(headers) else tr(self.lang, "table_col_default", i=i + 1)
                for i in range(cols)
            ]
            self.table_view.setHorizontalHeaderLabels(padded_headers)

            show_row_hdrs = any(
                orig_idx < len(r_headers) and not _is_generic_header(r_headers[orig_idx])
                for orig_idx, _ in indexed_rows
            )
            self.table_view.verticalHeader().setVisible(show_row_hdrs)
            if show_row_hdrs:
                v_labels = [
                    r_headers[orig_idx]
                    if (orig_idx < len(r_headers) and r_headers[orig_idx].strip())
                    else str(orig_idx + 1)
                    for orig_idx, _ in indexed_rows
                ]
                self.table_view.setVerticalHeaderLabels(v_labels)

            read_mode = getattr(row, "table_read_mode", "all")
            hl_cols, hl_rows = set(), set()
            if read_mode in ("day_col", "day_row"):
                mc, mr = get_table_day_matches(
                    headers, r_headers, row.table_rows, read_mode, QDate.currentDate()
                )
                if read_mode == "day_col":
                    hl_cols = set(mc)
                else:
                    hl_rows = set(mr)

            for r_pos, (orig_idx, r_vals) in enumerate(indexed_rows):
                for c_idx in range(cols):
                    val = r_vals[c_idx] if c_idx < len(r_vals) else ""
                    item = QTableWidgetItem(val)
                    if c_idx in hl_cols or orig_idx in hl_rows:
                        item.setBackground(QColor(124, 92, 255, 75))
                    self.table_view.setItem(r_pos, c_idx, item)
            tbl_h = min(340, max(150, 40 + len(indexed_rows) * 32))
            self.table_view.setMinimumHeight(tbl_h)
            self.table_view.setMaximumHeight(tbl_h)

        self.status_lbl = QLabel()
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setStyleSheet("font-size: 12px; color: #b8c0ea;")

        can_snooze = row.can_repeat_more()
        self.is_final_timed = row.repeat_enabled and (not row.repeat_forever) and (not can_snooze)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.snooze_btn = QPushButton()
        self.snooze_btn.setObjectName("snooze_btn")
        self.snooze_btn.setCursor(Qt.PointingHandCursor)
        self.snooze_btn.clicked.connect(self.on_snooze)
        self.snooze_btn.setVisible(can_snooze)

        self.stop_btn = QPushButton()
        self.stop_btn.setObjectName("stop_btn")
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.clicked.connect(self.on_stop)

        if can_snooze:
            btn_row.addWidget(self.snooze_btn, 1)
        btn_row.addWidget(self.stop_btn, 1)

        card_layout.addWidget(self.badge)
        card_layout.addWidget(self.time_lbl)
        card_layout.addWidget(self.name_lbl)
        if self.table_title_lbl is not None:
            card_layout.addWidget(self.table_title_lbl)
        if self.table_view is not None:
            card_layout.addWidget(self.table_view, 1)
        else:
            card_layout.addStretch()
        card_layout.addWidget(self.status_lbl)
        card_layout.addLayout(btn_row)

        self.countdown_timer = QTimer(self)
        self.countdown_timer.timeout.connect(self._tick_countdown)
        if can_snooze or self.is_final_timed:
            self.countdown_timer.start(1000)

        self.retranslate_ui(self.lang)
        self._fit_to_layout()

    def set_always_on_top(self, on_top: bool):
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on_top)
        if was_visible:
            self.show()

    def set_background_pixmap(self, pixmap: QPixmap):
        self.bg_pixmap = pixmap if pixmap is not None else QPixmap()
        self.update()

    def retranslate_ui(self, lang: str):
        self.lang = lang
        self.badge.setText(tr(lang, "ring_badge"))
        self.snooze_btn.setText(tr(lang, "snooze_btn", m=self.row.repeat_interval))
        self.stop_btn.setText(tr(lang, "stop_btn"))
        self._update_status_text()
        self._fit_to_layout()

    def _fit_to_layout(self):
        if self.layout() is not None:
            self.layout().activate()
        sh = self.layout().sizeHint() if self.layout() is not None else self.sizeHint()
        screen = QApplication.primaryScreen()
        max_w, max_h = 900, 760
        if screen:
            geo = screen.availableGeometry()
            max_w = int(geo.width() * 0.88)
            max_h = int(geo.height() * 0.86)
        min_w = 500 if self.table_view is not None else 380
        w = max(min_w, min(sh.width() + 24, max_w))
        h = max(240, min(sh.height() + 12, max_h))
        self.setMinimumWidth(min(min_w, max_w))
        self.resize(w, h)
        self._center_on_screen()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = self.rect()

        if not self.bg_pixmap.isNull():
            scaled = self.bg_pixmap.scaled(
                rect.size(),
                Qt.KeepAspectRatioByExpanding,
                Qt.SmoothTransformation
            )
            sx = (scaled.width() - rect.width()) // 2
            sy = (scaled.height() - rect.height()) // 2
            p.drawPixmap(0, 0, scaled, sx, sy, rect.width(), rect.height())
            p.fillRect(rect, QColor(10, 12, 30, 150))
        else:
            grad = QLinearGradient(0, 0, rect.width(), rect.height())
            grad.setColorAt(0.0, QColor("#141838"))
            grad.setColorAt(1.0, QColor("#251952"))
            p.fillRect(rect, grad)

        p.setPen(QPen(QColor(ACCENT), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(rect.adjusted(1, 1, -1, -1))

    def _center_on_screen(self):
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = geo.center().x() - self.width() // 2
            y = geo.center().y() - self.height() // 2
            self.move(x, y)

    def _update_status_text(self):
        row = self.row
        if row.repeat_enabled:
            total_txt = "∞" if row.repeat_forever else str(row.repeat_count)
            if row.can_repeat_more():
                self.status_lbl.setText(
                    tr(
                        self.lang,
                        "ring_auto_snooze",
                        cur=row.current_ring,
                        total=total_txt,
                        s=self.auto_snooze_secs,
                    )
                )
            elif self.is_final_timed:
                mm, ss = divmod(max(0, self.auto_stop_secs), 60)
                t_str = f"{mm:02d}:{ss:02d}"
                self.status_lbl.setText(
                    tr(
                        self.lang,
                        "ring_final_countdown",
                        cur=row.current_ring,
                        total=total_txt,
                        t=t_str,
                    )
                )
            else:
                self.status_lbl.setText(
                    tr(self.lang, "ring_final", cur=row.current_ring, total=total_txt)
                )
        else:
            self.status_lbl.setText(tr(self.lang, "ring_scheduled"))

    def _tick_countdown(self):
        if self.row.can_repeat_more():
            self.auto_snooze_secs -= 1
            if self.auto_snooze_secs <= 0:
                self.countdown_timer.stop()
                self.on_snooze()
                return
        elif self.is_final_timed:
            self.auto_stop_secs -= 1
            if self.auto_stop_secs <= 0:
                self.countdown_timer.stop()
                self.on_stop()
                return
        self._update_status_text()

    def close_silently(self):
        self._handled = True
        self.countdown_timer.stop()
        self.close()

    def on_snooze(self):
        if self._handled:
            return
        self._handled = True
        self.countdown_timer.stop()
        self.snoozed.emit(self.row)
        self.close()

    def on_stop(self):
        if self._handled:
            return
        self._handled = True
        self.countdown_timer.stop()
        self.stopped.emit(self.row)
        self.close()

    def closeEvent(self, event):
        self.countdown_timer.stop()
        if not self._handled:
            self._handled = True
            self.stopped.emit(self.row)
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.on_stop()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ==============================================================================
# SEPARATE SETTINGS WINDOW
# ==============================================================================

class WheelSlider(QSlider):
    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta == 0 and not event.pixelDelta().isNull():
            delta = event.pixelDelta().y() or event.pixelDelta().x()
        if delta != 0:
            step = 1 if (event.modifiers() & Qt.ShiftModifier) else self.singleStep()
            direction = 1 if delta > 0 else -1
            new_val = max(self.minimum(), min(self.maximum(), self.value() + direction * step))
            self.setValue(new_val)
            event.accept()
            return
        event.ignore()


class SettingsDialog(QDialog):

    language_changed = Signal(str)
    on_top_changed = Signal(bool)
    background_choose_requested = Signal()
    background_folder_choose_requested = Signal()
    background_next_requested = Signal()
    background_reset_requested = Signal()
    background_pinned_changed = Signal(bool)
    background_interval_changed = Signal(int)
    background_opacity_changed = Signal(int)
    alarm_row_opacity_changed = Signal(int)
    master_volume_changed = Signal(int)
    default_tts_settings_changed = Signal(str, bool, bool)
    default_music_settings_changed = Signal(str, bool, bool)
    max_instance_limit_changed = Signal(bool)
    config_path_changed = Signal(str)
    add_onnx_requested = Signal(str, str)       # path, name
    remove_onnx_requested = Signal(str)         # path
    download_vi_requested = Signal()
    test_voice_requested = Signal(str)          # path

    def __init__(self, parent=None, lang="en"):
        super().__init__(parent)
        self.lang = lang
        self._voices = []
        self._bg_path = ""
        self._bg_folder = ""
        self._bg_pinned = False
        self._bg_interval = 30
        self._bg_opacity = 255
        self._alr_opacity = 255
        self._master_volume = 100
        self._default_tts_mode = "auto"
        self._apply_existing = False
        self._apply_new = False
        self._default_alarm_music = ""
        self._music_apply_existing = False
        self._music_apply_new = False
        self._max_one_instance = False
        self._config_path = CONFIG_FILE
        self._bg_folder_idx = 0
        self._bg_folder_count = 0

        self.setObjectName("dialog_bg")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowIcon(get_settings_icon())

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)
        root.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)

        self.title_lbl = QLabel()
        self.title_lbl.setStyleSheet("font-size: 20px; font-weight: bold;")
        root.addWidget(self.title_lbl)

        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setMinimumHeight(160)
        self._body_widget = QWidget()
        body_lay = QVBoxLayout(self._body_widget)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(12)
        self._scroll_area.setWidget(self._body_widget)
        root.addWidget(self._scroll_area, 1)

        # --- General group ---
        self.general_group = QGroupBox()
        gen_lay = QVBoxLayout(self.general_group)
        gen_lay.setSpacing(10)

        lang_row = QHBoxLayout()
        self.lang_lbl = QLabel()
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("English", "en")
        self.lang_combo.addItem("Tiếng Việt", "vi")
        self.lang_combo.currentIndexChanged.connect(self._on_lang_combo_changed)
        lang_row.addWidget(self.lang_lbl)
        lang_row.addWidget(self.lang_combo, 1)

        self.ontop_chk = QCheckBox()
        self.ontop_chk.toggled.connect(self.on_top_changed.emit)

        self.max_instance_chk = QCheckBox()
        self.max_instance_chk.toggled.connect(self._on_max_instance_toggled)

        config_path_row = QHBoxLayout()
        config_path_row.setSpacing(6)
        self.config_path_lbl = QLabel()
        self.config_path_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.config_path_edit = QLineEdit()
        self.config_path_edit.setClearButtonEnabled(True)
        self.config_path_browse_btn = QPushButton()
        self.config_path_browse_btn.setObjectName("browsef_btn")
        self.config_path_browse_btn.setCursor(Qt.PointingHandCursor)
        self.config_path_edit.editingFinished.connect(self._on_config_path_edited)
        self.config_path_browse_btn.clicked.connect(self._on_browse_config_path)
        config_path_row.addWidget(self.config_path_lbl)
        config_path_row.addWidget(self.config_path_edit, 1)
        config_path_row.addWidget(self.config_path_browse_btn)

        gen_lay.addLayout(lang_row)
        gen_lay.addWidget(self.ontop_chk)
        gen_lay.addWidget(self.max_instance_chk)
        gen_lay.addLayout(config_path_row)
        body_lay.addWidget(self.general_group)

        # --- Background group ---
        self.bg_group = QGroupBox()
        bg_lay = QVBoxLayout(self.bg_group)
        bg_lay.setSpacing(8)

        self.bg_path_lbl = QLabel()
        self.bg_path_lbl.setStyleSheet("color: #9ba1cc; font-size: 12px;")
        self.bg_path_lbl.setWordWrap(True)

        bg_btn_row = QHBoxLayout()
        bg_btn_row.setSpacing(6)
        self.bg_choose_btn = QPushButton()
        self.bg_choose_btn.setObjectName("browsef_btn")
        self.bg_choose_btn.setCursor(Qt.PointingHandCursor)
        self.bg_choose_btn.clicked.connect(self.background_choose_requested.emit)

        self.bg_folder_btn = QPushButton()
        self.bg_folder_btn.setObjectName("browsef_btn")
        self.bg_folder_btn.setCursor(Qt.PointingHandCursor)
        self.bg_folder_btn.clicked.connect(self.background_folder_choose_requested.emit)

        self.bg_next_btn = QPushButton()
        self.bg_next_btn.setObjectName("small_btn")
        self.bg_next_btn.setCursor(Qt.PointingHandCursor)
        self.bg_next_btn.clicked.connect(self.background_next_requested.emit)

        self.bg_reset_btn = QPushButton()
        self.bg_reset_btn.setObjectName("small_btn")
        self.bg_reset_btn.setCursor(Qt.PointingHandCursor)
        self.bg_reset_btn.clicked.connect(self.background_reset_requested.emit)

        bg_btn_row.addWidget(self.bg_choose_btn, 1)
        bg_btn_row.addWidget(self.bg_folder_btn, 1)
        bg_btn_row.addWidget(self.bg_next_btn)
        bg_btn_row.addWidget(self.bg_reset_btn)

        self.bg_pin_chk = QCheckBox()
        self.bg_pin_chk.toggled.connect(self._on_bg_pin_toggled)

        bg_iv_row = QHBoxLayout()
        bg_iv_row.setSpacing(8)
        self.bg_interval_lbl = QLabel()
        self.bg_interval_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.bg_interval_spin = QSpinBox()
        self.bg_interval_spin.setRange(5, 86400)
        self.bg_interval_spin.setValue(30)
        self.bg_interval_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.bg_interval_spin.setAlignment(Qt.AlignCenter)
        self.bg_interval_spin.valueChanged.connect(self.background_interval_changed.emit)
        bg_iv_row.addWidget(self.bg_interval_lbl)
        bg_iv_row.addWidget(self.bg_interval_spin, 1)

        bg_op_row = QHBoxLayout()
        bg_op_row.setSpacing(8)
        self.bg_opacity_lbl = QLabel()
        self.bg_opacity_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.bg_opacity_slider = WheelSlider(Qt.Horizontal)
        self.bg_opacity_slider.setRange(0, 255)
        self.bg_opacity_slider.setSingleStep(5)
        self.bg_opacity_slider.setPageStep(15)
        self.bg_opacity_slider.setValue(255)
        self.bg_opacity_slider.setCursor(Qt.PointingHandCursor)
        self.bg_opacity_slider.valueChanged.connect(self._on_bg_opacity_changed)

        self.bg_opacity_val_lbl = QLabel("255")
        self.bg_opacity_val_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.bg_opacity_val_lbl.setMinimumWidth(32)
        self.bg_opacity_val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        bg_op_row.addWidget(self.bg_opacity_lbl)
        bg_op_row.addWidget(self.bg_opacity_slider, 1)
        bg_op_row.addWidget(self.bg_opacity_val_lbl)

        bg_lay.addWidget(self.bg_path_lbl)
        bg_lay.addLayout(bg_btn_row)
        bg_lay.addWidget(self.bg_pin_chk)
        bg_lay.addLayout(bg_iv_row)
        bg_lay.addLayout(bg_op_row)
        body_lay.addWidget(self.bg_group)

        # --- Alarm row opacity ---
        alr_op_row = QHBoxLayout()
        alr_op_row.setSpacing(8)

        self.alr_opacity_lbl = QLabel()
        self.alr_opacity_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")

        self.alr_opacity_slider = WheelSlider(Qt.Horizontal)
        self.alr_opacity_slider.setRange(0, 255)
        self.alr_opacity_slider.setSingleStep(5)
        self.alr_opacity_slider.setPageStep(15)
        self.alr_opacity_slider.setValue(self._alr_opacity)
        self.alr_opacity_slider.setCursor(Qt.PointingHandCursor)
        self.alr_opacity_slider.valueChanged.connect(self._on_alr_opacity_changed)

        self.alr_opacity_val_lbl = QLabel(str(self._alr_opacity))
        self.alr_opacity_val_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.alr_opacity_val_lbl.setMinimumWidth(32)
        self.alr_opacity_val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        alr_op_row.addWidget(self.alr_opacity_lbl)
        alr_op_row.addWidget(self.alr_opacity_slider, 1)
        alr_op_row.addWidget(self.alr_opacity_val_lbl)

        bg_lay.addLayout(alr_op_row)

        # --- Master volume ---
        master_vol_row = QHBoxLayout()
        master_vol_row.setSpacing(8)

        self.master_volume_lbl = QLabel()
        self.master_volume_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")

        self.master_volume_slider = WheelSlider(Qt.Horizontal)
        self.master_volume_slider.setRange(0, 100)
        self.master_volume_slider.setSingleStep(5)
        self.master_volume_slider.setPageStep(15)
        self.master_volume_slider.setValue(self._master_volume)
        self.master_volume_slider.setCursor(Qt.PointingHandCursor)
        self.master_volume_slider.valueChanged.connect(self._on_master_volume_changed)

        self.master_volume_val_lbl = QLabel(str(self._master_volume))
        self.master_volume_val_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.master_volume_val_lbl.setMinimumWidth(32)
        self.master_volume_val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        master_vol_row.addWidget(self.master_volume_lbl)
        master_vol_row.addWidget(self.master_volume_slider, 1)
        master_vol_row.addWidget(self.master_volume_val_lbl)

        bg_lay.addLayout(master_vol_row)


        # --- Default TTS Voice group ---
        self.default_tts_group = QGroupBox()
        tts_lay = QVBoxLayout(self.default_tts_group)
        tts_lay.setSpacing(8)

        tts_row = QHBoxLayout()
        tts_row.setSpacing(8)
        self.default_tts_lbl = QLabel()
        self.default_tts_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.default_tts_mode_combo = QComboBox()
        self.default_tts_mode_combo.currentIndexChanged.connect(self._on_default_tts_voice_changed)
        tts_row.addWidget(self.default_tts_lbl)
        tts_row.addWidget(self.default_tts_mode_combo, 1)

        self.apply_existing_chk = QCheckBox()
        self.apply_existing_chk.toggled.connect(self._on_default_tts_scope_changed)
        self.apply_new_chk = QCheckBox()
        self.apply_new_chk.toggled.connect(self._on_default_tts_scope_changed)

        tts_scope_row = QHBoxLayout()
        tts_scope_row.setSpacing(12)
        tts_scope_row.addWidget(self.apply_existing_chk)
        tts_scope_row.addWidget(self.apply_new_chk)
        tts_scope_row.addStretch()

        tts_lay.addLayout(tts_row)
        tts_lay.addLayout(tts_scope_row)
        body_lay.addWidget(self.default_tts_group)

        # --- Default Alarm Music group ---
        self.default_music_group = QGroupBox()
        dm_lay = QVBoxLayout(self.default_music_group)
        dm_lay.setSpacing(8)

        self.default_music_lbl = QLabel()
        self.default_music_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.default_music_path_lbl = QLabel()
        self.default_music_path_lbl.setStyleSheet("color: #8f95bc; font-size: 12px;")
        self.default_music_path_lbl.setWordWrap(True)
        self.default_music_browse_btn = QPushButton()
        self.default_music_browse_btn.setObjectName("browsef_btn")
        self.default_music_browse_btn.setCursor(Qt.PointingHandCursor)
        self.default_music_browse_btn.clicked.connect(self._on_browse_default_music)
        self.default_music_clear_btn = QPushButton("✕")
        self.default_music_clear_btn.setObjectName("small_btn")
        self.default_music_clear_btn.setFixedWidth(36)
        self.default_music_clear_btn.setCursor(Qt.PointingHandCursor)
        self.default_music_clear_btn.clicked.connect(self._on_clear_default_music)

        dm_btn_row = QHBoxLayout()
        dm_btn_row.setSpacing(6)
        dm_btn_row.addWidget(self.default_music_browse_btn, 1)
        dm_btn_row.addWidget(self.default_music_clear_btn)

        self.music_apply_existing_chk = QCheckBox()
        self.music_apply_existing_chk.toggled.connect(self._on_default_music_scope_changed)
        self.music_apply_new_chk = QCheckBox()
        self.music_apply_new_chk.toggled.connect(self._on_default_music_scope_changed)

        music_scope_row = QHBoxLayout()
        music_scope_row.setSpacing(12)
        music_scope_row.addWidget(self.music_apply_existing_chk)
        music_scope_row.addWidget(self.music_apply_new_chk)
        music_scope_row.addStretch()

        dm_lay.addWidget(self.default_music_lbl)
        dm_lay.addWidget(self.default_music_path_lbl)
        dm_lay.addLayout(dm_btn_row)
        dm_lay.addLayout(music_scope_row)
        body_lay.addWidget(self.default_music_group)

        # --- Piper ONNX Voices group ---
        self.voices_group = QGroupBox()
        v_lay = QVBoxLayout(self.voices_group)
        v_lay.setSpacing(8)

        self.voices_list = QListWidget()
        self.voices_list.setMinimumHeight(130)

        v_btn_row = QHBoxLayout()
        v_btn_row.setSpacing(6)
        self.add_onnx_btn = QPushButton()
        self.download_vi_btn = QPushButton()
        self.remove_voice_btn = QPushButton()
        self.test_voice_btn = QPushButton()

        for b in (
            self.add_onnx_btn,
            self.download_vi_btn,
            self.remove_voice_btn,
            self.test_voice_btn,
        ):
            b.setObjectName("small_btn")
            b.setCursor(Qt.PointingHandCursor)
            v_btn_row.addWidget(b)

        self.add_onnx_btn.clicked.connect(self._on_add_onnx_clicked)
        self.download_vi_btn.clicked.connect(self.download_vi_requested.emit)
        self.remove_voice_btn.clicked.connect(self._on_remove_clicked)
        self.test_voice_btn.clicked.connect(self._on_test_clicked)

        v_lay.addWidget(self.voices_list, 1)
        v_lay.addLayout(v_btn_row)
        body_lay.addWidget(self.voices_group)

        # --- Close button ---
        self.close_btn = QPushButton()
        self.close_btn.setObjectName("add_button")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(self.accept)
        root.addWidget(self.close_btn)

        self.retranslate_ui(self.lang)

    def sync_state(
        self,
        lang: str,
        on_top: bool,
        bg_path: str,
        voices: list,
        downloading: bool = False,
        bg_folder: str = "",
        bg_pinned: bool = False,
        bg_interval: int = 30,
        bg_opacity: int = 255,
        alr_opacity: int = 255,
        master_volume: int = 100,
        default_tts_mode: str = "auto",
        apply_existing: bool = False,
        apply_new: bool = False,
        default_alarm_music: str = "",
        music_apply_existing: bool = False,
        music_apply_new: bool = False,
        max_one_instance: bool = False,
        config_path: str = "",
        bg_folder_idx: int = 0,
        bg_folder_count: int = 0,
    ):
        self.lang = lang
        self._bg_path = bg_path or ""
        self._bg_folder = bg_folder or ""
        self._bg_pinned = bool(bg_pinned)
        self._bg_interval = max(5, int(bg_interval or 30))
        self._bg_opacity = max(0, min(255, int(255 if bg_opacity is None else bg_opacity)))
        self._alr_opacity = max(0, min(255, int(255 if alr_opacity is None else alr_opacity)))
        self._master_volume = max(0, min(100, int(100 if master_volume is None else master_volume)))
        self._default_tts_mode = default_tts_mode or "auto"
        self._apply_existing = bool(apply_existing)
        self._apply_new = bool(apply_new)
        self._default_alarm_music = default_alarm_music or ""
        self._music_apply_existing = bool(music_apply_existing)
        self._music_apply_new = bool(music_apply_new)
        self._max_one_instance = bool(max_one_instance)
        self._config_path = (config_path or "").strip() or CONFIG_FILE
        self._bg_folder_idx = bg_folder_idx
        self._bg_folder_count = bg_folder_count
        self._voices = list(voices or [])

        self.lang_combo.blockSignals(True)
        idx = self.lang_combo.findData(lang)
        self.lang_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.lang_combo.blockSignals(False)

        self.ontop_chk.blockSignals(True)
        self.ontop_chk.setChecked(bool(on_top))
        self.ontop_chk.blockSignals(False)

        self.bg_pin_chk.blockSignals(True)
        self.bg_pin_chk.setChecked(self._bg_pinned)
        self.bg_pin_chk.blockSignals(False)

        self.bg_interval_spin.blockSignals(True)
        self.bg_interval_spin.setValue(self._bg_interval)
        self.bg_interval_spin.blockSignals(False)

        self.bg_opacity_slider.blockSignals(True)
        self.bg_opacity_slider.setValue(self._bg_opacity)
        self.bg_opacity_slider.blockSignals(False)
        self.bg_opacity_val_lbl.setText(str(self._bg_opacity))

        self.alr_opacity_slider.blockSignals(True)
        self.alr_opacity_slider.setValue(self._alr_opacity)
        self.alr_opacity_slider.blockSignals(False)
        self.alr_opacity_val_lbl.setText(str(self._alr_opacity))

        self.master_volume_slider.blockSignals(True)
        self.master_volume_slider.setValue(self._master_volume)
        self.master_volume_slider.blockSignals(False)
        self.master_volume_val_lbl.setText(str(self._master_volume))

        self.apply_existing_chk.blockSignals(True)
        self.apply_existing_chk.setChecked(self._apply_existing)
        self.apply_existing_chk.blockSignals(False)
        self.apply_new_chk.blockSignals(True)
        self.apply_new_chk.setChecked(self._apply_new)
        self.apply_new_chk.blockSignals(False)

        self.max_instance_chk.blockSignals(True)
        self.max_instance_chk.setChecked(self._max_one_instance)
        self.max_instance_chk.blockSignals(False)

        self.config_path_edit.blockSignals(True)
        self.config_path_edit.setText(self._config_path)
        self.config_path_edit.blockSignals(False)

        self.music_apply_existing_chk.blockSignals(True)
        self.music_apply_existing_chk.setChecked(self._music_apply_existing)
        self.music_apply_existing_chk.blockSignals(False)
        self.music_apply_new_chk.blockSignals(True)
        self.music_apply_new_chk.setChecked(self._music_apply_new)
        self.music_apply_new_chk.blockSignals(False)
        self._update_default_music_label()

        self.set_downloading(downloading)
        self.retranslate_ui(lang)
        self._rebuild_voices_list()

    def _on_bg_opacity_changed(self, value: int):
        self._bg_opacity = int(value)
        self.bg_opacity_val_lbl.setText(str(self._bg_opacity))
        self.background_opacity_changed.emit(self._bg_opacity)

    def _on_alr_opacity_changed(self, value : int):
        self._alr_opacity = int(value)
        self.alr_opacity_val_lbl.setText(str(self._alr_opacity))
        self.alarm_row_opacity_changed.emit(self._alr_opacity)

    def _on_master_volume_changed(self, value: int):
        self._master_volume = int(value)
        self.master_volume_val_lbl.setText(str(self._master_volume))
        self.master_volume_changed.emit(self._master_volume)

    def _on_default_tts_voice_changed(self, _):
        self._default_tts_mode = self.default_tts_mode_combo.currentData() or "auto"
        self.default_tts_settings_changed.emit(
            self._default_tts_mode,
            self.apply_existing_chk.isChecked(),
            self.apply_new_chk.isChecked(),
        )

    def _on_default_tts_scope_changed(self, _):
        self._apply_existing = self.apply_existing_chk.isChecked()
        self._apply_new = self.apply_new_chk.isChecked()
        self.default_tts_settings_changed.emit(
            self._default_tts_mode,
            self._apply_existing,
            self._apply_new,
        )

    def _on_max_instance_toggled(self, checked: bool):
        self._max_one_instance = bool(checked)
        self.max_instance_limit_changed.emit(self._max_one_instance)

    def _on_config_path_edited(self):
        self._config_path = self.config_path_edit.text().strip()
        self.config_path_changed.emit(self._config_path)

    def _on_browse_config_path(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr(self.lang, "settings_config_path_title"),
            self._config_path or CONFIG_FILE,
            tr(self.lang, "settings_config_path_filter"),
        )
        if path:
            self._config_path = path
            self.config_path_edit.setText(path)
            self.config_path_changed.emit(path)

    def _on_browse_default_music(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr(self.lang, "choose_default_music_title"),
            "",
            tr(self.lang, "audio_filter"),
        )
        if path:
            self._default_alarm_music = path
            self._update_default_music_label()
            self._emit_default_music_settings()

    def _on_clear_default_music(self):
        self._default_alarm_music = ""
        self._update_default_music_label()
        self._emit_default_music_settings()

    def _on_default_music_scope_changed(self, _):
        self._music_apply_existing = self.music_apply_existing_chk.isChecked()
        self._music_apply_new = self.music_apply_new_chk.isChecked()
        self._emit_default_music_settings()

    def _emit_default_music_settings(self):
        self.default_music_settings_changed.emit(
            self._default_alarm_music,
            self._music_apply_existing,
            self._music_apply_new,
        )

    def _update_default_music_label(self):
        if self._default_alarm_music:
            self.default_music_path_lbl.setText("♫ " + os.path.basename(self._default_alarm_music))
            self.default_music_path_lbl.setToolTip(self._default_alarm_music)
        else:
            self.default_music_path_lbl.setText(tr(self.lang, "no_default_music"))
            self.default_music_path_lbl.setToolTip("")

    def _update_bg_controls_state(self):
        has_folder = bool(self._bg_folder) and self._bg_folder_count > 0
        self.bg_next_btn.setEnabled(has_folder and self._bg_folder_count > 1)
        self.bg_pin_chk.setEnabled(bool(self._bg_path) or has_folder)
        self.bg_interval_spin.setEnabled(has_folder and not self._bg_pinned)

        if has_folder:
            folder_name = os.path.basename(self._bg_folder.rstrip("/\\")) or self._bg_folder
            file_name = os.path.basename(self._bg_path) if self._bg_path else "-"
            if self._bg_pinned:
                self.bg_path_lbl.setText(
                    tr(self.lang, "settings_bg_pinned_folder_status", file=file_name, folder=folder_name)
                )
            else:
                self.bg_path_lbl.setText(
                    tr(
                        self.lang,
                        "settings_bg_folder_status",
                        folder=folder_name,
                        idx=self._bg_folder_idx,
                        total=self._bg_folder_count,
                        file=file_name,
                    )
                )
        elif self._bg_path:
            self.bg_path_lbl.setText("📌 " + os.path.basename(self._bg_path))
        else:
            self.bg_path_lbl.setText(tr(self.lang, "settings_bg_default"))

    def _on_bg_pin_toggled(self, checked: bool):
        self._bg_pinned = bool(checked)
        self._update_bg_controls_state()
        self.background_pinned_changed.emit(self._bg_pinned)

    def set_downloading(self, downloading: bool):
        self.download_vi_btn.setEnabled(not downloading)
        if downloading:
            self.download_vi_btn.setText(tr(self.lang, "piper_downloading"))
        else:
            self.download_vi_btn.setText(tr(self.lang, "settings_download_vi"))

    def retranslate_ui(self, lang: str):
        self.lang = lang
        self.setWindowTitle(tr(lang, "settings_title"))
        self.title_lbl.setText(tr(lang, "settings_title"))
        self.general_group.setTitle(tr(lang, "settings_general"))
        self.lang_lbl.setText(tr(lang, "settings_lang_lbl"))
        self.ontop_chk.setText(tr(lang, "settings_ontop_chk"))
        self.max_instance_chk.setText(tr(lang, "settings_max_instance_chk"))
        self.config_path_lbl.setText(tr(lang, "settings_config_path_lbl"))
        self.config_path_browse_btn.setText(tr(lang, "settings_config_path_browse"))
        self.bg_group.setTitle(tr(lang, "settings_bg_group"))
        self.bg_choose_btn.setText(tr(lang, "settings_change_bg"))
        self.bg_folder_btn.setText(tr(lang, "settings_choose_bg_folder"))
        self.bg_next_btn.setText(tr(lang, "settings_bg_next"))
        self.bg_reset_btn.setText(tr(lang, "settings_reset_bg"))
        self.bg_pin_chk.setText(tr(lang, "settings_bg_pin"))
        self.bg_interval_lbl.setText(tr(lang, "settings_bg_interval_lbl"))
        self.bg_interval_spin.setSuffix(tr(lang, "sec_suffix"))
        self.bg_interval_spin.setToolTip(tr(lang, "spin_tooltip"))
        self.bg_opacity_lbl.setText(tr(lang, "settings_bg_opacity_lbl"))
        self.alr_opacity_lbl.setText(tr(lang, "settings_alr_opacity_lbl"))
        self.master_volume_lbl.setText(tr(lang, "master_volume"))
        self.default_tts_lbl.setText(tr(lang, "settings_default_tts"))
        self.apply_existing_chk.setText(tr(lang, "default_tts_apply_existing"))
        self.apply_new_chk.setText(tr(lang, "default_tts_apply_new"))
        self.default_tts_group.setTitle(tr(lang, "settings_default_tts_group"))
        self.default_music_group.setTitle(tr(lang, "settings_default_music_group"))
        self.default_music_lbl.setText(tr(lang, "settings_default_music"))
        self.default_music_browse_btn.setText(tr(lang, "browse_music_btn"))
        self.default_music_clear_btn.setToolTip(tr(lang, "clear_music_tooltip"))
        self.music_apply_existing_chk.setText(tr(lang, "default_music_apply_existing"))
        self.music_apply_new_chk.setText(tr(lang, "default_music_apply_new"))
        self._update_default_music_label()
        self._update_bg_controls_state()
        self.voices_group.setTitle(tr(lang, "settings_voices_group"))
        self.add_onnx_btn.setText(tr(lang, "settings_add_onnx"))
        if self.download_vi_btn.isEnabled():
            self.download_vi_btn.setText(tr(lang, "settings_download_vi"))
        self.remove_voice_btn.setText(tr(lang, "settings_remove_voice"))
        self.test_voice_btn.setText(tr(lang, "settings_test_voice"))
        self.close_btn.setText(tr(lang, "settings_close"))
        self._rebuild_default_tts_voices()
        self._rebuild_voices_list()
        self._fit_to_layout()

    def _fit_to_layout(self):
        root_lay = self.layout()
        if root_lay is not None:
            root_lay.activate()

        screen = QApplication.primaryScreen()
        max_w, max_h = 760, 780
        min_w, min_h = 440, 420
        if screen:
            geo = screen.availableGeometry()
            max_w = max(320, int(geo.width() * 0.90))
            max_h = max(240, int(geo.height() * 0.85))

        min_w = min(min_w, max_w)
        min_h = min(min_h, max_h)
        sh = self._body_widget.sizeHint()
        w = max(min_w, min(sh.width() + 60, max_w))
        h = max(min_h, min(sh.height() + 150, max_h))

        self.setMinimumSize(min_w, min_h)
        self.resize(w, h)
        if screen:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def _rebuild_default_tts_voices(self):
        current = self._default_tts_mode or "auto"
        self.default_tts_mode_combo.blockSignals(True)
        self.default_tts_mode_combo.clear()
        self.default_tts_mode_combo.addItem(tr(self.lang, "tts_mode_auto"), "auto")
        self.default_tts_mode_combo.addItem(tr(self.lang, "tts_mode_piper_vi"), "piper_vi")
        for v in self._voices:
            self.default_tts_mode_combo.addItem(f"🎙 {v['name']}", f"piper:{v['path']}")
        self.default_tts_mode_combo.addItem(tr(self.lang, "tts_mode_system"), "system")
        idx = self.default_tts_mode_combo.findData(current)
        self.default_tts_mode_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.default_tts_mode_combo.blockSignals(False)
        self._default_tts_mode = self.default_tts_mode_combo.currentData() or "auto"

    def _rebuild_voices_list(self):
        self.voices_list.clear()
        for v in self._voices:
            path = v.get("path", "")
            name = v.get("name", Path(path).stem)
            exists = os.path.isfile(path)
            suffix = "" if exists else f" {tr(self.lang, 'voice_missing_tag')}"
            item = QListWidgetItem(f"🎙 {name}  —  {os.path.basename(path)}{suffix}")
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
            self.voices_list.addItem(item)

    def _on_lang_combo_changed(self, _):
        val = self.lang_combo.currentData()
        if val and val != self.lang:
            self.language_changed.emit(val)

    def _on_add_onnx_clicked(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr(self.lang, "choose_piper_title"),
            PIPER_VOICES_DIR if os.path.isdir(PIPER_VOICES_DIR) else BASE_DIR,
            tr(self.lang, "onnx_filter"),
        )
        if not path:
            return
        default_name = Path(path).stem
        name, ok = QInputDialog.getText(
            self,
            tr(self.lang, "voice_name_title"),
            tr(self.lang, "voice_name_prompt"),
            QLineEdit.Normal,
            default_name,
        )
        if ok:
            self.add_onnx_requested.emit(path, name.strip() or default_name)

    def _on_remove_clicked(self):
        item = self.voices_list.currentItem()
        if not item:
            QMessageBox.information(
                self, tr(self.lang, "piper_title"), tr(self.lang, "voice_select_first")
            )
            return
        self.remove_onnx_requested.emit(item.data(Qt.UserRole))

    def _on_test_clicked(self):
        item = self.voices_list.currentItem()
        path = item.data(Qt.UserRole) if item else ""
        self.test_voice_requested.emit(path)
# ==============================================================================
# ALARM ADD / EDIT DIALOGS
# ==============================================================================

class AlarmDialogBase(QDialog):

    def __init__(self, parent=None, title_key="new_alarm_title", button_key="create_alarm_btn", lang="en"):
        super().__init__(parent)

        self.lang = lang
        self.title_key = title_key
        self.button_key = button_key

        self.setObjectName("dialog_bg")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowIcon(get_app_icon())

        self.music_path = ""
        self.alarm_volume = 50
        self.custom_dates = []
        self.day_buttons = {}
        self._available_voices = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        body = QWidget()
        self._scroll_area = scroll
        self._body_widget = body
        layout = QVBoxLayout(body)
        layout.setContentsMargins(2, 2, 6, 2)
        layout.setSpacing(11)

        self.header_lbl = QLabel()
        self.header_lbl.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(self.header_lbl)

        # --- Time ---
        self.time_edit = QTimeEdit(QTime.currentTime())
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setAlignment(Qt.AlignCenter)
        self.time_edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        layout.addWidget(self.time_edit)

        # --- Name / Note ---
        self.name_lbl = QLabel()
        self.name_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.name_edit = QLineEdit()
        layout.addWidget(self.name_lbl)
        layout.addWidget(self.name_edit)

        # --- Weekdays ---
        self.days_lbl = QLabel()
        self.days_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        layout.addWidget(self.days_lbl)

        days_row = QHBoxLayout()
        days_row.setSpacing(5)
        for day_num in WEEKDAY_KEYS:
            btn = QPushButton()
            btn.setObjectName("day_btn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(32)
            btn.toggled.connect(self._on_day_btn_toggled)
            self.day_buttons[day_num] = btn
            days_row.addWidget(btn)
        layout.addLayout(days_row)

        days_quick_row = QHBoxLayout()
        days_quick_row.setSpacing(6)

        self.sel_all_chkbox = QCheckBox()
        self.sel_all_chkbox.toggled.connect(self._on_sel_all_toggled)

        self.sel_even_day_btn = QPushButton()
        self.sel_even_day_btn.setObjectName("small_btn")
        self.sel_even_day_btn.setCursor(Qt.PointingHandCursor)
        self.sel_even_day_btn.clicked.connect(self._select_even_days)

        self.sel_odd_day_btn = QPushButton()
        self.sel_odd_day_btn.setObjectName("small_btn")
        self.sel_odd_day_btn.setCursor(Qt.PointingHandCursor)
        self.sel_odd_day_btn.clicked.connect(self._select_odd_days)

        days_quick_row.addWidget(self.sel_all_chkbox)
        days_quick_row.addStretch()
        days_quick_row.addWidget(self.sel_even_day_btn)
        days_quick_row.addWidget(self.sel_odd_day_btn)
        layout.addLayout(days_quick_row)

        # --- Custom Dates ---
        self.custom_date_chk = QCheckBox()
        self.custom_date_chk.toggled.connect(self._on_custom_date_toggled)
        layout.addWidget(self.custom_date_chk)

        date_row = QHBoxLayout()
        date_row.setSpacing(8)
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.date_edit.setEnabled(False)

        self.add_date_btn = QPushButton()
        self.add_date_btn.setObjectName("small_btn")
        self.add_date_btn.setCursor(Qt.PointingHandCursor)
        self.add_date_btn.setEnabled(False)
        self.add_date_btn.clicked.connect(self.add_custom_date)

        date_row.addWidget(self.date_edit, 1)
        date_row.addWidget(self.add_date_btn)
        layout.addLayout(date_row)

        self.chips_container = QWidget()
        self.chips_layout = QHBoxLayout(self.chips_container)
        self.chips_layout.setContentsMargins(0, 0, 0, 0)
        self.chips_layout.setSpacing(6)
        self.chips_layout.addStretch()

        self.chips_scroll = QScrollArea()
        self.chips_scroll.setWidgetResizable(True)
        self.chips_scroll.setWidget(self.chips_container)
        self.chips_scroll.setFixedHeight(36)
        self.chips_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chips_scroll.setVisible(False)
        layout.addWidget(self.chips_scroll)

        # --- Repeat Interval ---
        self.repeat_chk = QCheckBox()
        self.repeat_chk.toggled.connect(self._on_repeat_toggled)
        layout.addWidget(self.repeat_chk)

        rep_row = QHBoxLayout()
        rep_row.setSpacing(8)

        self.every_lbl = QLabel()
        self.max_lbl = QLabel()

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 180)
        self.interval_spin.setValue(5)
        self.interval_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.interval_spin.setAlignment(Qt.AlignCenter)

        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 99)
        self.count_spin.setValue(3)
        self.count_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.count_spin.setAlignment(Qt.AlignCenter)

        self.forever_chk = QCheckBox()
        self.forever_chk.toggled.connect(self._on_forever_toggled)

        rep_row.addWidget(self.every_lbl)
        rep_row.addWidget(self.interval_spin, 1)
        rep_row.addWidget(self.max_lbl)
        rep_row.addWidget(self.count_spin, 1)
        rep_row.addWidget(self.forever_chk)
        layout.addLayout(rep_row)

        final_rep_row = QHBoxLayout()
        final_rep_row.setSpacing(8)
        self.final_ring_lbl = QLabel()
        self.final_ring_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.final_ring_spin = QSpinBox()
        self.final_ring_spin.setRange(1, 120)
        self.final_ring_spin.setValue(2)
        self.final_ring_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.final_ring_spin.setAlignment(Qt.AlignCenter)
        final_rep_row.addWidget(self.final_ring_lbl)
        final_rep_row.addWidget(self.final_ring_spin, 1)
        layout.addLayout(final_rep_row)

        self._on_repeat_toggled(False)

        # --- Music & Voice ---
        music_row = QHBoxLayout()
        music_row.setSpacing(8)
        self.browse_btn = QPushButton()
        self.browse_btn.setObjectName("browsef_btn")
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.clicked.connect(self.browse_music)

        self.clear_music_btn = QPushButton("✕")
        self.clear_music_btn.setObjectName("small_btn")
        self.clear_music_btn.setFixedWidth(36)
        self.clear_music_btn.setCursor(Qt.PointingHandCursor)
        self.clear_music_btn.clicked.connect(self.clear_music)

        music_row.addWidget(self.browse_btn, 1)
        music_row.addWidget(self.clear_music_btn)
        layout.addLayout(music_row)

        self.file_label = QLabel()
        self.file_label.setAlignment(Qt.AlignCenter)
        self.file_label.setStyleSheet("color: #8f95bc; font-size: 12px;")
        layout.addWidget(self.file_label)

        self.speak_chk = QCheckBox()
        layout.addWidget(self.speak_chk)

        # Always visible directly inside alarm tab for 1-click voice selection
        self.tts_opts_widget = QWidget()
        tts_opts_row = QHBoxLayout(self.tts_opts_widget)
        tts_opts_row.setContentsMargins(16, 0, 0, 0)
        tts_opts_row.setSpacing(8)

        self.tts_voice_lbl = QLabel()
        self.tts_voice_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.tts_mode_combo = QComboBox()

        self.tts_test_btn = QPushButton()
        self.tts_test_btn.setObjectName("small_btn")
        self.tts_test_btn.setCursor(Qt.PointingHandCursor)
        self.tts_test_btn.clicked.connect(self._on_test_speech)

        tts_opts_row.addWidget(self.tts_voice_lbl)
        tts_opts_row.addWidget(self.tts_mode_combo, 1)
        tts_opts_row.addWidget(self.tts_test_btn)
        layout.addWidget(self.tts_opts_widget)

        # --- Volume ---
        alarm_volume_layout = QVBoxLayout()
        alarm_volume_layout.setSpacing(8)

        self.alarm_volume_lbl = QLabel()
        self.alarm_volume_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")

        self.alarm_volume_slider = WheelSlider(Qt.Horizontal)
        self.alarm_volume_slider.setRange(0, 100)
        self.alarm_volume_slider.setSingleStep(5)
        self.alarm_volume_slider.setPageStep(15)
        self.alarm_volume_slider.setValue(self.alarm_volume)
        self.alarm_volume_slider.setCursor(Qt.PointingHandCursor)
        self.alarm_volume_slider.valueChanged.connect(self._on_alarm_volume_changed)

        self.alarm_volume_val_lbl = QLabel(str(self.alarm_volume))
        self.alarm_volume_val_lbl.setStyleSheet("font-size: 12px; color: #a7add6;")
        self.alarm_volume_val_lbl.setMinimumWidth(32)
        self.alarm_volume_val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        alarm_volume_layout.addWidget(self.alarm_volume_lbl)
        alarm_volume_layout.addWidget(self.alarm_volume_slider, 1)
        alarm_volume_layout.addWidget(self.alarm_volume_val_lbl)
        layout.addLayout(alarm_volume_layout)

        # --- Optional Content Table ---
        self.table_chk = QCheckBox()
        self.table_chk.toggled.connect(self._on_table_toggled)
        layout.addWidget(self.table_chk)

        self.table_section = QFrame()
        self.table_section.setStyleSheet(
            "QFrame { background: rgba(16, 20, 46, 0.55); border: 1px solid #2e3461; border-radius: 12px; }"
        )
        tbl_layout = QVBoxLayout(self.table_section)
        tbl_layout.setContentsMargins(10, 10, 10, 10)
        tbl_layout.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.table_title_lbl = QLabel()
        self.table_title_lbl.setStyleSheet("font-size: 12px; color: #a7add6; border: none;")
        self.table_title_edit = QLineEdit()
        title_row.addWidget(self.table_title_lbl)
        title_row.addWidget(self.table_title_edit, 1)
        tbl_layout.addLayout(title_row)

        tbl_bar1 = QHBoxLayout()
        tbl_bar1.setSpacing(5)
        self.tbl_add_row_btn = QPushButton()
        self.tbl_del_row_btn = QPushButton()
        self.tbl_rename_row_btn = QPushButton()
        self.tbl_add_col_btn = QPushButton()
        self.tbl_del_col_btn = QPushButton()
        self.tbl_rename_col_btn = QPushButton()
        for b in (
            self.tbl_add_row_btn,
            self.tbl_del_row_btn,
            self.tbl_rename_row_btn,
            self.tbl_add_col_btn,
            self.tbl_del_col_btn,
            self.tbl_rename_col_btn,
        ):
            b.setObjectName("small_btn")
            b.setCursor(Qt.PointingHandCursor)
            tbl_bar1.addWidget(b)
        tbl_bar1.addStretch()

        self.tbl_add_row_btn.clicked.connect(self._add_table_row)
        self.tbl_del_row_btn.clicked.connect(self._del_table_row)
        self.tbl_rename_row_btn.clicked.connect(self._rename_current_row)
        self.tbl_add_col_btn.clicked.connect(self._add_table_col)
        self.tbl_del_col_btn.clicked.connect(self._del_table_col)
        self.tbl_rename_col_btn.clicked.connect(self._rename_current_col)

        tbl_bar2 = QHBoxLayout()
        tbl_bar2.setSpacing(6)
        self.tbl_tpl_btn = QPushButton()
        self.tbl_tpl_btn.setObjectName("small_btn")
        self.tbl_tpl_btn.setCursor(Qt.PointingHandCursor)
        self.tbl_tpl_menu = QMenu(self)
        self.act_tpl_periods = QAction(self)
        self.act_tpl_periods.triggered.connect(lambda: self._apply_template("periods"))
        self.act_tpl_weekly = QAction(self)
        self.act_tpl_weekly.triggered.connect(lambda: self._apply_template("weekly"))
        self.act_tpl_tasks = QAction(self)
        self.act_tpl_tasks.triggered.connect(lambda: self._apply_template("tasks"))
        self.tbl_tpl_menu.addAction(self.act_tpl_periods)
        self.tbl_tpl_menu.addAction(self.act_tpl_weekly)
        self.tbl_tpl_menu.addAction(self.act_tpl_tasks)
        self.tbl_tpl_btn.setMenu(self.tbl_tpl_menu)

        self.tbl_clear_btn = QPushButton()
        self.tbl_clear_btn.setObjectName("small_btn")
        self.tbl_clear_btn.setCursor(Qt.PointingHandCursor)
        self.tbl_clear_btn.clicked.connect(self._clear_table_cells)

        tbl_bar2.addWidget(self.tbl_tpl_btn)
        tbl_bar2.addWidget(self.tbl_clear_btn)
        tbl_bar2.addStretch()

        self.table_widget = QTableWidget(3, 3)
        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.setMinimumHeight(210)
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table_widget.horizontalHeader().setDefaultSectionSize(115)
        self.table_widget.horizontalHeader().setStretchLastSection(True)
        self.table_widget.verticalHeader().setDefaultSectionSize(30)
        self.table_widget.verticalHeader().setMinimumWidth(65)
        self.table_widget.horizontalHeader().sectionDoubleClicked.connect(self._rename_column_at)
        self.table_widget.verticalHeader().sectionDoubleClicked.connect(self._rename_row_at)

        self.speak_table_chk = QCheckBox()
        self.speak_table_chk.setChecked(True)

        axis_row = QHBoxLayout()
        axis_row.setSpacing(8)
        self.table_primary_lbl = QLabel()
        self.table_primary_lbl.setStyleSheet("font-size: 12px; color: #a7add6; border: none;")
        self.table_primary_combo = QComboBox()
        self.table_primary_combo.addItem("", "row")
        self.table_primary_combo.addItem("", "col")
        axis_row.addWidget(self.table_primary_lbl)
        axis_row.addWidget(self.table_primary_combo, 1)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        self.table_read_mode_lbl = QLabel()
        self.table_read_mode_lbl.setStyleSheet("font-size: 12px; color: #a7add6; border: none;")
        self.table_read_mode_combo = QComboBox()
        self.table_read_mode_combo.addItem("", "all")
        self.table_read_mode_combo.addItem("", "day_col")
        self.table_read_mode_combo.addItem("", "day_row")
        mode_row.addWidget(self.table_read_mode_lbl)
        mode_row.addWidget(self.table_read_mode_combo, 1)

        tbl_layout.addLayout(tbl_bar1)
        tbl_layout.addLayout(tbl_bar2)
        tbl_layout.addWidget(self.table_widget)
        tbl_layout.addWidget(self.speak_table_chk)
        tbl_layout.addLayout(axis_row)
        tbl_layout.addLayout(mode_row)

        self.table_section.setVisible(False)
        layout.addWidget(self.table_section)

        layout.addStretch()

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        # --- Footer buttons ---
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.cancel_btn = QPushButton()
        self.cancel_btn.setObjectName("small_btn")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)

        self.submit_btn = QPushButton()
        self.submit_btn.setObjectName("add_button")
        self.submit_btn.setCursor(Qt.PointingHandCursor)
        self.submit_btn.clicked.connect(self.on_submit)

        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.submit_btn, 1)
        root.addLayout(btn_row)

        self._init_default_headers()
        self.set_available_voices([])
        self.retranslate_ui(self.lang)

    def _on_alarm_volume_changed(self, value:int):
        self.alarm_volume = int(value)
        self.alarm_volume_val_lbl.setText(str(self.alarm_volume))

    def _find_main_window(self):
        p = self.parent()
        while p is not None:
            if hasattr(p, "preview_speech_text"):
                return p
            p = p.parent()
        return None

    def set_available_voices(self, voices: list):
        current_data = self.tts_mode_combo.currentData()
        self._available_voices = list(voices or [])
        self.tts_mode_combo.clear()
        self.tts_mode_combo.addItem(tr(self.lang, "tts_mode_auto"), "auto")
        self.tts_mode_combo.addItem(tr(self.lang, "tts_mode_piper_vi"), "piper_vi")
        for v in self._available_voices:
            self.tts_mode_combo.addItem(f"🎙 {v['name']}", f"piper:{v['path']}")
        self.tts_mode_combo.addItem(tr(self.lang, "tts_mode_system"), "system")

        if current_data:
            idx = self.tts_mode_combo.findData(current_data)
            if idx >= 0:
                self.tts_mode_combo.setCurrentIndex(idx)

    def _init_default_headers(self):
        cols = self.table_widget.columnCount()
        rows = self.table_widget.rowCount()
        self.table_widget.setHorizontalHeaderLabels(
            [tr(self.lang, "table_col_default", i=i + 1) for i in range(cols)]
        )
        self.table_widget.setVerticalHeaderLabels(
            [tr(self.lang, "table_row_default", i=i + 1) for i in range(rows)]
        )

    def retranslate_ui(self, lang: str):
        self.lang = lang
        title = tr(lang, self.title_key)
        self.setWindowTitle(title)
        self.header_lbl.setText(title)
        self.time_edit.setToolTip(tr(lang, "time_tooltip"))
        self.name_lbl.setText(tr(lang, "name_label"))
        self.name_edit.setPlaceholderText(tr(lang, "name_placeholder"))
        self.days_lbl.setText(tr(lang, "weekdays_label"))

        day_map = tr(lang, "weekdays_short")
        for day_num, btn in self.day_buttons.items():
            btn.setText(day_map[day_num])

        self.sel_all_chkbox.setText(tr(lang, "sel_all_chkbox"))
        self.sel_even_day_btn.setText(tr(lang, "sel_even_day"))
        self.sel_odd_day_btn.setText(tr(lang, "sel_odd_day"))

        self.custom_date_chk.setText(tr(lang, "custom_dates_chk"))
        self.add_date_btn.setText(tr(lang, "add_date_btn"))
        self.repeat_chk.setText(tr(lang, "repeat_chk"))
        self.every_lbl.setText(tr(lang, "every_lbl"))
        self.max_lbl.setText(tr(lang, "max_lbl"))
        self.interval_spin.setSuffix(tr(lang, "min_suffix"))
        self.interval_spin.setToolTip(tr(lang, "spin_tooltip"))
        self.count_spin.setSuffix(tr(lang, "times_suffix"))
        self.count_spin.setToolTip(tr(lang, "spin_tooltip"))
        self.forever_chk.setText(tr(lang, "forever_chk"))
        self.final_ring_lbl.setText(tr(lang, "final_ring_lbl"))
        self.final_ring_spin.setSuffix(tr(lang, "min_suffix"))
        self.final_ring_spin.setToolTip(tr(lang, "spin_tooltip"))
        self.browse_btn.setText(tr(lang, "browse_music_btn"))
        self.clear_music_btn.setToolTip(tr(lang, "clear_music_tooltip"))
        self.file_label.setText(
            "♫ " + os.path.abspath(self.music_path)
            if self.music_path else tr(lang, "no_music")
        )
        self.alarm_volume_lbl.setText(tr(lang, "alarm_volume"))
        self.speak_chk.setText(tr(lang, "speak_chk"))
        self.tts_voice_lbl.setText(tr(lang, "tts_voice_lbl"))
        self.set_available_voices(self._available_voices)
        self.tts_test_btn.setText(tr(lang, "tts_test_btn"))

        self.table_chk.setText(tr(lang, "table_chk"))
        self.table_title_lbl.setText(tr(lang, "table_title_lbl"))
        self.table_title_edit.setPlaceholderText(tr(lang, "table_title_placeholder"))
        self.tbl_add_row_btn.setText(tr(lang, "table_add_row"))
        self.tbl_del_row_btn.setText(tr(lang, "table_del_row"))
        self.tbl_rename_row_btn.setText(tr(lang, "table_rename_row"))
        self.tbl_add_col_btn.setText(tr(lang, "table_add_col"))
        self.tbl_del_col_btn.setText(tr(lang, "table_del_col"))
        self.tbl_rename_col_btn.setText(tr(lang, "table_rename_col"))
        self.tbl_tpl_btn.setText(tr(lang, "table_template_btn"))
        self.tbl_clear_btn.setText(tr(lang, "table_clear_btn"))
        self.act_tpl_periods.setText(tr(lang, "table_tpl_periods"))
        self.act_tpl_weekly.setText(tr(lang, "table_tpl_weekly"))
        self.act_tpl_tasks.setText(tr(lang, "table_tpl_tasks"))
        self.table_widget.horizontalHeader().setToolTip(tr(lang, "table_header_tooltip"))
        self.table_widget.verticalHeader().setToolTip(tr(lang, "table_header_tooltip"))
        self.speak_table_chk.setText(tr(lang, "table_speak_chk"))

        self.table_primary_lbl.setText(tr(lang, "table_primary_lbl"))
        self.table_primary_combo.setItemText(0, tr(lang, "table_axis_row"))
        self.table_primary_combo.setItemText(1, tr(lang, "table_axis_col"))

        self.table_read_mode_lbl.setText(tr(lang, "table_read_mode_lbl"))
        self.table_read_mode_combo.setItemText(0, tr(lang, "table_mode_all"))
        self.table_read_mode_combo.setItemText(1, tr(lang, "table_mode_day_col"))
        self.table_read_mode_combo.setItemText(2, tr(lang, "table_mode_day_row"))

        self.cancel_btn.setText(tr(lang, "cancel_btn"))
        self.submit_btn.setText(tr(lang, self.button_key))
        QTimer.singleShot(0, self._fit_to_layout)

    def _on_sel_all_toggled(self, checked: bool):
        for btn in self.day_buttons.values():
            btn.blockSignals(True)
            btn.setChecked(checked)
            btn.blockSignals(False)

    def _on_day_btn_toggled(self, _checked: bool):
        self._sync_sel_all_chkbox()

    def _sync_sel_all_chkbox(self):
        all_checked = bool(self.day_buttons) and all(
            btn.isChecked() for btn in self.day_buttons.values()
        )
        self.sel_all_chkbox.blockSignals(True)
        self.sel_all_chkbox.setChecked(all_checked)
        self.sel_all_chkbox.blockSignals(False)

    def _select_even_days(self):
        # Thứ 2 (idx 0), Thứ 4 (idx 2), Thứ 6 (idx 4)
        for idx, day_num in enumerate(WEEKDAY_KEYS):
            btn = self.day_buttons[day_num]
            btn.blockSignals(True)
            btn.setChecked(idx in (0, 2, 4))
            btn.blockSignals(False)
        self._sync_sel_all_chkbox()

    def _select_odd_days(self):
        # Thứ 3 (idx 1), Thứ 5 (idx 3), Thứ 7 (idx 5)
        for idx, day_num in enumerate(WEEKDAY_KEYS):
            btn = self.day_buttons[day_num]
            btn.blockSignals(True)
            btn.setChecked(idx in (1, 3, 5))
            btn.blockSignals(False)
        self._sync_sel_all_chkbox()

    def _on_custom_date_toggled(self, checked):
        self.date_edit.setEnabled(checked)
        self.add_date_btn.setEnabled(checked)
        self.chips_scroll.setVisible(checked and len(self.custom_dates) > 0)

    def _on_repeat_toggled(self, checked):
        self.interval_spin.setEnabled(checked)
        self.forever_chk.setEnabled(checked)
        not_forever = checked and not self.forever_chk.isChecked()
        self.count_spin.setEnabled(not_forever)
        self.final_ring_spin.setEnabled(not_forever)

    def _on_forever_toggled(self, checked):
        not_forever = self.repeat_chk.isChecked() and not checked
        self.count_spin.setEnabled(not_forever)
        self.final_ring_spin.setEnabled(not_forever)

    def _on_table_toggled(self, checked):
        self.table_section.setVisible(checked)
        QTimer.singleShot(0, self._fit_to_layout)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._fit_to_layout)

    def _fit_to_layout(self):
        self._body_widget.adjustSize()
        root_lay = self.layout()
        if root_lay is None:
            return
        root_lay.activate()
        body_sh = self._body_widget.sizeHint()

        table_extra_w = 0
        if self.table_section.isVisible():
            cols = max(1, self.table_widget.columnCount())
            rows = max(1, self.table_widget.rowCount())
            table_extra_w = cols * 115 + 115
            ideal_tbl_h = min(320, max(160, 42 + rows * 32))
            self.table_widget.setMinimumHeight(ideal_tbl_h)
            self._body_widget.adjustSize()
            body_sh = self._body_widget.sizeHint()

        screen = QApplication.primaryScreen()
        max_w, max_h = 960, 820
        if screen:
            geo = screen.availableGeometry()
            max_w = int(geo.width() * 0.90)
            max_h = int(geo.height() * 0.88)

        margins = root_lay.contentsMargins()
        footer_h = max(44, self.submit_btn.sizeHint().height())
        w = max(
            420,
            body_sh.width() + margins.left() + margins.right() + 26,
            table_extra_w,
        )
        h = (
            body_sh.height()
            + footer_h
            + margins.top()
            + margins.bottom()
            + root_lay.spacing()
            + 14
        )
        self.setMinimumWidth(min(400, max_w))
        self.resize(min(w, max_w), min(max(360, h), max_h))

    def _add_table_row(self):
        r = self.table_widget.rowCount()
        self.table_widget.insertRow(r)
        self.table_widget.setVerticalHeaderItem(
            r, QTableWidgetItem(tr(self.lang, "table_row_default", i=r + 1))
        )
        QTimer.singleShot(0, self._fit_to_layout)

    def _del_table_row(self):
        rc = self.table_widget.rowCount()
        if rc <= 1:
            return
        cur = self.table_widget.currentRow()
        self.table_widget.removeRow(cur if cur >= 0 else rc - 1)
        QTimer.singleShot(0, self._fit_to_layout)

    def _add_table_col(self):
        c = self.table_widget.columnCount()
        self.table_widget.insertColumn(c)
        self.table_widget.setHorizontalHeaderItem(
            c, QTableWidgetItem(tr(self.lang, "table_col_default", i=c + 1))
        )
        QTimer.singleShot(0, self._fit_to_layout)

    def _del_table_col(self):
        cc = self.table_widget.columnCount()
        if cc <= 1:
            return
        cur = self.table_widget.currentColumn()
        self.table_widget.removeColumn(cur if cur >= 0 else cc - 1)
        QTimer.singleShot(0, self._fit_to_layout)

    def _rename_current_col(self):
        col = self.table_widget.currentColumn()
        self._rename_column_at(col if col >= 0 else 0)

    def _rename_column_at(self, col: int):
        if col < 0 or col >= self.table_widget.columnCount():
            return
        item = self.table_widget.horizontalHeaderItem(col)
        old_name = item.text() if item else tr(self.lang, "table_col_default", i=col + 1)
        new_name, ok = QInputDialog.getText(
            self,
            tr(self.lang, "table_rename_title"),
            tr(self.lang, "table_rename_prompt"),
            QLineEdit.Normal,
            old_name,
        )
        if ok and new_name.strip():
            self.table_widget.setHorizontalHeaderItem(col, QTableWidgetItem(new_name.strip()))

    def _rename_current_row(self):
        row = self.table_widget.currentRow()
        self._rename_row_at(row if row >= 0 else 0)

    def _rename_row_at(self, row: int):
        if row < 0 or row >= self.table_widget.rowCount():
            return
        item = self.table_widget.verticalHeaderItem(row)
        old_name = item.text() if item else tr(self.lang, "table_row_default", i=row + 1)
        new_name, ok = QInputDialog.getText(
            self,
            tr(self.lang, "table_rename_row_title"),
            tr(self.lang, "table_rename_row_prompt"),
            QLineEdit.Normal,
            old_name,
        )
        if ok and new_name.strip():
            self.table_widget.setVerticalHeaderItem(row, QTableWidgetItem(new_name.strip()))

    def _clear_table_cells(self):
        for r in range(self.table_widget.rowCount()):
            for c in range(self.table_widget.columnCount()):
                self.table_widget.setItem(r, c, QTableWidgetItem(""))

    def _apply_template(self, tpl_name: str):
        if tpl_name == "periods":
            if self.lang == "vi":
                self.table_title_edit.setText("Thời khóa biểu trong ngày")
                headers = ["Giờ", "Môn học", "Phòng / Ghi chú"]
                row_headers = ["Tiết 1", "Tiết 2", "Tiết 3"]
                sample_rows = [
                    ["07:00", "Toán", "Phòng A101"],
                    ["09:00", "Tiếng Anh", "Phòng B202"],
                    ["13:30", "Lập trình", "Phòng Lab 1"],
                ]
            else:
                self.table_title_edit.setText("Daily Timetable")
                headers = ["Time", "Subject", "Room / Note"]
                row_headers = ["Period 1", "Period 2", "Period 3"]
                sample_rows = [
                    ["07:00", "Mathematics", "Room A101"],
                    ["09:00", "English", "Room B202"],
                    ["13:30", "Programming", "Lab 1"],
                ]
            self.table_primary_combo.setCurrentIndex(self.table_primary_combo.findData("row"))
            self.table_read_mode_combo.setCurrentIndex(self.table_read_mode_combo.findData("all"))
        elif tpl_name == "weekly":
            if self.lang == "vi":
                self.table_title_edit.setText("Thời khóa biểu tuần")
                headers = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7"]
                row_headers = ["Sáng", "Chiều"]
                sample_rows = [
                    ["Toán", "Văn", "Anh", "Lý", "Hóa", "Tin"],
                    ["Thể dục", "Sinh", "Sử", "Địa", "Tự học", ""],
                ]
            else:
                self.table_title_edit.setText("Weekly Timetable")
                headers = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
                row_headers = ["Morning", "Afternoon"]
                sample_rows = [
                    ["Math", "Lit", "English", "Physics", "Chem", "CS"],
                    ["PE", "Bio", "History", "Geo", "Study", ""],
                ]
            self.table_primary_combo.setCurrentIndex(self.table_primary_combo.findData("col"))
            self.table_read_mode_combo.setCurrentIndex(self.table_read_mode_combo.findData("day_col"))
        else:
            if self.lang == "vi":
                self.table_title_edit.setText("Danh sách công việc")
                headers = ["Công việc", "Thời hạn", "Ghi chú"]
                row_headers = ["Việc 1", "Việc 2", "Việc 3"]
                sample_rows = [
                    ["Kiểm tra email", "08:30", "Ưu tiên"],
                    ["Họp nhóm", "10:00", ""],
                    ["", "", ""],
                ]
            else:
                self.table_title_edit.setText("Checklist")
                headers = ["Task", "Due", "Note"]
                row_headers = ["Task 1", "Task 2", "Task 3"]
                sample_rows = [
                    ["Check emails", "08:30", "Priority"],
                    ["Team meeting", "10:00", ""],
                    ["", "", ""],
                ]
            self.table_primary_combo.setCurrentIndex(self.table_primary_combo.findData("row"))
            self.table_read_mode_combo.setCurrentIndex(self.table_read_mode_combo.findData("all"))
        self._populate_table(headers, sample_rows, row_headers)

    def _populate_table(self, headers, rows, row_headers=None):
        cols = max(1, len(headers))
        rc = max(1, len(rows))
        self.table_widget.clear()
        self.table_widget.setColumnCount(cols)
        self.table_widget.setRowCount(rc)
        padded_headers = [
            headers[i] if i < len(headers) else tr(self.lang, "table_col_default", i=i + 1)
            for i in range(cols)
        ]
        self.table_widget.setHorizontalHeaderLabels(padded_headers)

        r_hdrs = row_headers or []
        padded_row_headers = [
            r_hdrs[i] if (i < len(r_hdrs) and r_hdrs[i].strip())
            else tr(self.lang, "table_row_default", i=i + 1)
            for i in range(rc)
        ]
        self.table_widget.setVerticalHeaderLabels(padded_row_headers)

        for r_idx in range(rc):
            r_vals = rows[r_idx] if r_idx < len(rows) else []
            for c_idx in range(cols):
                val = r_vals[c_idx] if c_idx < len(r_vals) else ""
                self.table_widget.setItem(r_idx, c_idx, QTableWidgetItem(val))

    def _collect_table_data(self):
        cols = self.table_widget.columnCount()
        rows = self.table_widget.rowCount()
        headers = []
        for c in range(cols):
            h_item = self.table_widget.horizontalHeaderItem(c)
            headers.append(
                h_item.text().strip()
                if h_item and h_item.text().strip()
                else tr(self.lang, "table_col_default", i=c + 1)
            )
        row_headers = []
        for r in range(rows):
            v_item = self.table_widget.verticalHeaderItem(r)
            row_headers.append(
                v_item.text().strip()
                if v_item and v_item.text().strip()
                else tr(self.lang, "table_row_default", i=r + 1)
            )
        data_rows = []
        for r in range(rows):
            row_vals = []
            for c in range(cols):
                item = self.table_widget.item(r, c)
                row_vals.append(item.text() if item else "")
            data_rows.append(row_vals)
        return headers, row_headers, data_rows

    def _on_test_speech(self):
        win = self._find_main_window()
        if win is None:
            return
        data = self.collect_data()

        class _TempRow:
            pass

        tmp = _TempRow()
        for k, v in data.items():
            setattr(tmp, k, v)
        win.preview_speech_text(tmp)

    def add_custom_date(self):
        iso = self.date_edit.date().toString(Qt.ISODate)
        if iso not in self.custom_dates:
            self.custom_dates.append(iso)
            self.custom_dates.sort()
            self._rebuild_chips()

    def remove_custom_date(self, iso):
        if iso in self.custom_dates:
            self.custom_dates.remove(iso)
            self._rebuild_chips()

    def _rebuild_chips(self):
        while self.chips_layout.count() > 1:
            item = self.chips_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for iso in self.custom_dates:
            d = QDate.fromString(iso, Qt.ISODate)
            chip = QPushButton(f"{d.toString('dd/MM/yyyy')} ✕")
            chip.setObjectName("date_chip")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _, s=iso: self.remove_custom_date(s))
            self.chips_layout.insertWidget(self.chips_layout.count() - 1, chip)

        self.chips_scroll.setVisible(
            self.custom_date_chk.isChecked() and len(self.custom_dates) > 0
        )
        QTimer.singleShot(0, self._fit_to_layout)

    def browse_music(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr(self.lang, "choose_music_title"),
            "",
            tr(self.lang, "audio_filter"),
        )
        if path:
            self.music_path = path
            self.file_label.setText("♫ " + os.path.abspath(path))

    def clear_music(self):
        self.music_path = ""
        self.file_label.setText(tr(self.lang, "no_music"))

    def collect_data(self):
        weekdays = [d for d, btn in self.day_buttons.items() if btn.isChecked()]
        custom_dates = []
        if self.custom_date_chk.isChecked():
            custom_dates = list(self.custom_dates)
            if not custom_dates:
                custom_dates = [self.date_edit.date().toString(Qt.ISODate)]

        table_headers, table_row_headers, table_rows = self._collect_table_data()

        return {
            "time": self.time_edit.time(),
            "name": self.name_edit.text().strip() or tr(self.lang, "default_alarm_name"),
            "music_path": self.music_path,
            "alarm_volume" : self.alarm_volume,
            "weekdays": weekdays,
            "custom_dates": custom_dates,
            "repeat_enabled": self.repeat_chk.isChecked(),
            "repeat_interval": self.interval_spin.value(),
            "repeat_forever": self.forever_chk.isChecked(),
            "repeat_count": self.count_spin.value(),
            "final_ring_minutes": self.final_ring_spin.value(),
            "speak_enabled": self.speak_chk.isChecked(),
            "tts_mode": self.tts_mode_combo.currentData() or "auto",
            "table_enabled": self.table_chk.isChecked(),
            "table_title": self.table_title_edit.text().strip(),
            "table_headers": table_headers,
            "table_row_headers": table_row_headers,
            "table_rows": table_rows,
            "table_primary_axis": self.table_primary_combo.currentData() or "row",
            "table_read_mode": self.table_read_mode_combo.currentData() or "all",
            "speak_table": self.speak_table_chk.isChecked(),
        }

    def load_data(self, data):
        self.time_edit.setTime(data.get("time", QTime.currentTime()))
        self.name_edit.setText(data.get("name", ""))
        self.music_path = data.get("music_path", "")

        self.alarm_volume_slider.setValue(int(data.get("alarm_volume", 50)))
        self.alarm_volume = self.alarm_volume_slider.value()
        self.alarm_volume_val_lbl.setText(str(self.alarm_volume))

        self.file_label.setText(
            "♫ " + os.path.basename(self.music_path)
            if self.music_path else tr(self.lang, "no_music")
        )

        weekdays = set(data.get("weekdays", []))
        for d, btn in self.day_buttons.items():
            btn.setChecked(d in weekdays)
        self._sync_sel_all_chkbox()

        self.custom_dates = list(data.get("custom_dates", []))
        has_custom = len(self.custom_dates) > 0
        self.custom_date_chk.setChecked(has_custom)
        if has_custom:
            first_d = QDate.fromString(self.custom_dates[0], Qt.ISODate)
            if first_d.isValid():
                self.date_edit.setDate(first_d)
        else:
            self.date_edit.setDate(QDate.currentDate())
        self._rebuild_chips()

        rep_on = data.get("repeat_enabled", False)
        self.repeat_chk.setChecked(rep_on)
        self.interval_spin.setValue(data.get("repeat_interval", 5))
        self.forever_chk.setChecked(data.get("repeat_forever", False))
        self.count_spin.setValue(data.get("repeat_count", 3))
        self.final_ring_spin.setValue(max(1, int(data.get("final_ring_minutes", 2))))
        self._on_repeat_toggled(rep_on)

        self.speak_chk.setChecked(data.get("speak_enabled", False))

        tts_mode = data.get("tts_mode", "auto")
        idx = self.tts_mode_combo.findData(tts_mode)
        self.tts_mode_combo.setCurrentIndex(idx if idx >= 0 else 0)

        tbl_on = data.get("table_enabled", False)
        self.table_title_edit.setText(data.get("table_title", ""))
        headers = data.get("table_headers") or [
            tr(self.lang, "table_col_default", i=i + 1) for i in range(3)
        ]
        rows = data.get("table_rows") or [["", "", ""], ["", "", ""], ["", "", ""]]
        row_headers = data.get("table_row_headers") or [
            tr(self.lang, "table_row_default", i=i + 1) for i in range(len(rows))
        ]
        self._populate_table(headers, rows, row_headers)
        self.speak_table_chk.setChecked(data.get("speak_table", True))

        p_idx = self.table_primary_combo.findData(data.get("table_primary_axis", "row"))
        self.table_primary_combo.setCurrentIndex(p_idx if p_idx >= 0 else 0)

        m_idx = self.table_read_mode_combo.findData(data.get("table_read_mode", "all"))
        self.table_read_mode_combo.setCurrentIndex(m_idx if m_idx >= 0 else 0)

        self.table_chk.setChecked(tbl_on)
        self._on_table_toggled(tbl_on)

    def on_submit(self):
        raise NotImplementedError


class AddAlarmWindow(AlarmDialogBase):

    alarm_created = Signal(dict)

    def __init__(self, parent=None, lang="en"):
        super().__init__(
            parent,
            title_key="new_alarm_title",
            button_key="create_alarm_btn",
            lang=lang,
        )

    def reset(self, default_tts_mode: str = "auto"):
        self.load_data({
            "time": QTime.currentTime(),
            "name": "",
            "music_path": "",
            "alarm_volume": 50,
            "weekdays": [],
            "custom_dates": [],
            "repeat_enabled": False,
            "repeat_interval": 5,
            "repeat_forever": False,
            "repeat_count": 3,
            "final_ring_minutes": 2,
            "speak_enabled": False,
            "tts_mode": default_tts_mode or "auto",
            "table_enabled": False,
            "table_title": "",
            "table_headers": [
                tr(self.lang, "table_col_default", i=i + 1) for i in range(3)
            ],
            "table_row_headers": [
                tr(self.lang, "table_row_default", i=i + 1) for i in range(3)
            ],
            "table_rows": [["", "", ""], ["", "", ""], ["", "", ""]],
            "table_primary_axis": "row",
            "table_read_mode": "all",
            "speak_table": True,
        })
        self.name_edit.setFocus()

    def on_submit(self):
        self.alarm_created.emit(self.collect_data())
        self.accept()


class EditAlarmWindow(AlarmDialogBase):

    saved = Signal(dict)

    def __init__(self, parent=None, lang="en"):
        super().__init__(
            parent,
            title_key="edit_alarm_title",
            button_key="save_changes_btn",
            lang=lang,
        )

    def on_submit(self):
        self.saved.emit(self.collect_data())
        self.accept()


# ==============================================================================
# ALARM ROW WIDGET
# ==============================================================================

class AlarmRow(QFrame):

    delete_requested = Signal(object)
    edit_requested = Signal(object)
    toggled_changed = Signal(object, bool)

    def __init__(self, data, lang="en", voices=None):
        super().__init__()
        self.setObjectName("row")
        self.lang = lang

        self.time = data["time"]
        self.name = data["name"]
        self.music_path = data.get("music_path", "")
        self.alarm_volume = data.get("alarm_volume", 50)
        self.weekdays = list(data.get("weekdays", []))
        self.custom_dates = list(data.get("custom_dates", []))
        self.repeat_enabled = data.get("repeat_enabled", False)
        self.repeat_interval = data.get("repeat_interval", 5)
        self.repeat_forever = data.get("repeat_forever", False)
        self.repeat_count = data.get("repeat_count", 3)
        self.final_ring_minutes = max(1, int(data.get("final_ring_minutes", 2)))
        self._card_pressed = False
        self.setCursor(Qt.PointingHandCursor)
        self.speak_enabled = data.get("speak_enabled", False)
        self.tts_mode = data.get("tts_mode", "auto")
        self.table_enabled = data.get("table_enabled", False)
        self.table_title = data.get("table_title", "")
        self.table_headers = list(data.get("table_headers", []))
        self.table_row_headers = list(data.get("table_row_headers", []))
        self.table_rows = [list(r) for r in data.get("table_rows", [])]
        self.table_primary_axis = data.get("table_primary_axis", "row")
        self.table_read_mode = data.get("table_read_mode", "all")
        self.speak_table = data.get("speak_table", True)

        self.fired_key = ""
        self.snooze_dt = None
        self.current_ring = 0

        self.time_label = QLabel()
        self.time_label.setObjectName("row_time")

        self.name_label = QLabel()
        self.name_label.setObjectName("row_name")

        self.schedule_label = QLabel()
        self.schedule_label.setObjectName("row_meta")

        self.meta_label = QLabel()
        self.meta_label.setObjectName("row_meta")

        self.snooze_label = QLabel()
        self.snooze_label.setObjectName("row_snooze")
        self.snooze_label.setVisible(False)

        self.toggle = ToggleSwitch()
        self.toggle.setChecked(data.get("enabled", True))
        self.toggle.toggled.connect(self.on_toggled)

        self.edit_btn = QPushButton("✎")
        self.edit_btn.setObjectName("edit_btn")
        self.edit_btn.setFixedSize(34, 34)
        self.edit_btn.setCursor(Qt.PointingHandCursor)

        self.del_button = QPushButton("✕")
        self.del_button.setObjectName("del_button")
        self.del_button.setFixedSize(34, 34)
        self.del_button.setCursor(Qt.PointingHandCursor)

        self.edit_btn.clicked.connect(self.show_edit_dialog)
        self.del_button.clicked.connect(lambda: self.delete_requested.emit(self))

        self.edit_dialog = EditAlarmWindow(self, lang=self.lang)
        self.edit_dialog.set_available_voices(voices or [])
        self.edit_dialog.saved.connect(self.on_saved)

        info = QVBoxLayout()
        info.setSpacing(3)
        info.addWidget(self.time_label)
        info.addWidget(self.name_label)
        info.addWidget(self.schedule_label)
        info.addWidget(self.meta_label)
        info.addWidget(self.snooze_label)

        actions = QHBoxLayout()
        actions.setSpacing(5)
        actions.addWidget(self.toggle)
        actions.addWidget(self.edit_btn)
        actions.addWidget(self.del_button)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(17, 13, 12, 13)
        layout.setSpacing(10)
        layout.addLayout(info, 1)
        layout.addLayout(actions)

        self.setToolTip(tr(self.lang, "alarm_card_tooltip"))
        self.refresh_labels()
        self._apply_enabled_style(self.toggle.isChecked())


    def set_available_voices(self, voices: list):
        self.edit_dialog.set_available_voices(voices)

    def retranslate_ui(self, lang: str):
        self.lang = lang
        self.setToolTip(tr(lang, "alarm_card_tooltip"))
        self.edit_dialog.retranslate_ui(lang)
        self.refresh_labels()

    def has_table_content(self) -> bool:
        if not self.table_enabled:
            return False
        return any(any((cell or "").strip() for cell in r) for r in self.table_rows)

    def to_dict(self):
        return {
            "time": self.time.toString("HH:mm"),
            "name": self.name,
            "music_path": self.music_path,
            "alarm_volume": self.alarm_volume,
            "enabled": self.toggle.isChecked(),
            "weekdays": self.weekdays,
            "custom_dates": self.custom_dates,
            "repeat_enabled": self.repeat_enabled,
            "repeat_interval": self.repeat_interval,
            "repeat_forever": self.repeat_forever,
            "repeat_count": self.repeat_count,
            "final_ring_minutes": self.final_ring_minutes,
            "speak_enabled": self.speak_enabled,
            "tts_mode": self.tts_mode,
            "table_enabled": self.table_enabled,
            "table_title": self.table_title,
            "table_headers": self.table_headers,
            "table_row_headers": self.table_row_headers,
            "table_rows": self.table_rows,
            "table_primary_axis": self.table_primary_axis,
            "table_read_mode": self.table_read_mode,
            "speak_table": self.speak_table,
        }

    def can_repeat_more(self):
        if not self.repeat_enabled:
            return False
        if self.repeat_forever:
            return True
        return self.current_ring < self.repeat_count

    def matches_date(self, d: QDate) -> bool:
        if not self.weekdays and not self.custom_dates:
            return True
        if d.dayOfWeek() in self.weekdays:
            return True
        if d.toString(Qt.ISODate) in self.custom_dates:
            return True
        return False

    def next_trigger_dt(self, current_dt: QDateTime):
        if not self.toggle.isChecked():
            return None
        if self.snooze_dt is not None:
            return self.snooze_dt
        return compute_next_trigger_dt(self.to_dict(), current_dt)

    def has_future_schedule(self, today: QDate) -> bool:
        if self.weekdays:
            return True
        for iso in self.custom_dates:
            d = QDate.fromString(iso, Qt.ISODate)
            if d.isValid() and d > today:
                return True
        return False

    def refresh_labels(self):
        self.time_label.setText(self.time.toString("HH:mm"))
        self.name_label.setText(self.name)

        parts = []
        if self.weekdays:
            day_map = tr(self.lang, "weekdays_short")
            if len(self.weekdays) == 7:
                parts.append(tr(self.lang, "every_day"))
            else:
                parts.append(", ".join(day_map[d] for d in sorted(self.weekdays)))
        if self.custom_dates:
            formatted = [
                QDate.fromString(s, Qt.ISODate).toString("dd/MM")
                for s in self.custom_dates[:3]
            ]
            if len(self.custom_dates) > 3:
                formatted.append(f"+{len(self.custom_dates) - 3}")
            parts.append(tr(self.lang, "dates_prefix") + ", ".join(formatted))
        if not parts:
            parts.append(tr(self.lang, "once"))
        self.schedule_label.setText("📅 " + " • ".join(parts))

        meta = []
        filename = (
            os.path.basename(self.music_path)
            if self.music_path else tr(self.lang, "default_beep")
        )
        meta.append("♫ " + filename)
        if self.repeat_enabled:
            min_unit = "p" if self.lang == "vi" else "m"
            if self.repeat_forever:
                meta.append(f"↻ {self.repeat_interval}{min_unit} (∞)")
            else:
                meta.append(f"↻ {self.repeat_interval}{min_unit} ({self.repeat_count}x • ≤{self.final_ring_minutes}{min_unit})")
        if self.speak_enabled:
            meta.append(tr(self.lang, "voice_tag"))
        if self.table_enabled:
            non_empty_rows = [
                r for r in self.table_rows if any((c or "").strip() for c in r)
            ]
            rc = len(non_empty_rows) if non_empty_rows else len(self.table_rows)
            cc = len(self.table_headers) if self.table_headers else (
                len(self.table_rows[0]) if self.table_rows else 0
            )
            lbl = tr(self.lang, "table_tag", r=rc, c=cc)
            if self.table_title:
                lbl = f"{lbl} ({self.table_title})"
            meta.append(lbl)
        self.meta_label.setText("  •  ".join(meta))

        if self.snooze_dt is not None and self.toggle.isChecked():
            total_txt = "∞" if self.repeat_forever else str(self.repeat_count)
            self.snooze_label.setText(
                tr(
                    self.lang,
                    "snoozed_status",
                    time=self.snooze_dt.toString("HH:mm:ss"),
                    cur=self.current_ring + 1,
                    total=total_txt,
                )
            )
            self.snooze_label.setVisible(True)
        else:
            self.snooze_label.setVisible(False)

    def show_edit_dialog(self):
        self.edit_dialog.load_data({
            "time": self.time,
            "name": self.name,
            "music_path": self.music_path,
            "alarm_volume": self.alarm_volume,
            "weekdays": self.weekdays,
            "custom_dates": self.custom_dates,
            "repeat_enabled": self.repeat_enabled,
            "repeat_interval": self.repeat_interval,
            "repeat_forever": self.repeat_forever,
            "repeat_count": self.repeat_count,
            "final_ring_minutes": self.final_ring_minutes,
            "speak_enabled": self.speak_enabled,
            "tts_mode": self.tts_mode,
            "table_enabled": self.table_enabled,
            "table_title": self.table_title,
            "table_headers": self.table_headers,
            "table_row_headers": self.table_row_headers,
            "table_rows": self.table_rows,
            "table_primary_axis": self.table_primary_axis,
            "table_read_mode": self.table_read_mode,
            "speak_table": self.speak_table,
        })
        self.edit_dialog.show()
        self.edit_dialog.raise_()
        self.edit_dialog.activateWindow()

    def on_saved(self, data):
        self.time = data["time"]
        self.name = data["name"]
        self.music_path = data["music_path"]
        self.alarm_volume = data["alarm_volume"]
        self.weekdays = list(data["weekdays"])
        self.custom_dates = list(data["custom_dates"])
        self.repeat_enabled = data["repeat_enabled"]
        self.repeat_interval = data["repeat_interval"]
        self.repeat_forever = data["repeat_forever"]
        self.repeat_count = data["repeat_count"]
        self.final_ring_minutes = max(1, int(data.get("final_ring_minutes", 2)))
        self.speak_enabled = data["speak_enabled"]
        self.tts_mode = data.get("tts_mode", "auto")
        self.table_enabled = data.get("table_enabled", False)
        self.table_title = data.get("table_title", "")
        self.table_headers = list(data.get("table_headers", []))
        self.table_row_headers = list(data.get("table_row_headers", []))
        self.table_rows = [list(r) for r in data.get("table_rows", [])]
        self.table_primary_axis = data.get("table_primary_axis", "row")
        self.table_read_mode = data.get("table_read_mode", "all")
        self.speak_table = data.get("speak_table", True)

        self.fired_key = ""
        self.snooze_dt = None
        self.current_ring = 0

        self.refresh_labels()
        self.edit_requested.emit(self)

    def _apply_enabled_style(self, on):
        self.time_label.setStyleSheet("color: white;" if on else "color: #626989;")

    def on_toggled(self, on):
        self._apply_enabled_style(on)
        if not on:
            self.snooze_dt = None
            self.current_ring = 0
        self.refresh_labels()
        self.toggled_changed.emit(self, on)

    def _is_action_child(self, pos) -> bool:
        w = self.childAt(pos)
        while w is not None and w is not self:
            if w in (self.toggle, self.edit_btn, self.del_button):
                return True
            w = w.parentWidget()
        return False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self._is_action_child(event.position().toPoint()):
            self._card_pressed = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._card_pressed:
            self._card_pressed = False
            pos = event.position().toPoint()
            if self.rect().contains(pos) and not self._is_action_child(pos):
                self.show_edit_dialog()
            event.accept()
            return
        super().mouseReleaseEvent(event)


# ==============================================================================
# MAIN WINDOW
# ==============================================================================

class AlarmWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.setObjectName("main")
        self.setWindowIcon(get_app_icon())

        self.lang = "en"
        self.config_file_path = get_config_file()
        self.rows = []
        self.bg_image_path = ""
        self.bg_folder_path = ""
        self.bg_folder_images = []
        self.bg_pinned = False
        self.bg_rotate_interval = 30
        self.bg_opacity = 100
        self.al_row_opacity = 100
        self.bg_pixmap = QPixmap()
        self.alarm_on_top = True

        self.active_ring_dialog = None
        self.base_volume = BASE_ALARM_VOLUME
        self.master_volume = 100
        self.default_tts_mode = "auto"
        self.default_tts_apply_existing = False
        self.default_tts_apply_new = False
        self.default_alarm_music = ""
        self.default_music_apply_existing = False
        self.default_music_apply_new = False
        self.max_one_instance_per_alarm = False
        self._current_alarm_vol = BASE_ALARM_VOLUME
        self._target_alarm_vol = BASE_ALARM_VOLUME
        self._effective_ring_volume = BASE_ALARM_VOLUME
        self._force_quit = False
        self._tray_notified = False
        self._current_ring_row = None

        # ----------------------------------------------------
        # STANDALONE TTS ENGINE & NON-BLOCKING AUDIO FADER
        # ----------------------------------------------------

        self.tts_engine = AlarmTTSEngine(self)
        self.tts_engine.speaking_started.connect(self._on_tts_speaking_started)
        self.tts_engine.speaking_finished.connect(self._on_tts_speaking_finished)
        self.tts_engine.synth_failed.connect(self._on_tts_synth_failed)
        self.tts_engine.download_finished.connect(self._on_piper_download_ok)
        self.tts_engine.download_failed.connect(self._on_piper_download_fail)
        self.tts_engine.voices_changed.connect(self._on_voices_changed)

        self.alarm_sound = QMediaPlayer(self)
        self.alarm_audio = QAudioOutput(self)
        self.alarm_sound.setAudioOutput(self.alarm_audio)
        self.alarm_audio.setVolume(self.base_volume)

        self.fade_timer = QTimer(self)
        self.fade_timer.setInterval(35)
        self.fade_timer.timeout.connect(self._step_volume_fade)

        self.beep_timer = QTimer(self)
        self.beep_timer.timeout.connect(QApplication.beep)

        self.tts_repeat_timer = QTimer(self)
        self.tts_repeat_timer.timeout.connect(self._repeat_tts_if_needed)

        self.bg_rotate_timer = QTimer(self)
        self.bg_rotate_timer.timeout.connect(self.next_background_in_folder)

        self._bg_opacity_save_timer = QTimer(self)
        self._bg_opacity_save_timer.setSingleShot(True)
        self._bg_opacity_save_timer.setInterval(200)
        self._bg_opacity_save_timer.timeout.connect(self.save_config)

        self._al_row_opacity_main_call_timer = QTimer(self)
        self._al_row_opacity_main_call_timer.setSingleShot(True)
        self._al_row_opacity_main_call_timer.setInterval(50)
        self._al_row_opacity_main_call_timer.timeout.connect(lambda: self._set_alarm_row_opacity(self.al_row_opacity))

        self._al_row_opacity_save_timer = QTimer(self)
        self._al_row_opacity_save_timer.setSingleShot(True)
        self._al_row_opacity_save_timer.setInterval(200)
        self._al_row_opacity_save_timer.timeout.connect(self.save_config)

        # ----------------------------------------------------
        # TOP BAR (SETTINGS WINDOW BUTTON + MAIN EXIT BUTTON)
        # ----------------------------------------------------

        self.settings_btn = QPushButton()
        self.settings_btn.setObjectName("settings_btn")
        self.settings_btn.setIcon(get_settings_icon())
        self.settings_btn.setIconSize(QSize(20, 20))
        self.settings_btn.setFixedSize(36, 36)
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.open_settings_window)

        self.exit_btn = QPushButton()
        self.exit_btn.setObjectName("exit_btn")
        self.exit_btn.setFixedHeight(36)
        self.exit_btn.setCursor(Qt.PointingHandCursor)
        self.exit_btn.clicked.connect(self.quit_app)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)
        top_bar.addStretch()
        top_bar.addWidget(self.settings_btn)
        top_bar.addWidget(self.exit_btn)

        # ----------------------------------------------------
        # SEPARATE SETTINGS DIALOG
        # ----------------------------------------------------

        self.settings_dialog = SettingsDialog(self, lang=self.lang)
        self.settings_dialog.language_changed.connect(self._on_language_changed)
        self.settings_dialog.on_top_changed.connect(self._on_top_changed)
        self.settings_dialog.background_choose_requested.connect(self.choose_background)
        self.settings_dialog.background_folder_choose_requested.connect(self.choose_background_folder)
        self.settings_dialog.background_next_requested.connect(self.next_background_in_folder)
        self.settings_dialog.background_reset_requested.connect(self.clear_background)
        self.settings_dialog.background_pinned_changed.connect(self.set_background_pinned)
        self.settings_dialog.background_interval_changed.connect(self.set_background_rotate_interval)
        self.settings_dialog.background_opacity_changed.connect(self.set_background_opacity)
        self.settings_dialog.alarm_row_opacity_changed.connect(self.set_alarm_row_opacity)
        self.settings_dialog.master_volume_changed.connect(self.set_master_volume)
        self.settings_dialog.default_tts_settings_changed.connect(self.set_default_tts_settings)
        self.settings_dialog.default_music_settings_changed.connect(self.set_default_music_settings)
        self.settings_dialog.max_instance_limit_changed.connect(self.set_max_instance_limit)
        self.settings_dialog.add_onnx_requested.connect(self._on_add_onnx_voice)
        self.settings_dialog.remove_onnx_requested.connect(self._on_remove_onnx_voice)
        self.settings_dialog.download_vi_requested.connect(self.download_piper_vi_voice)
        self.settings_dialog.test_voice_requested.connect(self.test_piper_voice)
        self.settings_dialog.config_path_changed.connect(self._on_config_path_changed)

        # ----------------------------------------------------
        # HEADER
        # ----------------------------------------------------

        self.clock_label = QLabel()
        self.clock_label.setObjectName("clock")
        self.clock_label.setAlignment(Qt.AlignCenter)

        glow = QGraphicsDropShadowEffect(self.clock_label)
        glow.setBlurRadius(40)
        glow.setOffset(0, 0)
        glow.setColor(QColor(124, 92, 255, 150))
        self.clock_label.setGraphicsEffect(glow)

        self.date_label = QLabel()
        self.date_label.setObjectName("date")
        self.date_label.setAlignment(Qt.AlignCenter)

        self.next_label = QLabel()
        self.next_label.setObjectName("next")
        self.next_label.setAlignment(Qt.AlignCenter)

        next_row = QHBoxLayout()
        next_row.addStretch()
        next_row.addWidget(self.next_label)
        next_row.addStretch()

        # ----------------------------------------------------
        # ADD BUTTON
        # ----------------------------------------------------

        self.add_button = QPushButton()
        self.add_button.setObjectName("add_button")
        self.add_button.setCursor(Qt.PointingHandCursor)
        self.add_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.add_button.clicked.connect(self.show_add_dialog)

        add_button_row = QHBoxLayout()
        add_button_row.setContentsMargins(0, 0, 0, 0)
        add_button_row.addStretch()
        add_button_row.addWidget(self.add_button)

        self.add_dialog = AddAlarmWindow(self, lang=self.lang)
        self.add_dialog.alarm_created.connect(self.add_alarm)

        # ----------------------------------------------------
        # ALARM LIST
        # ----------------------------------------------------

        self.section_label = QLabel()
        self.section_label.setObjectName("section")

        self.count_label = QLabel()
        self.count_label.setObjectName("count")

        section_row = QHBoxLayout()
        section_row.addWidget(self.section_label)
        section_row.addStretch()
        section_row.addWidget(self.count_label)

        self.empty_label = QLabel()
        self.empty_label.setObjectName("empty")
        self.empty_label.setAlignment(Qt.AlignCenter)

        container = QWidget()
        container.setObjectName("list_container")

        self.list_layout = QVBoxLayout(container)
        self.list_layout.setContentsMargins(0, 0, 5, 0)
        self.list_layout.setSpacing(11)
        self.list_layout.addWidget(self.empty_label)
        self.list_layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(container)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._list_container = container
        self._scroll_area = scroll

        # ----------------------------------------------------
        # MAIN LAYOUT
        # ----------------------------------------------------

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 22)
        layout.setSpacing(12)

        layout.addLayout(top_bar)
        layout.addWidget(self.clock_label)
        layout.addWidget(self.date_label)
        layout.addLayout(next_row)
        layout.addSpacing(10)
        layout.addLayout(add_button_row)
        layout.addSpacing(6)
        layout.addLayout(section_row)
        layout.addWidget(scroll, 1)
        #self.setWindowOpacity(0.05)
        # ----------------------------------------------------
        # SYSTEM TRAY & INIT
        # ----------------------------------------------------

        self._init_tray()
        self.load_config()
        self.retranslate_ui(self.lang)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)

        self._set_alarm_row_opacity(self.al_row_opacity)

        self.tick()

    # ========================================================
    # SYSTEM TRAY
    # ========================================================

    def _init_tray(self):
        self.tray_icon = QSystemTrayIcon(get_app_icon(), self)
        self.tray_menu = QMenu()

        self.tray_show_action = QAction(self)
        font = self.tray_show_action.font()
        font.setBold(True)
        self.tray_show_action.setFont(font)
        self.tray_show_action.triggered.connect(self.show_from_tray)

        self.tray_add_action = QAction(self)
        self.tray_add_action.triggered.connect(self.add_from_tray)

        self.tray_exit_action = QAction(self)
        self.tray_exit_action.triggered.connect(self.quit_app)

        self.tray_menu.addAction(self.tray_show_action)
        self.tray_menu.addAction(self.tray_add_action)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.tray_exit_action)

        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()

    def on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized():
                self.raise_()
                self.activateWindow()
            else:
                self.show_from_tray()

    def show_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def add_from_tray(self):
        self.show_from_tray()
        self.show_add_dialog()

    def quit_app(self):
        self._force_quit = True
        self.stop_ring_audio()
        self.tts_engine.shutdown()
        if self.active_ring_dialog is not None:
            self.active_ring_dialog.close_silently()
            self.active_ring_dialog = None
        if self.settings_dialog.isVisible():
            self.settings_dialog.close()
        if self.add_dialog.isVisible():
            self.add_dialog.close()
        for row in self.rows:
            if row.edit_dialog.isVisible():
                row.edit_dialog.close()
        self._bg_opacity_save_timer.stop()
        self._al_row_opacity_save_timer.stop()
        self._al_row_opacity_main_call_timer.stop()
        self.save_config()
        self.tray_icon.hide()
        self.close()
        QApplication.quit()

    # ========================================================
    # SETTINGS WINDOW & VOICE SYNC
    # ========================================================

    def _sync_settings_dialog_state(self):
        idx = 0
        if self.bg_folder_images and self.bg_image_path in self.bg_folder_images:
            idx = self.bg_folder_images.index(self.bg_image_path) + 1
        elif self.bg_folder_images:
            idx = 1
        self.settings_dialog.sync_state(
            self.lang,
            self.alarm_on_top,
            self.bg_image_path,
            self.tts_engine.voices,
            downloading=self.tts_engine.is_downloading(),
            bg_folder=self.bg_folder_path,
            bg_pinned=self.bg_pinned,
            bg_interval=self.bg_rotate_interval,
            bg_opacity=self.bg_opacity,
            alr_opacity=self.al_row_opacity,
            master_volume=self.master_volume,
            default_tts_mode=self.default_tts_mode,
            apply_existing=self.default_tts_apply_existing,
            apply_new=self.default_tts_apply_new,
            default_alarm_music=self.default_alarm_music,
            music_apply_existing=self.default_music_apply_existing,
            music_apply_new=self.default_music_apply_new,
            max_one_instance=self.max_one_instance_per_alarm,
            config_path=self.config_file_path,
            bg_folder_idx=idx,
            bg_folder_count=len(self.bg_folder_images),
        )

    def open_settings_window(self):
        self._sync_settings_dialog_state()
        self.settings_dialog.show()
        self.settings_dialog.raise_()
        self.settings_dialog.activateWindow()

    def _on_language_changed(self, new_lang: str):
        self.retranslate_ui(new_lang)
        self.save_config()

    def _on_top_changed(self, on_top: bool):
        self.alarm_on_top = bool(on_top)
        if self.active_ring_dialog is not None:
            self.active_ring_dialog.set_always_on_top(self.alarm_on_top)
        self.save_config()

    def _on_config_path_changed(self, path: str):
        new_path = set_config_file(path)
        if new_path == self.config_file_path:
            self._sync_settings_dialog_state()
            return
        self.config_file_path = new_path
        for row in list(self.rows):
            self.rows.remove(row)
            self.list_layout.removeWidget(row)
            row.deleteLater()
        self.load_config()
        self.refresh_list()
        self._sync_settings_dialog_state()
        self.save_config()

    def _on_add_onnx_voice(self, path: str, name: str):
        if self.tts_engine.add_onnx_voice(path, name):
            self.save_config()

    def _on_remove_onnx_voice(self, path: str):
        self.tts_engine.remove_onnx_voice(path)
        self.save_config()

    def _on_voices_changed(self, voices: list):
        self.add_dialog.set_available_voices(voices)
        for row in self.rows:
            row.set_available_voices(voices)
        if self.settings_dialog.isVisible():
            self._sync_settings_dialog_state()

    def retranslate_ui(self, lang: str):
        self.lang = lang if lang in TRANSLATIONS else "en"

        self.setWindowTitle(tr(self.lang, "app_title"))
        self.settings_btn.setToolTip(tr(self.lang, "settings_tooltip"))
        self.exit_btn.setText(tr(self.lang, "exit_btn"))
        self.exit_btn.setToolTip(tr(self.lang, "exit_tooltip"))

        self.add_button.setText(tr(self.lang, "add_btn"))
        self.section_label.setText(tr(self.lang, "section_alarms"))
        self.empty_label.setText(tr(self.lang, "empty_alarms"))

        self.tray_icon.setToolTip(tr(self.lang, "app_title"))
        self.tray_show_action.setText(tr(self.lang, "tray_show"))
        self.tray_add_action.setText(tr(self.lang, "tray_add"))
        self.tray_exit_action.setText(tr(self.lang, "tray_exit"))

        self.add_dialog.retranslate_ui(self.lang)
        for row in self.rows:
            row.retranslate_ui(self.lang)

        if self.active_ring_dialog is not None:
            self.active_ring_dialog.retranslate_ui(self.lang)

        self.settings_dialog.retranslate_ui(self.lang)
        self.refresh_list()
        self._update_date_label(QDate.currentDate())

    def _update_date_label(self, today: QDate):
        if self.lang == "vi":
            weekday_name = tr("vi", "weekdays_full")[today.dayOfWeek()]
            self.date_label.setText(f"{weekday_name}, {today.toString('dd/MM/yyyy')}")
        else:
            en_locale = QLocale(QLocale.English)
            self.date_label.setText(en_locale.toString(today, "dddd, dd/MM/yyyy"))

    # ========================================================
    # PIPER VOICE ACTIONS (DELEGATED TO AlarmTTSEngine)
    # ========================================================

    def download_piper_vi_voice(self):
        if not HAS_PIPER:
            QMessageBox.warning(
                self,
                tr(self.lang, "piper_title"),
                tr(self.lang, "piper_missing_pkg"),
            )
            return
        self.settings_dialog.set_downloading(True)
        self.tts_engine.download_default_vi()

    def _on_piper_download_ok(self, onnx_path: str):
        self.settings_dialog.set_downloading(False)
        self.save_config()
        QMessageBox.information(
            self,
            tr(self.lang, "piper_title"),
            tr(self.lang, "piper_download_ok", path=onnx_path),
        )

    def _on_piper_download_fail(self, err: str):
        self.settings_dialog.set_downloading(False)
        QMessageBox.warning(
            self,
            tr(self.lang, "piper_title"),
            tr(self.lang, "piper_download_fail", err=err),
        )

    def test_piper_voice(self, path: str = ""):
        if not HAS_PIPER:
            QMessageBox.warning(
                self,
                tr(self.lang, "piper_title"),
                tr(self.lang, "piper_missing_pkg"),
            )
            return
        model_path = path if (path and os.path.isfile(path)) else find_piper_vi_model(
            self.tts_engine.default_model_path, self.tts_engine.voices
        )
        if not model_path:
            ans = QMessageBox.question(
                self,
                tr(self.lang, "piper_title"),
                tr(self.lang, "piper_model_missing"),
            )
            if ans == QMessageBox.Yes:
                self.download_piper_vi_voice()
            return
        self.tts_engine.speak_piper_text(
            tr(self.lang, "piper_test_sample"), model_path, is_preview=True,
            volume=self.master_volume / 100
        )

    # ========================================================
    # CUSTOM BACKGROUND PAINTING & FOLDER ROTATION
    # ========================================================

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = self.rect()

        if not self.bg_pixmap.isNull():
            scaled = self.bg_pixmap.scaled(
                rect.size(),
                Qt.KeepAspectRatioByExpanding,
                Qt.SmoothTransformation
            )
            sx = (scaled.width() - rect.width()) // 2
            sy = (scaled.height() - rect.height()) // 2
            p.drawPixmap(0, 0, scaled, sx, sy, rect.width(), rect.height())

            # THIS IS BACKGROUND OPACITY
            p.fillRect(rect, QColor(10, 12, 30, max(0, min(255, int(self.bg_opacity)))))
        else:
            grad = QLinearGradient(0, 0, rect.width(), rect.height())
            grad.setColorAt(0.0, QColor("#0d1024"))
            grad.setColorAt(1.0, QColor("#1d1445"))
            p.fillRect(rect, grad)

    def choose_background(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr(self.lang, "choose_bg_title"),
            "",
            tr(self.lang, "image_filter"),
        )
        if path:
            self.bg_folder_path = ""
            self.bg_folder_images = []
            self.bg_pinned = True
            self.set_background(path)
            self._update_bg_rotation_timer()
            self.save_config()

    def choose_background_folder(self):
        start_dir = self.bg_folder_path if os.path.isdir(self.bg_folder_path) else BASE_DIR
        folder = QFileDialog.getExistingDirectory(
            self,
            tr(self.lang, "choose_bg_folder_title"),
            start_dir,
        )
        if not folder:
            return
        imgs = list_folder_images(folder)
        if not imgs:
            QMessageBox.information(
                self,
                tr(self.lang, "settings_bg_group"),
                tr(self.lang, "bg_folder_empty"),
            )
            return
        self.bg_folder_path = folder
        self.bg_folder_images = imgs
        self.bg_pinned = False
        first_img = self.bg_image_path if self.bg_image_path in imgs else imgs[0]
        self.set_background(first_img)
        self._update_bg_rotation_timer()
        self.save_config()

    def next_background_in_folder(self):
        if not self.bg_folder_path:
            self.bg_rotate_timer.stop()
            return
        imgs = list_folder_images(self.bg_folder_path)
        self.bg_folder_images = imgs
        if not imgs:
            self.bg_rotate_timer.stop()
            self._refresh_settings_bg()
            return
        if self.bg_image_path in imgs:
            next_idx = (imgs.index(self.bg_image_path) + 1) % len(imgs)
        else:
            next_idx = 0
        self.set_background(imgs[next_idx])

    def set_background_pinned(self, pinned: bool):
        self.bg_pinned = bool(pinned)
        self._update_bg_rotation_timer()
        self._refresh_settings_bg()
        self.save_config()

    def set_background_rotate_interval(self, seconds: int):
        self.bg_rotate_interval = max(5, min(86400, int(seconds)))
        self._update_bg_rotation_timer()
        self.save_config()

    def set_background_opacity(self, opacity: int):
        self.bg_opacity = max(0, min(255, int(opacity)))
        self.update()
        if self.active_ring_dialog is not None and hasattr(self.active_ring_dialog, "set_background_opacity"):
            self.active_ring_dialog.set_background_opacity(self.bg_opacity)
        self._bg_opacity_save_timer.start()

    def set_alarm_row_opacity(self, opacity: int):
        self.al_row_opacity=opacity
        self._al_row_opacity_main_call_timer.start()
        self._al_row_opacity_save_timer.start()

    def set_master_volume(self, volume: int):
        self.master_volume = max(0, min(100, int(volume)))
        self.save_config()

    def set_default_tts_settings(self, mode: str, apply_existing: bool, apply_new: bool):
        self.default_tts_mode = mode or "auto"
        self.default_tts_apply_existing = bool(apply_existing)
        self.default_tts_apply_new = bool(apply_new)

        if self.default_tts_apply_existing:
            for row in self.rows:
                row.tts_mode = self.default_tts_mode
                if row.edit_dialog.isVisible():
                    idx = row.edit_dialog.tts_mode_combo.findData(self.default_tts_mode)
                    if idx >= 0:
                        row.edit_dialog.tts_mode_combo.setCurrentIndex(idx)

        self.save_config()

    def set_default_music_settings(self, music_path: str, apply_existing: bool, apply_new: bool):
        self.default_alarm_music = music_path or ""
        self.default_music_apply_existing = bool(apply_existing)
        self.default_music_apply_new = bool(apply_new)

        if self.default_music_apply_existing and self.default_alarm_music:
            for row in self.rows:
                row.music_path = self.default_alarm_music
                row.refresh_labels()
                if row.edit_dialog.isVisible():
                    row.edit_dialog.music_path = self.default_alarm_music
                    row.edit_dialog.file_label.setText(
                        "♫ " + os.path.abspath(self.default_alarm_music)
                    )

        self.save_config()

    def set_max_instance_limit(self, enabled: bool):
        self.max_one_instance_per_alarm = bool(enabled)
        self.save_config()

    def _set_alarm_row_opacity(self, opacity: int):
        global A_ROW_BG
        self.al_row_opacity = max(0, min(255, int(opacity)))
        A_ROW_BG = self.al_row_opacity
        STYLE = build_style()
        self.setStyleSheet(STYLE)
        if self.active_ring_dialog is not None and hasattr(self.active_ring_dialog, "set_alarm_row_opacity"):
            self.active_ring_dialog._set_alarm_row_opacity(self.al_row_opacity)


    def _update_bg_rotation_timer(self):
        if self.bg_folder_path and not self.bg_pinned:
            self.bg_folder_images = list_folder_images(self.bg_folder_path)
            if len(self.bg_folder_images) > 1:
                self.bg_rotate_timer.start(self.bg_rotate_interval * 1000)
                return
        self.bg_rotate_timer.stop()

    def set_background(self, path):
        if path and os.path.isfile(path):
            pix = QPixmap(path)
            if not pix.isNull():
                self.bg_image_path = path
                self.bg_pixmap = pix
                self.update()
                if self.active_ring_dialog is not None:
                    self.active_ring_dialog.set_background_pixmap(self.bg_pixmap)
                self._refresh_settings_bg()
                return
        self.bg_image_path = ""
        self.bg_pixmap = QPixmap()
        self.update()
        if self.active_ring_dialog is not None:
            self.active_ring_dialog.set_background_pixmap(self.bg_pixmap)
        self._refresh_settings_bg()

    def _refresh_settings_bg(self):
        if self.settings_dialog.isVisible():
            self._sync_settings_dialog_state()

    def clear_background(self):
        self.bg_folder_path = ""
        self.bg_folder_images = []
        self.bg_pinned = False
        self.bg_rotate_timer.stop()
        self.set_background("")
        self.save_config()

    # ========================================================
    # PERSISTENCE
    # ========================================================

    def save_config(self):
        payload = {
            "language": self.lang,
            "background_image": self.bg_image_path,
            "background_folder": self.bg_folder_path,
            "background_pinned": self.bg_pinned,
            "background_rotate_interval": self.bg_rotate_interval,
            "background_opacity": self.bg_opacity,
            "alarm_row_opacity" : self.al_row_opacity,
            "master_volume": self.master_volume,
            "default_tts_mode": self.default_tts_mode,
            "default_tts_apply_existing": self.default_tts_apply_existing,
            "default_tts_apply_new": self.default_tts_apply_new,
            "default_alarm_music": self.default_alarm_music,
            "default_music_apply_existing": self.default_music_apply_existing,
            "default_music_apply_new": self.default_music_apply_new,
            "max_one_instance_per_alarm": self.max_one_instance_per_alarm,
            "alarm_on_top": self.alarm_on_top,
            "piper_model_path": self.tts_engine.default_model_path,
            "piper_voices": self.tts_engine.voices,
            "alarms": [row.to_dict() for row in self.rows],
        }
        save_config_data(payload)

    def load_config(self):
        cfg = load_config_data()
        self.lang = cfg["language"]
        self.alarm_on_top = cfg["alarm_on_top"]
        self.bg_folder_path = cfg["background_folder"]
        self.bg_pinned = cfg["background_pinned"]
        self.bg_rotate_interval = cfg["background_rotate_interval"]
        self.bg_opacity = max(0, min(255, int(cfg.get("background_opacity", 100))))
        self.al_row_opacity = max(0, min(255, int(cfg.get("alarm_row_opacity", 100))))
        self.master_volume = max(0, min(100, int(cfg.get("master_volume", 100))))
        self.default_tts_mode = cfg.get("default_tts_mode", "auto")
        self.default_tts_apply_existing = bool(cfg.get("default_tts_apply_existing", False))
        self.default_tts_apply_new = bool(cfg.get("default_tts_apply_new", False))
        self.default_alarm_music = cfg.get("default_alarm_music", "")
        self.default_music_apply_existing = bool(cfg.get("default_music_apply_existing", False))
        self.default_music_apply_new = bool(cfg.get("default_music_apply_new", False))
        self.max_one_instance_per_alarm = bool(cfg.get("max_one_instance_per_alarm", False))

        self.al_row_opacity = max(
            0, min(255, int(cfg.get("alarm_row_opacity", 100)))
        )

        print("INIT OPACITY:", self.al_row_opacity)


        if self.bg_folder_path and os.path.isdir(self.bg_folder_path):
            self.bg_folder_images = list_folder_images(self.bg_folder_path)
            if self.bg_pinned and cfg["background_image"] and os.path.isfile(cfg["background_image"]):
                self.set_background(cfg["background_image"])
            elif self.bg_folder_images:
                chosen = cfg["background_image"] if cfg["background_image"] in self.bg_folder_images else self.bg_folder_images[0]
                self.set_background(chosen)
            elif cfg["background_image"]:
                self.set_background(cfg["background_image"])
        elif cfg["background_image"]:
            self.set_background(cfg["background_image"])
        self._update_bg_rotation_timer()

        self.tts_engine.configure(cfg["piper_voices"], cfg["piper_model_path"])
        self.add_dialog.set_available_voices(self.tts_engine.voices)

        for item in cfg["alarms"]:
            t = QTime.fromString(item.get("time", "07:00"), "HH:mm")
            if not t.isValid():
                continue
            item = dict(item)
            item["time"] = t
            self.add_alarm(item, save=False)
        self.sort_alarms()

    # ========================================================
    # ALARM MANAGEMENT & AUTO-FIT LAYOUT
    # ========================================================

    def show_add_dialog(self):
        self.add_dialog.set_available_voices(self.tts_engine.voices)
        default_mode = self.default_tts_mode if self.default_tts_apply_new else "auto"
        self.add_dialog.reset(default_mode)
        if self.default_music_apply_new and self.default_alarm_music:
            self.add_dialog.music_path = self.default_alarm_music
            self.add_dialog.file_label.setText(
                "♫ " + os.path.abspath(self.default_alarm_music)
            )
        self.add_dialog.show()
        self.add_dialog.raise_()
        self.add_dialog.activateWindow()

    def sort_alarms(self):
        self.rows.sort(key=lambda r: (r.time.hour(), r.time.minute()))
        for r in self.rows:
            self.list_layout.removeWidget(r)
        for idx, r in enumerate(self.rows):
            self.list_layout.insertWidget(1 + idx, r)

    def _fit_to_layout(self):
        if self.isMaximized():
            return
        self._list_container.adjustSize()
        main_layout = self.layout()
        if main_layout is None:
            return
        main_layout.activate()

        list_sh = self._list_container.sizeHint()
        non_scroll_h = 0
        margins = main_layout.contentsMargins()
        non_scroll_h += margins.top() + margins.bottom()
        count = main_layout.count()
        for i in range(count):
            item = main_layout.itemAt(i)
            if item.widget() is self._scroll_area:
                continue
            non_scroll_h += item.sizeHint().height()
        if count > 1:
            non_scroll_h += main_layout.spacing() * (count - 1)

        screen = QApplication.primaryScreen()
        max_w, max_h = 900, 820
        geo = None
        if screen:
            geo = screen.availableGeometry()
            max_w = int(geo.width() * 0.90)
            max_h = int(geo.height() * 0.86)

        target_w = max(
            480,
            main_layout.sizeHint().width(),
            list_sh.width() + margins.left() + margins.right() + 24,
        )
        target_h = non_scroll_h + list_sh.height() + 14
        min_h = non_scroll_h + 120

        final_w = min(target_w, max_w)
        final_h = min(max(min_h, target_h), max_h)
        self.setMinimumWidth(min(440, max_w))
        self.resize(final_w, final_h)

        if geo is not None and self.isVisible():
            nx = min(max(self.x(), geo.left()), max(geo.left(), geo.right() - final_w))
            ny = min(max(self.y(), geo.top()), max(geo.top(), geo.bottom() - final_h))
            self.move(nx, ny)

    def add_alarm(self, data, save=True):
        row = AlarmRow(data, lang=self.lang, voices=self.tts_engine.voices)
        row.delete_requested.connect(self.delete_alarm)
        row.edit_requested.connect(self.edit_alarm)
        row.toggled_changed.connect(self.on_row_toggled)

        self.rows.append(row)
        self.list_layout.insertWidget(self.list_layout.count() - 1, row)
        if save:
            self.sort_alarms()
        self.refresh_list()
        if save:
            self.save_config()

    def edit_alarm(self, row):
        self.sort_alarms()
        self.update_next(QDateTime.currentDateTime())
        self.save_config()
        QTimer.singleShot(0, self._fit_to_layout)

    def on_row_toggled(self, row, on):
        if not on and self.active_ring_dialog and self.active_ring_dialog.row is row:
            self.stop_ring_audio()
            self.active_ring_dialog.close_silently()
            self.active_ring_dialog = None
        self.update_next(QDateTime.currentDateTime())
        self.save_config()

    def delete_alarm(self, row):
        if self.active_ring_dialog and self.active_ring_dialog.row is row:
            self.stop_ring_audio()
            self.active_ring_dialog.close_silently()
            self.active_ring_dialog = None
        self.rows.remove(row)
        self.list_layout.removeWidget(row)
        row.deleteLater()
        self.refresh_list()
        self.save_config()

    def refresh_list(self):
        self.empty_label.setVisible(len(self.rows) == 0)
        n = len(self.rows)
        key = "alarm_one" if n == 1 else "alarm_many"
        self.count_label.setText(tr(self.lang, key, n=n))
        self.update_next(QDateTime.currentDateTime())
        QTimer.singleShot(0, self._fit_to_layout)

    # ========================================================
    # NEXT ALARM
    # ========================================================

    def update_next(self, current_dt: QDateTime):
        best_secs = None

        for row in self.rows:
            nxt = row.next_trigger_dt(current_dt)
            if nxt is None:
                continue
            secs = current_dt.secsTo(nxt)
            if secs < 0:
                secs = 0
            if best_secs is None or secs < best_secs:
                best_secs = secs

        if best_secs is None:
            self.next_label.setText(tr(self.lang, "no_active_alarms"))
        elif best_secs < 60:
            self.next_label.setText(tr(self.lang, "next_in_s", s=best_secs))
        else:
            d = best_secs // 86400
            rem = best_secs % 86400
            h = rem // 3600
            m = (rem % 3600) // 60
            s = rem % 60
            if d > 0:
                text = tr(self.lang, "next_in_dhm", d=d, h=h, m=m)
            elif h > 0:
                text = tr(self.lang, "next_in_hms", h=h, m=m, s=s)
            else:
                text = tr(self.lang, "next_in_ms", m=m, s=s)
            self.next_label.setText(text)

    # ========================================================
    # TIMER TICK
    # ========================================================

    def tick(self):
        current_dt = QDateTime.currentDateTime()
        now = current_dt.time()
        today = current_dt.date()

        self.clock_label.setText(now.toString("HH:mm:ss"))
        self._update_date_label(today)
        self.update_next(current_dt)

        today_iso = today.toString(Qt.ISODate)

        for row in self.rows:
            if not row.toggle.isChecked():
                continue

            if self._is_already_ringing(row):
                continue

            if row.snooze_dt is not None:
                if current_dt >= row.snooze_dt:
                    row.snooze_dt = None
                    row.current_ring += 1
                    row.refresh_labels()
                    self.ring(row)
                continue

            if not row.matches_date(today):
                continue

            key = f"{today_iso} {row.time.toString('HH:mm')}"
            if (
                row.time.hour() == now.hour()
                and row.time.minute() == now.minute()
                and row.fired_key != key
            ):
                row.fired_key = key
                row.current_ring = 1
                row.refresh_labels()
                self.ring(row)

    # ========================================================
    # NON-BLOCKING VOLUME FADE & TTS COORDINATION
    # ========================================================

    def _fade_alarm_volume(self, target: float):
        self._target_alarm_vol = max(0.0, min(1.0, target))
        if not self.fade_timer.isActive():
            self.fade_timer.start()

    def _step_volume_fade(self):
        step = 0.025
        diff = self._target_alarm_vol - self._current_alarm_vol
        if abs(diff) <= step:
            self._current_alarm_vol = self._target_alarm_vol
            self.alarm_audio.setVolume(self._current_alarm_vol)
            self.fade_timer.stop()
            return
        self._current_alarm_vol += step if diff > 0 else -step
        self.alarm_audio.setVolume(self._current_alarm_vol)

    def preview_speech_text(self, temp_row):
        tts_mode = getattr(temp_row, "tts_mode", "auto")
        if (tts_mode == "piper_vi" or tts_mode.startswith("piper:")) and not HAS_PIPER:
            QMessageBox.warning(
                self,
                tr(self.lang, "piper_title"),
                tr(self.lang, "piper_missing_pkg"),
            )
            return
        if tts_mode == "piper_vi" and not find_piper_vi_model(
            self.tts_engine.default_model_path, self.tts_engine.voices
        ):
            ans = QMessageBox.question(
                self,
                tr(self.lang, "piper_title"),
                tr(self.lang, "piper_model_missing"),
            )
            if ans == QMessageBox.Yes:
                self.download_piper_vi_voice()
            return

        alarm_vol = getattr(temp_row, "alarm_volume", 50) / 100
        master_vol = self.master_volume / 100
        effective_vol = alarm_vol * master_vol
        self.tts_engine.speak_alarm(temp_row, self.lang, is_preview=True, volume=effective_vol)

    def _on_tts_speaking_started(self, is_preview: bool):
        if not is_preview and self.active_ring_dialog is not None:
            self._fade_alarm_volume(0.10)

    def _on_tts_speaking_finished(self, is_preview: bool):
        if not is_preview:
            self._fade_alarm_volume(self._effective_ring_volume)

    def _on_tts_synth_failed(self, err: str, is_preview: bool):
        self._fade_alarm_volume(self._effective_ring_volume)
        if is_preview:
            QMessageBox.warning(
                self,
                tr(self.lang, "piper_title"),
                tr(self.lang, "piper_synth_err", err=err),
            )
        elif self._current_ring_row is not None and self.active_ring_dialog is not None:
            msg = build_alarm_speech_text(self._current_ring_row, self.lang, force_vi=False)
            self.tts_engine.speak_system_text(msg, self.lang, is_preview=False)

    def _speak_active_row(self, row: AlarmRow):
        if self.active_ring_dialog is None or self._current_ring_row is not row:
            return
        self._fade_alarm_volume(0.12)
        self.tts_engine.speak_alarm(row, self.lang, is_preview=False)

    def _repeat_tts_if_needed(self):
        if (
            self.active_ring_dialog is not None
            and self._current_ring_row is not None
            and self._current_ring_row.speak_enabled
            and not self.tts_engine.is_busy()
        ):
            self._speak_active_row(self._current_ring_row)

    def stop_ring_audio(self):
        self.fade_timer.stop()
        self.beep_timer.stop()
        self.tts_repeat_timer.stop()
        self._current_ring_row = None
        self.alarm_sound.stop()
        self.tts_engine.stop()
        self._current_alarm_vol = self.base_volume
        self._target_alarm_vol = self.base_volume
        self._effective_ring_volume = self.base_volume
        self.alarm_audio.setVolume(self.base_volume)

    # ========================================================
    # RING ALARM (NON-BLOCKING)
    # ========================================================

    def _is_already_ringing(self, row: AlarmRow) -> bool:
        return (
            self.max_one_instance_per_alarm
            and self.active_ring_dialog is not None
            and self.active_ring_dialog.row is row
        )

    def ring(self, row: AlarmRow) -> bool:
        if self._is_already_ringing(row):
            return False
        self.stop_ring_audio()
        if self.active_ring_dialog is not None:
            self.active_ring_dialog.close_silently()
            self.active_ring_dialog = None

        self._current_ring_row = row
        has_music = bool(row.music_path and os.path.isfile(row.music_path))
        can_speak = row.speak_enabled and self.tts_engine.can_speak(
            getattr(row, "tts_mode", "auto"), self.lang
        )

        dlg = AlarmRingDialog(
            row,
            bg_pixmap=self.bg_pixmap,
            lang=self.lang,
            on_top=self.alarm_on_top,
            parent=None,
        )
        dlg.snoozed.connect(self.on_ring_snoozed)
        dlg.stopped.connect(self.on_ring_stopped)
        self.active_ring_dialog = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

        if has_music:
            effective_vol = (row.alarm_volume / 100) * (self.master_volume / 100)
            print("ALARM VOLUME:", row.alarm_volume, "MASTER:", self.master_volume, "EFFECTIVE:", effective_vol)
            self.alarm_sound.setSource(QUrl.fromLocalFile(row.music_path))
            self.alarm_sound.setLoops(QMediaPlayer.Loops.Infinite)
            self._current_alarm_vol = effective_vol
            self._target_alarm_vol = effective_vol
            self._effective_ring_volume = effective_vol
            self.alarm_audio.setVolume(effective_vol)
            self.alarm_sound.play()
        elif not can_speak:
            QApplication.beep()
            self.beep_timer.start(1500)
            self._effective_ring_volume = (row.alarm_volume / 100) * (self.master_volume / 100)

        if can_speak:
            QTimer.singleShot(1500, lambda r=row: self._speak_active_row(r))
            if not has_music:
                self.tts_repeat_timer.start(9000)
        return True

    def on_ring_snoozed(self, row: AlarmRow):
        self.stop_ring_audio()
        self.active_ring_dialog = None
        if row in self.rows and row.toggle.isChecked() and row.can_repeat_more():
            row.snooze_dt = QDateTime.currentDateTime().addSecs(row.repeat_interval * 60)
            row.refresh_labels()
            self.update_next(QDateTime.currentDateTime())

    def on_ring_stopped(self, row: AlarmRow):
        self.stop_ring_audio()
        self.active_ring_dialog = None
        if row in self.rows:
            row.snooze_dt = None
            row.current_ring = 0
            if not row.has_future_schedule(QDate.currentDate()):
                row.toggle.setChecked(False)
            else:
                row.refresh_labels()
            self.update_next(QDateTime.currentDateTime())
            self.save_config()

    def closeEvent(self, event):
        if not self._force_quit and QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
            self._bg_opacity_save_timer.stop()
            self._al_row_opacity_main_call_timer.stop()
            self._al_row_opacity_save_timer.stop()
            self.save_config()
            if not self._tray_notified:
                self._tray_notified = True
            return

        self.stop_ring_audio()
        self.tts_engine.shutdown()
        if self.active_ring_dialog is not None:
            self.active_ring_dialog.close_silently()
            self.active_ring_dialog = None
        self._bg_opacity_save_timer.stop()
        self._al_row_opacity_main_call_timer.stop()
        self._al_row_opacity_save_timer.stop()
        self.save_config()
        self.tray_icon.hide()
        event.accept()

# ==============================================================================
# PART 5: ENTRYPOINT (CLI OR GUI)
# ==============================================================================

if __name__ == "__main__":
    cli_code = run_cli(sys.argv[1:])
    if cli_code is not None:
        sys.exit(cli_code)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    STYLE = build_style()
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(get_app_icon())

    window = AlarmWindow()
    window.show()

    sys.exit(app.exec())