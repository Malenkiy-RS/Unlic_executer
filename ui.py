import sys
import os
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QStackedWidget, QTableWidget,
    QTableWidgetItem, QMessageBox, QScrollArea, QFrame, QSplitter,
    QLineEdit, QDialog, QDialogButtonBox, QSizePolicy, QHeaderView,
    QTextEdit,
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont, QColor, QPalette, QPixmap

import pandas as pd
import logic

from logger import logger


# ─────────────────────────────────────────────────────────────
# Styles
# ─────────────────────────────────────────────────────────────
PALETTE = {
    "bg":         "#0F1117",
    "surface":    "#1A1D27",
    "surface2":   "#22263A",
    "border":     "#2E3350",
    "accent":     "#4F8EF7",
    "accent2":    "#7B5FEB",
    "success":    "#3DD68C",
    "error":      "#F75F5F",
    "warning":    "#F7B955",
    "text":       "#E8ECF8",
    "text2":      "#8892B0",
    "text3":      "#4A526B",
}

STYLE = f"""
QMainWindow, QWidget {{
    background: {PALETTE['bg']};
    color: {PALETTE['text']};
    font-family: 'JetBrains Mono', 'Consolas', monospace;
    font-size: 13px;
}}

QLabel {{
    color: {PALETTE['text']};
    background: transparent;
}}

QPushButton {{
    background: {PALETTE['surface2']};
    color: {PALETTE['text']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
}}
QPushButton:hover {{
    background: {PALETTE['accent']};
    color: white;
    border-color: {PALETTE['accent']};
}}
QPushButton:pressed {{
    background: {PALETTE['accent2']};
    border-color: {PALETTE['accent2']};
}}
QPushButton:disabled {{
    background: {PALETTE['surface']};
    color: {PALETTE['text3']};
    border-color: {PALETTE['border']};
}}

QPushButton#primary {{
    background: {PALETTE['accent']};
    color: white;
    border: none;
    font-weight: bold;
}}
QPushButton#primary:hover {{
    background: {PALETTE['accent2']};
}}

QPushButton#success {{
    background: {PALETTE['success']};
    color: #0F1117;
    border: none;
    font-weight: bold;
}}

QPushButton#danger {{
    background: {PALETTE['error']};
    color: white;
    border: none;
    font-weight: bold;
}}

QPushButton#small {{
    padding: 4px 10px;
    font-size: 11px;
}}

QLineEdit {{
    background: {PALETTE['surface']};
    color: {PALETTE['text']};
    border: 1px solid {PALETTE['border']};
    border-radius: 5px;
    padding: 6px 10px;
}}
QLineEdit:focus {{
    border-color: {PALETTE['accent']};
}}

QTableWidget {{
    background: {PALETTE['surface']};
    color: {PALETTE['text']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
    gridline-color: {PALETTE['border']};
    font-size: 12px;
}}
QTableWidget::item {{
    padding: 4px 8px;
}}
QTableWidget::item:selected {{
    background: {PALETTE['accent']};
    color: white;
}}
QHeaderView::section {{
    background: {PALETTE['surface2']};
    color: {PALETTE['text2']};
    border: none;
    border-bottom: 1px solid {PALETTE['border']};
    border-right: 1px solid {PALETTE['border']};
    padding: 6px 8px;
    font-size: 11px;
    font-weight: bold;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: {PALETTE['surface']};
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: {PALETTE['border']};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: {PALETTE['accent']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QFrame#card {{
    background: {PALETTE['surface']};
    border: 1px solid {PALETTE['border']};
    border-radius: 8px;
}}

QTextEdit {{
    background: {PALETTE['surface']};
    color: {PALETTE['text']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
}}
"""


# ─────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────

def make_label(text, size=13, bold=False, color=None):
    lbl = QLabel(text)
    f = lbl.font()
    f.setPointSize(size)
    f.setBold(bold)
    lbl.setFont(f)
    if color:
        lbl.setStyleSheet(f"color: {color}; background: transparent;")
    return lbl


