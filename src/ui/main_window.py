import os
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QLabel, QListWidget, QPushButton, QFileDialog, QFrame, 
                               QAbstractItemView, QListWidgetItem, QComboBox, QCheckBox, QApplication)
from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFontMetrics
from PySide6.QtWidgets import QSizePolicy
from core.converter import ConvertTask

class ElidedLabel(QLabel):
    def __init__(self, text=""):
        super().__init__(text)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def sizeHint(self):
        metrics = QFontMetrics(self.font())
        size = metrics.size(Qt.TextFlag.TextSingleLine, "...")
        size.setHeight(super().sizeHint().height())
        return size

    def minimumSizeHint(self):
        return self.sizeHint()

    def setText(self, text):
        self._full_text = text
        self._update_elision()

    def resizeEvent(self, event):
        self._update_elision()
        super().resizeEvent(event)
        
    def _update_elision(self):
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideMiddle, self.width())
        super().setText(elided)

class DropZone(QFrame):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QFrame { border: 2px dashed #5c5c5c; border-radius: 12px; background-color: #252526; }
            QFrame:hover { border: 2px dashed #0078d4; background-color: #2d2d30; }
            QLabel { color: #a0a0a0; font-size: 18px; font-weight: bold; background: transparent; }
        """)
        layout = QVBoxLayout(self)
        self.label = QLabel("Перетащите файлы сюда\nили нажмите для выбора")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            self.setStyleSheet("""
                QFrame { border: 2px dashed #0078d4; border-radius: 12px; background-color: #333337; }
                QLabel { color: #ffffff; font-size: 18px; font-weight: bold; background: transparent; }
            """)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.setStyleSheet("""
            QFrame { border: 2px dashed #5c5c5c; border-radius: 12px; background-color: #252526; }
            QFrame:hover { border: 2px dashed #0078d4; background-color: #2d2d30; }
            QLabel { color: #a0a0a0; font-size: 18px; font-weight: bold; background: transparent; }
        """)

    def dropEvent(self, event: QDropEvent):
        self.dragLeaveEvent(event)
        urls = event.mimeData().urls()
        files = [url.toLocalFile() for url in urls]
        self.main_window.add_files(files)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.main_window.browse_files()

class FileItemWidget(QWidget):
    def __init__(self, file_path, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(15)
        
        font_style = "font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;"
        
        name = os.path.basename(file_path)
        self.lbl_name = ElidedLabel(name)
        self.lbl_name.setToolTip(name)
        self.lbl_name.setStyleSheet(f"background: transparent; color: #ffffff; font-size: 14px; font-weight: bold; {font_style}")
        
        try:
            size_mb = os.path.getsize(file_path) / (1024 * 1024)
            size_str = f"{size_mb:.1f} MB"
        except:
            size_str = "Unknown"
            
        self.lbl_size = QLabel(size_str)
        self.lbl_size.setFixedWidth(80)
        self.lbl_size.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_size.setStyleSheet(f"background: transparent; color: #aaaaaa; font-size: 13px; {font_style}")
        
        arrow = QLabel("→")
        arrow.setFixedWidth(20)
        arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        arrow.setStyleSheet(f"background: transparent; color: #666666; font-size: 16px; font-weight: bold; {font_style}")
        
        self.combo_format = QComboBox()
        self.combo_format.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        
        from PySide6.QtWidgets import QListView
        view = QListView()
        view.setMinimumWidth(100)
        self.combo_format.setView(view)
        
        ext = os.path.splitext(file_path)[1].lower()
        image_exts = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tiff'}
        video_exts = {'.mp4', '.mkv', '.avi', '.mov', '.webm'}
        audio_exts = {'.mp3', '.wav', '.flac', '.aac', '.ogg'}
        doc_exts = {'.pdf', '.docx', '.txt', '.md', '.html'}
        table_exts = {'.csv', '.xlsx'}
        
        if ext in image_exts:
            self.combo_format.addItem("-- Изображения --")
            self.combo_format.model().item(0).setEnabled(False)
            formats = ["PNG", "JPG", "WEBP", "BMP", "GIF"]
            self.combo_format.addItems(formats)
            self.combo_format.setCurrentText(ext[1:].upper() if ext[1:].upper() in formats else "JPG")
        elif ext in video_exts:
            self.combo_format.addItem("-- Видео --")
            self.combo_format.model().item(0).setEnabled(False)
            formats = ["MP4", "MKV", "AVI", "MOV", "WEBM", "GIF"]
            self.combo_format.addItems(formats)
            self.combo_format.insertSeparator(self.combo_format.count())
            self.combo_format.addItem("-- Аудио --")
            self.combo_format.model().item(self.combo_format.count()-1).setEnabled(False)
            self.combo_format.addItems(["MP3", "WAV", "OGG"])
            self.combo_format.setCurrentText(ext[1:].upper() if ext[1:].upper() in formats else "MP4")
        elif ext in audio_exts:
            self.combo_format.addItem("-- Аудио --")
            self.combo_format.model().item(0).setEnabled(False)
            formats = ["MP3", "WAV", "FLAC", "AAC", "OGG"]
            self.combo_format.addItems(formats)
            self.combo_format.setCurrentText(ext[1:].upper() if ext[1:].upper() in formats else "MP3")
        elif ext in doc_exts:
            self.combo_format.addItem("-- Документы --")
            self.combo_format.model().item(0).setEnabled(False)
            if ext == '.pdf':
                formats = ["DOCX", "PDF"]
                self.combo_format.addItems(formats)
                self.combo_format.setCurrentIndex(1)
            else:
                formats = ["DOCX", "TXT", "MD", "HTML"]
                self.combo_format.addItems(formats)
                self.combo_format.setCurrentText(ext[1:].upper() if ext[1:].upper() in formats else "DOCX")
        elif ext in table_exts:
            self.combo_format.addItem("-- Таблицы --")
            self.combo_format.model().item(0).setEnabled(False)
            formats = ["XLSX"] if ext == '.csv' else ["CSV"]
            self.combo_format.addItems(formats)
            self.combo_format.setCurrentIndex(1)
        else:
            self.combo_format.addItems([ext[1:].upper()])
            
        self.combo_format.setStyleSheet(f"""
            QComboBox {{ 
                background-color: #333333; 
                color: #ffffff; 
                border: 1px solid #555555; 
                border-radius: 6px; 
                padding: 4px 10px; 
                min-height: 22px;
                font-size: 13px; 
                font-weight: 600; 
                {font_style} 
            }}
            QComboBox:hover {{
                background-color: #3e3e42;
                border: 1px solid #777777;
            }}
            QComboBox:on {{
                background-color: #444444;
                border-radius: 6px;
            }}
            QComboBox::drop-down {{ 
                border: none; 
            }}
            QComboBox QAbstractItemView {{
                background-color: #2b2b2b;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 4px;
                selection-background-color: #0078d4;
                selection-color: #ffffff;
                outline: none;
                padding: 4px;
            }}
            QComboBox QAbstractItemView::item {{
                min-height: 28px;
                border-radius: 4px;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background-color: #3e3e42;
            }}
            QComboBox QAbstractItemView::item:disabled {{
                color: #888888;
                font-size: 11px;
                text-align: center;
            }}
        """)
        
        self.lbl_status = QLabel("Готов")
        self.lbl_status.setFixedWidth(130)
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_status.setStyleSheet(f"background: transparent; color: #aaaaaa; font-size: 13px; font-weight: bold; {font_style}")
        
        layout.addWidget(self.lbl_name, stretch=1)
        layout.addWidget(self.lbl_size)
        layout.addWidget(arrow)
        layout.addWidget(self.combo_format)
        layout.addWidget(self.lbl_status)

    def set_status(self, text, color="#aaaaaa"):
        self.lbl_status.setText(text)
        font_style = "font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;"
        self.lbl_status.setStyleSheet(f"background: transparent; color: {color}; font-size: 13px; font-weight: bold; {font_style}")

    def set_progress(self, percent):
        self.set_status(f"Обработка... {percent}%", "#0078d4")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OmniConvert")
        self.resize(1000, 650)
        self.setStyleSheet("background-color: #1e1e1e; font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;")
        
        self.threadpool = QThreadPool()
        self.output_dir = None
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # --- Боковая панель ---
        self.sidebar = QWidget()
        self.sidebar.setFixedWidth(220)
        self.sidebar.setStyleSheet("background-color: #181818; border-right: 1px solid #2d2d2d;")
        self.sidebar.hide()
        
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)
        
        lbl_logo = QLabel("🔄 OmniConvert")
        lbl_logo.setStyleSheet("font-size: 20px; font-weight: bold; color: #fff; padding-bottom: 20px; border: none;")
        sidebar_layout.addWidget(lbl_logo)
        
        from PySide6.QtWidgets import QButtonGroup
        self.category_group = QButtonGroup(self)
        self.sidebar_buttons = {}
        
        categories = [
            ("📁 Все файлы", "all"), 
            ("🖼️ Изображения", "image"), 
            ("🎬 Видео", "video"), 
            ("🎵 Аудио", "audio"), 
            ("📄 Документы", "doc"),
            ("📊 Таблицы", "table")
        ]
        
        for text, cat_id in categories:
            btn = QPushButton(text)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setCheckable(True)
            self.category_group.addButton(btn)
            
            if cat_id == "all":
                btn.setChecked(True)
                
            btn.setStyleSheet("""
                QPushButton { text-align: left; padding: 12px 15px; background: transparent; border: none; font-size: 15px; color: #cccccc; border-radius: 8px; }
                QPushButton:hover { background-color: #2b2b2b; color: #ffffff; }
                QPushButton:checked { background-color: #333337; color: #ffffff; font-weight: bold; }
            """)
            btn.clicked.connect(lambda checked=False, cid=cat_id: self.filter_list(cid))
            sidebar_layout.addWidget(btn)
            self.sidebar_buttons[cat_id] = btn
            
        sidebar_layout.addStretch()
        
        self.btn_install_ctx = QPushButton("В меню 'Отправить'")
        self.btn_install_ctx.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_install_ctx.setStyleSheet("""
            QPushButton { text-align: left; padding: 12px 15px; background: transparent; border: 1px solid #333333; font-size: 14px; color: #aaaaaa; border-radius: 8px; }
            QPushButton:hover { background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555;}
        """)
        self.btn_install_ctx.clicked.connect(self.install_context_menu)
        sidebar_layout.addWidget(self.btn_install_ctx)
        
        main_layout.addWidget(self.sidebar)
        
        # --- Контентная часть ---
        content_area = QWidget()
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(30, 30, 30, 30)
        content_layout.setSpacing(15)
        
        self.drop_zone = DropZone(self)
        self.drop_zone.setMinimumHeight(150)
        content_layout.addWidget(self.drop_zone)
        
        # --- Панель массовых действий ---
        self.mass_action_widget = QWidget()
        mass_layout = QHBoxLayout(self.mass_action_widget)
        mass_layout.setContentsMargins(5, 5, 5, 5)
        
        lbl_mass = QLabel("Применить ко всем:")
        lbl_mass.setStyleSheet("color: #cccccc; font-size: 14px;")
        
        self.combo_mass = QComboBox()
        self.combo_mass.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.combo_mass.setStyleSheet("""
            QComboBox { background-color: #333333; color: #ffffff; border: 1px solid #555555; border-radius: 6px; padding: 4px 10px; min-height: 22px; font-size: 13px; font-weight: bold; }
            QComboBox::drop-down { border: none; }
        """)
        self.combo_mass.activated.connect(self.apply_mass_format)
        
        self.btn_merge_pdf = QPushButton("Склеить в один PDF")
        self.btn_merge_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_merge_pdf.hide()
        self.btn_merge_pdf.clicked.connect(self.merge_pdfs)
        self.btn_merge_pdf.setStyleSheet("""
            QPushButton { background-color: #333333; border: 1px solid #555555; color: #ffffff; border-radius: 6px; padding: 4px 15px; min-height: 22px; font-size: 13px; font-weight: bold; }
            QPushButton:hover { background-color: #3e3e42; border: 1px solid #777777; }
            QPushButton:pressed { background-color: #2b2b2b; }
        """)
        
        mass_layout.addWidget(lbl_mass)
        mass_layout.addWidget(self.combo_mass)
        mass_layout.addSpacing(15)
        mass_layout.addWidget(self.btn_merge_pdf)
        mass_layout.addStretch()
        
        content_layout.addWidget(self.mass_action_widget)
        self.mass_action_widget.hide()
        
        self.file_list = QListWidget()
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.file_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.file_list.setStyleSheet("""
            QListWidget { 
                background-color: #202020; 
                border: 1px solid #333333; 
                border-radius: 10px; 
                outline: none; 
                padding: 4px;
            }
            QListWidget::item { 
                border-bottom: 1px solid #2d2d2d; 
                border-radius: 6px;
                padding: 2px;
            }
            QListWidget::item:hover { 
                background-color: #2d2d30; 
            }
        """)
        content_layout.addWidget(self.file_list)
        
        # --- Нижняя панель ---
        self.lbl_status_global = QLabel("Добавьте файлы или медиа для начала.")
        self.lbl_status_global.setStyleSheet("color: #888888; font-size: 14px;")
        content_layout.addWidget(self.lbl_status_global)
        
        bottom_layout = QHBoxLayout()
        
        self.btn_output = QPushButton("📂 Сохранять рядом с оригиналом")
        self.btn_output.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_output.clicked.connect(self.select_output_folder)
        self.btn_output.setFixedHeight(45)
        self.btn_output.setStyleSheet("""
            QPushButton { background: transparent; color: #cccccc; border: 1px solid #555555; border-radius: 6px; padding: 0 15px; font-size: 14px; text-align: left;}
            QPushButton:hover { background-color: #333333; color: #ffffff;}
        """)
        
        self.cb_optimize = QCheckBox(" Сжать файлы")
        self.cb_optimize.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_optimize.setStyleSheet("QCheckBox { color: #cccccc; font-size: 14px; } QCheckBox::indicator { width: 18px; height: 18px; }")
        
        self.cb_remove_bg = QCheckBox(" Удалить фон")
        self.cb_remove_bg.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_remove_bg.setStyleSheet("QCheckBox { color: #cccccc; font-size: 14px; } QCheckBox::indicator { width: 18px; height: 18px; }")
        self.cb_remove_bg.stateChanged.connect(self.on_remove_bg_changed)
        
        self.cb_zip = QCheckBox(" В ZIP-архив")
        self.cb_zip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_zip.setStyleSheet("QCheckBox { color: #cccccc; font-size: 14px; } QCheckBox::indicator { width: 18px; height: 18px; }")
        
        self.btn_clear = QPushButton("Очистить список")
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.clicked.connect(self.clear_list)
        self.btn_clear.setFixedSize(150, 45)
        self.btn_clear.setStyleSheet("""
            QPushButton { background-color: transparent; border: 1px solid #555555; color: #cccccc; border-radius: 6px; font-size: 15px; font-weight: bold; }
            QPushButton:hover { background-color: #333333; }
        """)
        
        self.btn_open_folder = QPushButton("📂 Открыть папку")
        self.btn_open_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_folder.setFixedSize(160, 45)
        self.btn_open_folder.hide()
        self.btn_open_folder.clicked.connect(self.open_output_folder)
        self.btn_open_folder.setStyleSheet("""
            QPushButton { background-color: #28a745; color: white; border: none; border-radius: 6px; font-weight: bold; font-size: 15px; }
            QPushButton:hover { background-color: #2ebd4e; }
        """)
        
        self.btn_convert = QPushButton("Конвертировать")
        self.btn_convert.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_convert.setFixedSize(160, 45)
        self.btn_convert.clicked.connect(self.start_conversion)
        self.btn_convert.setStyleSheet("""
            QPushButton { background-color: #0078d4; color: #ffffff; border: none; border-radius: 6px; font-weight: bold; font-size: 15px; }
            QPushButton:hover { background-color: #1084d8; }
            QPushButton:disabled { background-color: #444444; color: #888888; }
        """)
        
        bottom_layout.addWidget(self.btn_output)
        bottom_layout.addSpacing(15)
        bottom_layout.addWidget(self.cb_optimize)
        bottom_layout.addSpacing(10)
        bottom_layout.addWidget(self.cb_remove_bg)
        bottom_layout.addSpacing(10)
        bottom_layout.addWidget(self.cb_zip)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.btn_clear)
        bottom_layout.addSpacing(10)
        bottom_layout.addWidget(self.btn_open_folder)
        bottom_layout.addWidget(self.btn_convert)
        content_layout.addLayout(bottom_layout)
        
        main_layout.addWidget(content_area)

    def install_context_menu(self):
        import sys
        import os
        import subprocess
        from PySide6.QtWidgets import QMessageBox
        
        sendto_dir = os.path.join(os.environ['APPDATA'], 'Microsoft', 'Windows', 'SendTo')
        shortcut_path = os.path.join(sendto_dir, 'OmniConvert.lnk')
        
        target = sys.executable if getattr(sys, 'frozen', False) else sys.executable
        args = "" if getattr(sys, 'frozen', False) else f'"{os.path.abspath(sys.argv[0])}"'
        
        vbs = f'''
Set oWS = WScript.CreateObject("WScript.Shell")
sLinkFile = "{shortcut_path}"
Set oLink = oWS.CreateShortcut(sLinkFile)
oLink.TargetPath = "{target}"
oLink.Arguments = "{args}"
oLink.Save
'''
        vbs_path = os.path.join(os.environ['TEMP'], 'create_shortcut.vbs')
        try:
            with open(vbs_path, 'w', encoding='utf-8') as f:
                f.write(vbs)
            subprocess.run(['cscript.exe', '//Nologo', vbs_path], creationflags=subprocess.CREATE_NO_WINDOW)
            if os.path.exists(vbs_path): os.remove(vbs_path)
            QMessageBox.information(self, "Успех", "OmniConvert успешно добавлен в меню Windows!\nТеперь вы можете выделить файлы, нажать правую кнопку мыши -> Отправить -> OmniConvert.")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось добавить в меню 'Отправить':\n{e}")

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения")
        if folder:
            self.output_dir = folder
            folder_name = os.path.basename(folder)
            if not folder_name: folder_name = folder
            self.btn_output.setText(f"📂 Сохранять в: {folder_name}")

    def add_files(self, files):
        for f in files:
            exists = False
            for i in range(self.file_list.count()):
                widget = self.file_list.itemWidget(self.file_list.item(i))
                if widget and widget.file_path == f:
                    exists = True
                    break
            
            if not exists:
                list_item = QListWidgetItem(self.file_list)
                widget = FileItemWidget(f)
                list_item.setSizeHint(widget.sizeHint())
                self.file_list.addItem(list_item)
                self.file_list.setItemWidget(list_item, widget)
        
        count = self.file_list.count()
        self.lbl_status_global.setText(f"Файлов в очереди: {count}")
        self.update_sidebar_categories()
        
        if self.cb_remove_bg.isChecked():
            self.on_remove_bg_changed(Qt.CheckState.Checked.value)
        
        self.btn_open_folder.hide()
        self.btn_convert.show()

    def clear_list(self):
        self.file_list.clear()
        self.update_sidebar_categories()
        self.lbl_status_global.setText("Добавьте файлы или медиа для начала.")
        self.btn_open_folder.hide()
        self.btn_convert.show()

    def update_sidebar_categories(self):
        if self.file_list.count() == 0:
            self.sidebar.hide()
            self.mass_action_widget.hide()
            return
            
        self.sidebar.show()
        
        present_categories = set(["all"])
        image_exts = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tiff'}
        video_exts = {'.mp4', '.mkv', '.avi', '.mov', '.webm'}
        audio_exts = {'.mp3', '.wav', '.flac', '.aac', '.ogg'}
        doc_exts = {'.pdf', '.docx', '.txt', '.md', '.html'}
        table_exts = {'.csv', '.xlsx'}
        
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            widget = self.file_list.itemWidget(item)
            if not widget: continue
            
            ext = os.path.splitext(widget.file_path)[1].lower()
            if ext in image_exts: present_categories.add("image")
            elif ext in video_exts: present_categories.add("video")
            elif ext in audio_exts: present_categories.add("audio")
            elif ext in doc_exts: present_categories.add("doc")
            elif ext in table_exts: present_categories.add("table")
            
        for cat_id, btn in self.sidebar_buttons.items():
            if cat_id in present_categories:
                btn.show()
            else:
                btn.hide()
                if btn.isChecked():
                    self.sidebar_buttons["all"].setChecked(True)
                    
        # Update mass actions layout based on active category
        for btn in self.category_group.buttons():
            if btn.isChecked():
                # We extract cid from our dictionary
                cat_id = "all"
                for cid, button in self.sidebar_buttons.items():
                    if button == btn: cat_id = cid
                self.filter_list(cat_id)
                break

    def browse_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Выберите файлы для конвертации")
        if files:
            self.add_files(files)

    def filter_list(self, category):
        image_exts = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tiff'}
        video_exts = {'.mp4', '.mkv', '.avi', '.mov', '.webm'}
        audio_exts = {'.mp3', '.wav', '.flac', '.aac', '.ogg'}
        doc_exts = {'.pdf', '.docx', '.txt', '.md', '.html'}
        table_exts = {'.csv', '.xlsx'}
        
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            widget = self.file_list.itemWidget(item)
            if not widget: continue
            
            ext = os.path.splitext(widget.file_path)[1].lower()
            show = False
            
            if category == "all": show = True
            elif category == "image" and ext in image_exts: show = True
            elif category == "video" and ext in video_exts: show = True
            elif category == "audio" and ext in audio_exts: show = True
            elif category == "doc" and ext in doc_exts: show = True
            elif category == "table" and ext in table_exts: show = True
            
            item.setHidden(not show)

        active_super = None
        if category != "all":
            active_super = category
        else:
            super_cats = set()
            for i in range(self.file_list.count()):
                widget = self.file_list.itemWidget(self.file_list.item(i))
                ext = os.path.splitext(widget.file_path)[1].lower()
                if ext in image_exts: super_cats.add("image")
                elif ext in video_exts: super_cats.add("video")
                elif ext in audio_exts: super_cats.add("audio")
                elif ext in doc_exts: super_cats.add("doc")
                elif ext in table_exts: super_cats.add("table")
            
            if len(super_cats) == 1:
                active_super = list(super_cats)[0]
                
        if not active_super:
            self.mass_action_widget.hide()
        else:
            self.mass_action_widget.show()
            self.combo_mass.blockSignals(True)
            self.combo_mass.clear()
            self.btn_merge_pdf.hide()
            
            if active_super == "image":
                if self.cb_remove_bg.isChecked():
                    self.combo_mass.addItems(["PNG", "WEBP", "GIF"])
                else:
                    self.combo_mass.addItems(["PNG", "JPG", "WEBP", "BMP", "GIF"])
            elif active_super == "video":
                self.combo_mass.addItems(["MP4", "MKV", "AVI", "MOV", "WEBM", "GIF"])
            elif active_super == "audio":
                self.combo_mass.addItems(["MP3", "WAV", "FLAC", "AAC", "OGG"])
            elif active_super == "doc":
                self.combo_mass.addItems(["DOCX", "TXT", "MD", "HTML", "PDF"])
                self.btn_merge_pdf.show()
            elif active_super == "table":
                self.combo_mass.addItems(["CSV", "XLSX"])
                
            self.combo_mass.blockSignals(False)

    def on_remove_bg_changed(self, state):
        is_checked = (state == Qt.CheckState.Checked.value)
        image_exts = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tiff'}
        transparent_formats = ["PNG", "WEBP", "GIF"]
        all_formats = ["PNG", "JPG", "WEBP", "BMP", "GIF"]
        
        for i in range(self.file_list.count()):
            widget = self.file_list.itemWidget(self.file_list.item(i))
            ext = os.path.splitext(widget.file_path)[1].lower()
            if ext in image_exts:
                current = widget.combo_format.currentText()
                widget.combo_format.blockSignals(True)
                widget.combo_format.clear()
                if is_checked:
                    widget.combo_format.addItems(transparent_formats)
                    widget.combo_format.setCurrentText(current if current in transparent_formats else "PNG")
                else:
                    widget.combo_format.addItems(all_formats)
                    widget.combo_format.setCurrentText(current)
                widget.combo_format.blockSignals(False)
                    
        if self.mass_action_widget.isVisible():
            if self.combo_mass.findText("PNG") >= 0:
                current = self.combo_mass.currentText()
                self.combo_mass.blockSignals(True)
                self.combo_mass.clear()
                if is_checked:
                    self.combo_mass.addItems(transparent_formats)
                    self.combo_mass.setCurrentText(current if current in transparent_formats else "PNG")
                else:
                    self.combo_mass.addItems(all_formats)
                    self.combo_mass.setCurrentText(current)
                self.combo_mass.blockSignals(False)

    def apply_mass_format(self, index):
        if index < 0: return
        target = self.combo_mass.itemText(index)
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if not item.isHidden():
                widget = self.file_list.itemWidget(item)
                idx = widget.combo_format.findText(target)
                if idx >= 0:
                    widget.combo_format.setCurrentIndex(idx)

    def merge_pdfs(self):
        import pymupdf
        import subprocess
        
        pdf_files = []
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if not item.isHidden():
                widget = self.file_list.itemWidget(item)
                if widget.file_path.lower().endswith('.pdf'):
                    pdf_files.append(widget.file_path)
                    
        if len(pdf_files) < 2:
            self.lbl_status_global.setText("Для склейки нужно минимум 2 PDF-файла.")
            return
            
        folder = self.output_dir if self.output_dir else os.path.dirname(pdf_files[0])
        output_path = os.path.join(folder, "Merged_Document.pdf")
        
        self.lbl_status_global.setText("Склеиваем PDF...")
        QApplication.processEvents()
        
        try:
            merged = pymupdf.open()
            for pdf in pdf_files:
                doc = pymupdf.open(pdf)
                merged.insert_pdf(doc)
                doc.close()
            merged.save(output_path)
            merged.close()
            self.lbl_status_global.setText(f"Успешно склеено в: Merged_Document.pdf")
        except Exception as e:
            self.lbl_status_global.setText(f"Ошибка при склейке: {str(e)}")

    def open_output_folder(self):
        import subprocess
        if self.file_list.count() == 0: return
        folder = self.output_dir if self.output_dir else os.path.dirname(self.file_list.itemWidget(self.file_list.item(0)).file_path)
        if os.name == 'nt':
            subprocess.Popen(f'explorer "{folder}"')

    def start_conversion(self):
        if self.file_list.count() == 0:
            return
            
        self.btn_convert.setEnabled(False)
        self.btn_convert.setText("В процессе...")
        self.lbl_status_global.setText("Конвертация начата. Пожалуйста, подождите...")
        self.converted_files = []
        
        for i in range(self.file_list.count()):
            widget = self.file_list.itemWidget(self.file_list.item(i))
            
            if widget.lbl_status.text() == "Успешно":
                continue
                
            widget.set_progress(0)
            target_format = widget.combo_format.currentText()
            optimize_web = self.cb_optimize.isChecked()
            remove_bg = self.cb_remove_bg.isChecked()
            
            task = ConvertTask(widget.file_path, target_format, self.output_dir, optimize=optimize_web, remove_bg=remove_bg)
            task.signals.progress.connect(self.on_conversion_progress)
            task.signals.finished.connect(self.on_conversion_finished)
            self.threadpool.start(task)

    def on_conversion_progress(self, file_path, percent):
        for i in range(self.file_list.count()):
            widget = self.file_list.itemWidget(self.file_list.item(i))
            if widget.file_path == file_path:
                widget.set_progress(percent)
                break

    def on_conversion_finished(self, file_path, success, message, output_file):
        for i in range(self.file_list.count()):
            widget = self.file_list.itemWidget(self.file_list.item(i))
            if widget.file_path == file_path:
                if success:
                    widget.set_status("Успешно", "#4CAF50")
                    if output_file:
                        self.converted_files.append(output_file)
                else:
                    widget.set_status(f"Ошибка", "#F44336")
                break
        
        all_done = True
        for i in range(self.file_list.count()):
            w = self.file_list.itemWidget(self.file_list.item(i))
            if "Обработка..." in w.lbl_status.text():
                all_done = False
                
        if all_done:
            if getattr(self, "cb_zip", None) and self.cb_zip.isChecked() and self.converted_files:
                self.lbl_status_global.setText("Архивация в ZIP...")
                QApplication.processEvents()
                import zipfile
                folder = self.output_dir if self.output_dir else os.path.dirname(self.converted_files[0])
                zip_path = os.path.join(folder, "OmniConvert_Archive.zip")
                counter = 1
                while os.path.exists(zip_path):
                    zip_path = os.path.join(folder, f"OmniConvert_Archive_{counter}.zip")
                    counter += 1
                try:
                    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                        for f in self.converted_files:
                            zipf.write(f, os.path.basename(f))
                    self.lbl_status_global.setText(f"Конвертация завершена! Архив создан: {os.path.basename(zip_path)}")
                except Exception as e:
                    self.lbl_status_global.setText(f"Конвертация завершена, но ошибка архивации: {e}")
            else:
                self.lbl_status_global.setText("Конвертация завершена!")
                
            self.btn_convert.hide()
            self.btn_open_folder.show()
