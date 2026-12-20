"""Цвета и стили окна. Всё оформление живёт здесь, виджеты только ссылаются на него."""

FONT = "font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;"

TEXT = "#ffffff"
MUTED = "#aaaaaa"
ACCENT = "#0078d4"
SUCCESS = "#4CAF50"
ERROR = "#F44336"
CANCELLED = "#FFB74D"

WINDOW = f"background-color: #1e1e1e; {FONT}"

DROP_ZONE = """
    QFrame { border: 2px dashed #5c5c5c; border-radius: 12px; background-color: #252526; }
    QFrame:hover { border: 2px dashed #0078d4; background-color: #2d2d30; }
    QLabel { color: #a0a0a0; font-size: 18px; font-weight: bold; background: transparent; }
"""
DROP_ZONE_ACTIVE = """
    QFrame { border: 2px dashed #0078d4; border-radius: 12px; background-color: #333337; }
    QLabel { color: #ffffff; font-size: 18px; font-weight: bold; background: transparent; }
"""

MENU = f"""
    QMenu {{ background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555; padding: 4px; font-size: 14px; {FONT} }}
    QMenu::item {{ padding: 8px 24px 8px 28px; border-radius: 4px; }}
    QMenu::item:selected {{ background-color: #3e3e42; }}
    QMenu::indicator {{ width: 16px; height: 16px; left: 6px; }}
    QMenu::separator {{ height: 1px; background: #444444; margin: 4px 8px; }}
"""
WHEEL = "#2b2b2b"
WHEEL_BORDER = "#555555"

SIDEBAR = "background-color: #181818; border-right: 1px solid #2d2d2d;"
LOGO = "font-size: 20px; font-weight: bold; color: #fff; padding-bottom: 20px; border: none;"
CATEGORY_BUTTON = """
    QPushButton { text-align: left; padding: 12px 15px; background: transparent; border: none; font-size: 15px;
                  color: #cccccc; border-radius: 8px; }
    QPushButton:hover { background-color: #2b2b2b; color: #ffffff; }
    QPushButton:checked { background-color: #333337; color: #ffffff; font-weight: bold; }
"""
SEND_TO_BUTTON = """
    QPushButton { text-align: left; padding: 12px 15px; background: transparent; border: 1px solid #333333;
                  font-size: 14px; color: #aaaaaa; border-radius: 8px; }
    QPushButton:hover { background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555; }
"""

FORMAT_LABEL = "color: #cccccc; font-size: 14px;"
FORMAT_COMBO = """
    QComboBox { background-color: #333333; color: #ffffff; border: 1px solid #555555; border-radius: 6px;
                padding: 4px 10px; min-height: 22px; font-size: 13px; font-weight: bold; }
    QComboBox::drop-down { border: none; }
"""
MERGE_BUTTON = """
    QPushButton { background-color: #333333; border: 1px solid #555555; color: #ffffff; border-radius: 6px;
                  padding: 4px 15px; min-height: 22px; font-size: 13px; font-weight: bold; }
    QPushButton:hover { background-color: #3e3e42; border: 1px solid #777777; }
    QPushButton:pressed { background-color: #2b2b2b; }
    QPushButton:disabled { color: #888888; }
"""

FILE_LIST = """
    QListWidget { background-color: #202020; border: 1px solid #333333; border-radius: 10px; outline: none;
                  padding: 4px; }
    QListWidget::item { border-bottom: 1px solid #2d2d2d; border-radius: 6px; padding: 2px; }
    QListWidget::item:hover { background-color: #2d2d30; }
"""

ROW_NAME = f"background: transparent; color: #ffffff; font-size: 14px; font-weight: bold; {FONT}"
ROW_SIZE = f"background: transparent; color: #aaaaaa; font-size: 13px; {FONT}"
ROW_ARROW = f"background: transparent; color: #666666; font-size: 16px; font-weight: bold; {FONT}"
ROW_ERROR = f"background: transparent; color: {ERROR}; font-size: 12px; {FONT}"


def row_status(color):
    return f"background: transparent; color: {color}; font-size: 13px; font-weight: bold; {FONT}"


ROW_COMBO = f"""
    QComboBox {{ background-color: #333333; color: #ffffff; border: 1px solid #555555; border-radius: 6px;
                 padding: 4px 10px; min-height: 22px; font-size: 13px; font-weight: 600; {FONT} }}
    QComboBox:hover {{ background-color: #3e3e42; border: 1px solid #777777; }}
    QComboBox:on {{ background-color: #444444; border-radius: 6px; }}
    QComboBox:disabled {{ color: #888888; }}
    QComboBox::drop-down {{ border: none; }}
    QComboBox QAbstractItemView {{ background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555;
        border-radius: 4px; selection-background-color: #0078d4; selection-color: #ffffff; outline: none;
        padding: 4px; }}
    QComboBox QAbstractItemView::item {{ min-height: 28px; border-radius: 4px; }}
    QComboBox QAbstractItemView::item:hover {{ background-color: #3e3e42; }}
    QComboBox QAbstractItemView::item:disabled {{ color: #888888; font-size: 11px; text-align: center; }}
"""

STATUS_TEXT = "color: #888888; font-size: 14px;"
OPEN_FOLDER_BUTTON = """
    QPushButton { background-color: #28a745; color: white; border: none; border-radius: 6px; font-weight: bold;
                  font-size: 15px; }
    QPushButton:hover { background-color: #2ebd4e; }
"""
CANCEL_BUTTON = """
    QPushButton { background-color: transparent; color: #ffffff; border: 1px solid #F44336; border-radius: 6px;
                  font-weight: bold; font-size: 15px; }
    QPushButton:hover { background-color: #5a2a28; }
"""

OUTPUT_BUTTON = """
    QPushButton { background: transparent; color: #cccccc; border: 1px solid #555555; border-radius: 6px;
                  padding: 0 15px; font-size: 14px; text-align: left; }
    QPushButton:hover { background-color: #333333; color: #ffffff; }
"""
CHECKBOX = "QCheckBox { color: #cccccc; font-size: 14px; } QCheckBox::indicator { width: 18px; height: 18px; }"
CLEAR_BUTTON = """
    QPushButton { background-color: transparent; border: 1px solid #555555; color: #cccccc; border-radius: 6px;
                  font-size: 15px; font-weight: bold; }
    QPushButton:hover { background-color: #333333; }
    QPushButton:disabled { color: #666666; border-color: #3a3a3a; }
"""
CONVERT_BUTTON = """
    QPushButton { background-color: #0078d4; color: #ffffff; border: none; border-radius: 6px; font-weight: bold;
                  font-size: 15px; }
    QPushButton:hover { background-color: #1084d8; }
    QPushButton:disabled { background-color: #444444; color: #888888; }
"""