def make_card(layout: QVBoxLayout | QHBoxLayout | None = None) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    inner = layout if layout else QVBoxLayout()
    inner.setContentsMargins(16, 14, 16, 14)
    inner.setSpacing(8)
    card.setLayout(inner)
    return card, inner


def df_to_table(df: pd.DataFrame, table: QTableWidget):
    table.clear()
    if df is None or df.empty:
        return
    table.setColumnCount(len(df.columns))
    table.setRowCount(len(df))
    table.setHorizontalHeaderLabels([str(c) for c in df.columns])
    for r, row in df.iterrows():
        for ci, val in enumerate(row):
            item = QTableWidgetItem(str(val) if pd.notna(val) else "")
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(r, ci, item)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)


# ─────────────────────────────────────────────────────────────
# Step 1 — File Selection
# ─────────────────────────────────────────────────────────────

class Step1(QWidget):
    files_ready = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.base_path = ""
        self.list_path = ""
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(20)

        # Header
        root.addWidget(make_label("Крок 1 — Вибір файлів", 18, True))
        root.addWidget(make_label(
            "Оберіть два Excel-файли. База містить Unlic-и, Список — адреси куди їх вставити.",
            12, color=PALETTE["text2"]
        ))

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)

        # --- BASE card ---
        base_card, base_lay = make_card()
        base_lay.addWidget(make_label("📂  БАЗА", 13, True, PALETTE["accent"]))
        base_lay.addWidget(make_label(
            "Файл-джерело, з якого тягнемо Unlic.\nОбов'язкові колонки:\n• Адреса будинку\n• № квартири\n• УнНомерОсобРах",
            11, color=PALETTE["text2"]
        ))
        self.base_lbl = make_label("файл не обрано", 11, color=PALETTE["text3"])
        self.base_lbl.setWordWrap(True)
        self.btn_base = QPushButton("Обрати файл")
        self.btn_base.clicked.connect(self._pick_base)
        self.base_status = make_label("", 11)
        self.base_preview = QTableWidget()
        self.base_preview.setMinimumHeight(140)
        base_lay.addWidget(self.base_lbl)
        base_lay.addWidget(self.btn_base)
        base_lay.addWidget(self.base_status)
        base_lay.addWidget(self.base_preview)
        splitter.addWidget(base_card)

        # --- LIST card ---
        list_card, list_lay = make_card()
        list_lay.addWidget(make_label("📋  СПИСОК", 13, True, PALETTE["accent2"]))
        list_lay.addWidget(make_label(
            "Файл-ціль, куди вставляємо Unlic.\nОбов'язкові колонки:\n• number\n• house_number\n• street",
            11, color=PALETTE["text2"]
        ))
        self.list_lbl = make_label("файл не обрано", 11, color=PALETTE["text3"])
        self.list_lbl.setWordWrap(True)
        self.btn_list = QPushButton("Обрати файл")
        self.btn_list.clicked.connect(self._pick_list)
        self.list_status = make_label("", 11)
        self.list_preview = QTableWidget()
        self.list_preview.setMinimumHeight(140)
        list_lay.addWidget(self.list_lbl)
        list_lay.addWidget(self.btn_list)
        list_lay.addWidget(self.list_status)
        list_lay.addWidget(self.list_preview)
        splitter.addWidget(list_card)

        root.addWidget(splitter, 1)

        # Bottom
        bot = QHBoxLayout()
        self.btn_refresh = QPushButton("↺  Оновити")
        self.btn_refresh.clicked.connect(self._refresh)
        self.btn_next = QPushButton("Далі →")
        self.btn_next.setObjectName("primary")
        self.btn_next.setEnabled(False)
        self.btn_next.clicked.connect(self._on_next)
        bot.addWidget(self.btn_refresh)
        bot.addStretch()
        bot.addWidget(self.btn_next)
        root.addLayout(bot)

    def _refresh(self):
        if self.base_path:
            self._load_base(self.base_path)
        if self.list_path:
            self._load_list(self.list_path)

    def on_open(self):
        self._refresh()

    def _pick_base(self):
        path, _ = QFileDialog.getOpenFileName(self, "Обрати базу", "", "Excel (*.xlsx *.xls)")
        if path:
            self.base_path = path
            self._load_base(path)

    def _pick_list(self):
        path, _ = QFileDialog.getOpenFileName(self, "Обрати список", "", "Excel (*.xlsx *.xls)")
        if path:
            self.list_path = path
            self._load_list(path)

    def _load_base(self, path):
        try:
            df = logic.load_excel(path)
            missing = logic.validate_base(df)
            self.base_lbl.setText(Path(path).name)
            self.base_lbl.setStyleSheet(f"color: {PALETTE['text']}; background: transparent;")
            if missing:
                self.base_status.setText(f"⚠ Відсутні: {', '.join(missing)}")
                self.base_status.setStyleSheet(f"color: {PALETTE['error']}; background: transparent;")
                self.base_path = ""
            else:
                self.base_status.setText("✓ Всі колонки є")
                self.base_status.setStyleSheet(f"color: {PALETTE['success']}; background: transparent;")
                df_to_table(df.head(4), self.base_preview)
        except Exception as e:
            self.base_status.setText(f"Помилка: {e}")
            self.base_status.setStyleSheet(f"color: {PALETTE['error']}; background: transparent;")
            self.base_path = ""
        self._update_next()

    def _load_list(self, path):
        try:
            df = logic.load_excel(path)
            missing = logic.validate_list(df)
            self.list_lbl.setText(Path(path).name)
            self.list_lbl.setStyleSheet(f"color: {PALETTE['text']}; background: transparent;")
            if missing:
                self.list_status.setText(f"⚠ Відсутні: {', '.join(missing)}")
                self.list_status.setStyleSheet(f"color: {PALETTE['error']}; background: transparent;")
                self.list_path = ""
            else:
                self.list_status.setText("✓ Всі колонки є")
                self.list_status.setStyleSheet(f"color: {PALETTE['success']}; background: transparent;")
                df_to_table(df.head(4), self.list_preview)
        except Exception as e:
            self.list_status.setText(f"Помилка: {e}")
            self.list_status.setStyleSheet(f"color: {PALETTE['error']}; background: transparent;")
            self.list_path = ""
        self._update_next()

    def _update_next(self):
        self.btn_next.setEnabled(bool(self.base_path and self.list_path))

    def _on_next(self):
        self.files_ready.emit(self.base_path, self.list_path)


# ─────────────────────────────────────────────────────────────
# Edit Street Dialog
# ─────────────────────────────────────────────────────────────

class EditStreetDialog(QDialog):
    def __init__(self, old_value: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Редагувати назву")
        self.setMinimumWidth(420)
        self.setStyleSheet(STYLE)
        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        lay.addWidget(make_label("Поточне значення:", 11, color=PALETTE["text2"]))
        old_lbl = make_label(old_value, 12, bold=True)
        old_lbl.setWordWrap(True)
        lay.addWidget(old_lbl)
        lay.addWidget(make_label("Нове значення:", 11, color=PALETTE["text2"]))
        self.edit = QLineEdit(old_value)
        lay.addWidget(self.edit)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def new_value(self) -> str:
        return self.edit.text().strip()


# ─────────────────────────────────────────────────────────────
# Step 2 — Street normalization
# ─────────────────────────────────────────────────────────────

class StreetListWidget(QWidget):
    """Shows unique street values with edit buttons."""
    def __init__(self, title: str, color: str, getter, renamer, path_getter):
        super().__init__()
        self.getter = getter
        self.renamer = renamer
        self.path_getter = path_getter
        self.color = color
        self._build_ui(title)

    def _build_ui(self, title):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.addWidget(make_label(title, 13, True, self.color))
        self.count_lbl = make_label("", 11, color=PALETTE["text2"])
        hdr.addStretch()
        hdr.addWidget(self.count_lbl)
        lay.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(200)
        self.inner = QWidget()
        self.inner_lay = QVBoxLayout(self.inner)
        self.inner_lay.setContentsMargins(4, 4, 4, 4)
        self.inner_lay.setSpacing(4)
        self.inner_lay.addStretch()
        scroll.setWidget(self.inner)
        lay.addWidget(scroll, 1)

    def refresh(self):
        path = self.path_getter()
        if not path:
            return
        try:
            streets = self.getter(path)
        except Exception as e:
            streets = []
        self.count_lbl.setText(f"{len(streets)} унік.")

        # clear
        while self.inner_lay.count() > 1:
            item = self.inner_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for street in streets:
            row = QFrame()
            row.setObjectName("card")
            row.setStyleSheet(
                f"QFrame#card {{ background: {PALETTE['surface2']}; border: 1px solid {PALETTE['border']}; border-radius: 5px; }}"
            )
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            lbl = QLabel(street)
            lbl.setStyleSheet(f"color: {PALETTE['text']}; background: transparent; font-size: 12px;")
            lbl.setWordWrap(True)
            rl.addWidget(lbl, 1)
            btn = QPushButton("✎")
            btn.setObjectName("small")
            btn.setFixedWidth(34)
            btn.setToolTip("Редагувати")
            btn.clicked.connect(lambda checked=False, s=street: self._edit(s))
            rl.addWidget(btn)
            self.inner_lay.insertWidget(self.inner_lay.count() - 1, row)

    def _edit(self, old_value: str):
        dlg = EditStreetDialog(old_value, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new = dlg.new_value()
            if new and new != old_value:
                try:
                    self.renamer(self.path_getter(), old_value, new)
                    self.refresh()
                except Exception as e:
                    QMessageBox.critical(self, "Помилка", str(e))


class Step2(QWidget):
    go_next = Signal()

    def __init__(self):
        super().__init__()
        self.base_path = ""
        self.list_path = ""
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(16)

        root.addWidget(make_label("Крок 2 — Нормалізація вулиць", 18, True))
        root.addWidget(make_label(
            "Перевірте та відредагуйте назви вулиць у кожному файлі (з точністю до знака і пробіла), щоб вони були типовими.\n"+
            "База: \"Повітрофлотський пр-т,56-Г\" \"Всеволода Змієнка вул.,15/23\"\n"+
            "Список: \"вул. Данченка\", \"вул. Дніпровська набережна\", \"просп. Повітрофлотський\"",
            12, color=PALETTE["text2"]
        ))

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.base_streets = StreetListWidget(
            "📂  БАЗА — Адреса будинку",
            PALETTE["accent"],
            logic.get_unique_streets_base,
            logic.rename_street_in_base,
            lambda: self.base_path,
        )
        splitter.addWidget(self.base_streets)

        self.list_streets = StreetListWidget(
            "📋  СПИСОК — street",
            PALETTE["accent2"],
            logic.get_unique_streets_list,
            logic.rename_street_in_list,
            lambda: self.list_path,
        )
        splitter.addWidget(self.list_streets)

        root.addWidget(splitter, 1)

        bot = QHBoxLayout()
        self.btn_refresh = QPushButton("↺  Оновити")
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_next = QPushButton("Далі →")
        self.btn_next.setObjectName("primary")
        self.btn_next.clicked.connect(self.go_next)
        bot.addWidget(self.btn_refresh)
        bot.addStretch()
        bot.addWidget(self.btn_next)
        root.addLayout(bot)

    def set_paths(self, base_path, list_path):
        self.base_path = base_path
        self.list_path = list_path

    def on_open(self):
        self.refresh()

    def refresh(self):
        self.base_streets.refresh()
        self.list_streets.refresh()


# ─────────────────────────────────────────────────────────────
# Merge Worker Thread
# ─────────────────────────────────────────────────────────────

class MergeWorker(QThread):
    done = Signal(bool, str, object)  # success, msg/path, df

    def __init__(self, base_path, list_path, output_dir):
        super().__init__()
        self.base_path = base_path
        self.list_path = list_path
        self.output_dir = output_dir

    def run(self):
        ok, result, df = logic.run_merge(self.base_path, self.list_path, self.output_dir)
        self.done.emit(ok, result, df)


# ─────────────────────────────────────────────────────────────
# Step 3 — Merge & Result
# ─────────────────────────────────────────────────────────────

class Step3(QWidget):
    def __init__(self):
        super().__init__()
        self.base_path = ""
        self.list_path = ""
        self.output_dir = str(Path.home() / "Desktop")
        self.result_df = None
        self.result_path = ""
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 24)
        root.setSpacing(16)

        root.addWidget(make_label("Крок 3 — Сведення даних", 18, True))

        # Output dir
        dir_card, dir_lay = make_card()
        dir_lay.addWidget(make_label("Папка для збереження результату:", 11, color=PALETTE["text2"]))
        dir_row = QHBoxLayout()
        self.dir_lbl = QLineEdit(self.output_dir)
        self.dir_lbl.setReadOnly(True)
        btn_dir = QPushButton("Обрати")
        btn_dir.clicked.connect(self._pick_dir)
        dir_row.addWidget(self.dir_lbl, 1)
        dir_row.addWidget(btn_dir)
        dir_lay.addLayout(dir_row)
        root.addWidget(dir_card)

        # Mismatch info card
        self.mismatch_card, mismatch_lay = make_card()
        self.mismatch_text = QTextEdit()
        self.mismatch_text.setReadOnly(True)
        self.mismatch_text.setMaximumHeight(120)
        self.mismatch_text.setPlaceholderText("Інформація щодо відповідності вулиць з'явиться тут…")
        mismatch_lay.addWidget(make_label("⚠  Невідповідності вулиць (попередження):", 11, color=PALETTE["warning"]))
        mismatch_lay.addWidget(self.mismatch_text)
        root.addWidget(self.mismatch_card)

        # Run button
        run_row = QHBoxLayout()
        self.btn_refresh = QPushButton("↺  Оновити")
        self.btn_refresh.clicked.connect(self.on_open)
        self.btn_run = QPushButton("▶  Запустити сведення")
        self.btn_run.setObjectName("primary")
        self.btn_run.clicked.connect(self._run)
        self.status_lbl = make_label("", 12)
        run_row.addWidget(self.btn_refresh)
        run_row.addStretch()
        run_row.addWidget(self.btn_run)
        root.addLayout(run_row)
        root.addWidget(self.status_lbl)

        # Result table
        self.result_lbl = make_label("", 11, color=PALETTE["text2"])
        root.addWidget(self.result_lbl)
        self.result_table = QTableWidget()
        root.addWidget(self.result_table, 1)

        # Open file button
        bot = QHBoxLayout()
        self.btn_open = QPushButton("📂  Відкрити файл результату")
        self.btn_open.setObjectName("success")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._open_file)
        bot.addStretch()
        bot.addWidget(self.btn_open)
        root.addLayout(bot)

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Обрати папку", self.output_dir)
        if d:
            self.output_dir = d
            self.dir_lbl.setText(d)

    def set_paths(self, base_path, list_path):
        self.base_path = base_path
        self.list_path = list_path

    def on_open(self):
        if not self.base_path or not self.list_path:
            return
        try:
            mm = logic.check_street_mismatches(self.base_path, self.list_path)
            lines = []
            if mm["not_in_base"]:
                lines.append("В базі немає (з'явяться пусті Unlic):")
                lines += [f"  • {s}" for s in mm["not_in_base"]]
            if mm["not_in_list"]:
                lines.append("У списку немає (зайві в базі):")
                lines += [f"  • {s}" for s in mm["not_in_list"]]
            if not lines:
                lines = ["✓ Всі вулиці списку знайдені в базі"]
            self.mismatch_text.setPlainText("\n".join(lines))
        except Exception as e:
            self.mismatch_text.setPlainText(f"Помилка перевірки: {e}")

        if self.result_df is not None:
            df_to_table(self.result_df, self.result_table)

    def _run(self):
        if not self.base_path or not self.list_path:
            QMessageBox.warning(self, "Увага", "Шляхи до файлів не задано. Поверніться на Крок 1.")
            return
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        self.btn_run.setEnabled(False)
        self.status_lbl.setText("⏳ Виконується сведення…")
        self.status_lbl.setStyleSheet(f"color: {PALETTE['warning']}; background: transparent;")
        self._worker = MergeWorker(self.base_path, self.list_path, self.output_dir)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, success: bool, result: str, df):
        self.btn_run.setEnabled(True)
        if success:
            self.result_path = result
            self.result_df = df
            self.status_lbl.setText(f"✓ Готово! Збережено: {result}")
            self.status_lbl.setStyleSheet(f"color: {PALETTE['success']}; background: transparent;")
            self.result_lbl.setText(f"Результат ({len(df)} рядків):")
            df_to_table(df, self.result_table)
            self.btn_open.setEnabled(True)
        else:
            self.status_lbl.setText(f"✗ Помилка: {result}")
            self.status_lbl.setStyleSheet(f"color: {PALETTE['error']}; background: transparent;")
            self.result_lbl.setText("Помилка під час сведення:")
            self.result_table.clear()
            self.btn_open.setEnabled(False)

    def _open_file(self):
        if self.result_path and Path(self.result_path).exists():
            import subprocess, sys
            if sys.platform == "win32":
                os.startfile(self.result_path)
            elif sys.platform == "darwin":
                subprocess.run(["open", self.result_path])
            else:
                subprocess.run(["xdg-open", self.result_path])


class StreetListWidget(QWidget):
    """Shows unique street values with edit buttons."""
    def __init__(self, title: str, color: str, getter, renamer, path_getter):
        super().__init__()
        self.getter = getter
        self.renamer = renamer
        self.path_getter = path_getter
        self.color = color
        self._build_ui(title)

    def _build_ui(self, title):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.addWidget(make_label(title, 13, True, self.color))
        self.count_lbl = make_label("", 11, color=PALETTE["text2"])
        hdr.addStretch()
        hdr.addWidget(self.count_lbl)
        lay.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(200)
        self.inner = QWidget()
        self.inner_lay = QVBoxLayout(self.inner)
        self.inner_lay.setContentsMargins(4, 4, 4, 4)
        self.inner_lay.setSpacing(4)
        self.inner_lay.addStretch()
        scroll.setWidget(self.inner)
        lay.addWidget(scroll, 1)

    def refresh(self):
        path = self.path_getter()
        if not path:
            return
        try:
            streets = self.getter(path)
        except Exception as e:
            streets = []
        self.count_lbl.setText(f"{len(streets)} унік.")

        # clear
        while self.inner_lay.count() > 1:
            item = self.inner_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for street in streets:
            row = QFrame()
            row.setObjectName("card")
            row.setStyleSheet(
                f"QFrame#card {{ background: {PALETTE['surface2']}; border: 1px solid {PALETTE['border']}; border-radius: 5px; }}"
            )
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            lbl = QLabel(street)
            lbl.setStyleSheet(f"color: {PALETTE['text']}; background: transparent; font-size: 12px;")
            lbl.setWordWrap(True)
            rl.addWidget(lbl, 1)
            btn = QPushButton("✎")
            btn.setObjectName("small")
            btn.setFixedWidth(34)
            btn.setToolTip("Редагувати")
            btn.clicked.connect(lambda checked=False, s=street: self._edit(s))
            rl.addWidget(btn)
            self.inner_lay.insertWidget(self.inner_lay.count() - 1, row)

    def _edit(self, old_value: str):
        dlg = EditStreetDialog(old_value, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new = dlg.new_value()
            if new and new != old_value:
                try:
                    self.renamer(self.path_getter(), old_value, new)
                    self.refresh()
                except Exception as e:
                    QMessageBox.critical(self, "Помилка", str(e))


class Step4(QWidget):
    def __init__(self):
        super().__init__()

        self.log_widget = QTextEdit()

        layout = QVBoxLayout()
        layout.addWidget(self.log_widget)

        self.setLayout(layout)

        # подписка на лог
        logger.new_log.connect(self.add_log)

    def add_log(self, text):
        self.log_widget.append(text)
    

# ─────────────────────────────────────────────────────────────
# Sidebar navigation
# ─────────────────────────────────────────────────────────────

class SidebarBtn(QPushButton):
    def __init__(self, num: str, label: str):
        super().__init__()
        self.setText(f"  {num}  {label}")
        self.setCheckable(True)
        self.setFixedHeight(52)
        self._update_style(False)

    def _update_style(self, active: bool):
        if active:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {PALETTE['accent']};
                    color: white;
                    border: none;
                    border-radius: 0;
                    text-align: left;
                    padding-left: 16px;
                    font-weight: bold;
                    font-size: 13px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {PALETTE['text2']};
                    border: none;
                    border-radius: 0;
                    text-align: left;
                    padding-left: 16px;
                    font-size: 13px;
                }}
                QPushButton:hover {{
                    background: {PALETTE['surface2']};
                    color: {PALETTE['text']};
                }}
            """)

    def setActive(self, active: bool):
        self._update_style(active)


# ─────────────────────────────────────────────────────────────
# Main Window
# ─────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Unlic Merger")
        self.setMinimumSize(1050, 680)
        self.resize(1200, 760)
        self.setStyleSheet(STYLE)
        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_lay = QHBoxLayout(central)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        # Sidebar
        sidebar = QWidget()
        sidebar.setFixedWidth(200)
        sidebar.setStyleSheet(f"background: {PALETTE['surface']}; border-right: 1px solid {PALETTE['border']};")
        s_lay = QVBoxLayout(sidebar)
        s_lay.setContentsMargins(0, 0, 0, 0)
        s_lay.setSpacing(0)

        brand = QLabel("  unlic\n  merger")
        brand.setStyleSheet(f"""
            color: {PALETTE['accent']};
            font-size: 18px;
            font-weight: bold;
            font-family: 'JetBrains Mono', monospace;
            padding: 20px 16px 12px;
            background: transparent;
        """)
        s_lay.addWidget(brand)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(f"background: {PALETTE['border']};")
        s_lay.addWidget(divider)
        s_lay.addSpacing(8)

        self.nav_btns = []
        labels = [
            ("01", "Файли"),
            ("02", "Вулиці"),
            ("03", "Сведення"),
            ("04", "Логи"),
        ]
        for i, (num, lbl) in enumerate(labels):
            btn = SidebarBtn(num, lbl)
            btn.clicked.connect(lambda checked=False, idx=i: self._go_to(idx))
            s_lay.addWidget(btn)
            self.nav_btns.append(btn)

        s_lay.addStretch()

        ver = QLabel("v1.0")
        ver.setStyleSheet(f"color: {PALETTE['text3']}; font-size: 10px; padding: 8px 16px; background: transparent;")
        s_lay.addWidget(ver)

        main_lay.addWidget(sidebar)

        # Stack
        self.stack = QStackedWidget()
        self.step1 = Step1()
        self.step2 = Step2()
        self.step3 = Step3()
        self.step4 = Step4()

        self.stack.addWidget(self.step1)
        self.stack.addWidget(self.step2)
        self.stack.addWidget(self.step3)
        self.stack.addWidget(self.step4)
        main_lay.addWidget(self.stack, 1)

        # Signals
        self.step1.files_ready.connect(self._on_files_ready)
        self.step2.go_next.connect(lambda: self._go_to(2))

        self._go_to(0)

    def _go_to(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self.nav_btns):
            btn.setActive(i == idx)

        # call on_open for each step
        current = self.stack.currentWidget()
        if hasattr(current, "on_open"):
            current.on_open()

    def _on_files_ready(self, base_path: str, list_path: str):
        self.step2.set_paths(base_path, list_path)
        self.step3.set_paths(base_path, list_path)
        self._go_to(1)


# ─────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Unlic Merger")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
