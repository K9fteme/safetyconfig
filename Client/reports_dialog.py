# client/reports_dialog.py
from PyQt6 import QtWidgets, QtCore, QtGui
import os
import tempfile
import requests


class ReportsDialog(QtWidgets.QDialog):
    """Диалог просмотра и управления архивом отчетов"""

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api_client = api_client
        self.temp_dir = tempfile.mkdtemp()

        self.setWindowTitle("Архив отчетов")
        self.setMinimumSize(800, 450)

        # Стили как на главном экране
        gradient_bg = (
            "background-color: qlineargradient(spread:pad, x1:1, y1:1, x2:0, y2:0, "
            "stop:0 rgba(81, 0, 135, 255), stop:0.427447 rgba(41, 61, 132, 235), "
            "stop:1 rgba(155, 79, 165, 255));"
        )
        self.setStyleSheet(f"{gradient_bg} color: white; font-weight: bold; font-size: 10pt;")

        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(10)

        # Заголовок
        title = QtWidgets.QLabel("📁 Архив отчетов безопасности")
        title.setStyleSheet("font-size: 14pt; padding: 10px; font-weight: bold; background-color: rgba(255, 255, 255, 30); border: 1px solid rgba(255,255,255,40); border-radius: 7px;")
        title.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Таблица отчетов
        self.table = QtWidgets.QTableView()
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)  # Убираем фокусную рамку

        # Стиль таблицы как на главном экране
        table_font = QtGui.QFont()
        table_font.setPointSize(10)
        table_font.setBold(True)
        self.table.setFont(table_font)

        self.table.horizontalHeader().setStyleSheet(
            "QHeaderView::section {"
            "background-color: rgba(109, 68, 116, 0.851); "
            "color: white; "
            "border: 1px solid rgba(255,255,255,80); "
            "font-size: 10pt; "
            "font-weight: bold;"
            "padding: 5px;"
            "}"
        )
        self.table.verticalHeader().setStyleSheet(
            "QHeaderView::section {"
            "background-color: rgba(109, 68, 116, 0.851); "
            "color: white; "
            "font-size: 10pt; "
            "font-weight: bold;"
            "}"
        )
        self.table.setStyleSheet(
            "QTableView {"
            "background-color: rgba(255, 255, 255, 30); "
            "border: 1px solid rgba(255,255,255,80); "
            "border-radius: 10px; "
            "color: white; "
            "font-size: 10pt; "
            "font-weight: bold;"
            "outline: none;"
            "} "
            "QTableView::item {"
            "background-color: rgba(255, 255, 255, 10); "
            "border: 1px solid rgba(255,255,255,80); "
            "color: white; "
            "font-size: 10pt; "
            "font-weight: bold;"
            "padding: 5px;"
            "outline: none;"
            "} "
            "QTableView::item:selected {"
            "background-color: rgba(109, 68, 116, 0.851); "
            "color: white;"
            "outline: none;"
            "} "
            "QTableView::item:focus {"
            "outline: none;"
            "border: 1px solid rgba(255,255,255,80);"
            "}"
        )

        layout.addWidget(self.table)

        # Создаем модель для таблицы
        self.model = ReportsTableModel()
        self.table.setModel(self.model)

        # Нижняя панель с кнопками
        bottom_panel = QtWidgets.QHBoxLayout()
        bottom_panel.setSpacing(15)

        button_style = (
            "background-color: rgba(255, 255, 255, 30); "
            "border: 1px solid rgba(255,255,255,40); "
            "border-radius: 7px; "
            "color: white; "
            "font-weight: bold; "
            "font-size: 10pt; "
            "padding: 10px 20px;"
        )

        self.btn_save = QtWidgets.QPushButton("💾 Сохранить как...")
        self.btn_save.setStyleSheet(button_style)
        self.btn_save.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed
        )
        self.btn_save.clicked.connect(self.save_selected)
        bottom_panel.addWidget(self.btn_save)

        self.btn_refresh = QtWidgets.QPushButton("🔄 Обновить таблицу")
        self.btn_refresh.setStyleSheet(button_style)
        self.btn_refresh.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed
        )
        self.btn_refresh.clicked.connect(self.load_reports)
        bottom_panel.addWidget(self.btn_refresh)

        self.btn_delete = QtWidgets.QPushButton("❌ Удалить с сервера")
        self.btn_delete.setStyleSheet(button_style)
        self.btn_delete.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Expanding,
            QtWidgets.QSizePolicy.Policy.Fixed
        )
        self.btn_delete.clicked.connect(self.delete_selected)
        bottom_panel.addWidget(self.btn_delete)

        layout.addLayout(bottom_panel)
        self.setLayout(layout)

        # Загружаем данные
        self.load_reports()

    def load_reports(self):
        """Загрузить список отчетов с сервера"""
        print("[DEBUG] Загрузка списка отчетов...")

        try:
            data, error = self.api_client.get_reports_list()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Ошибка", f"Ошибка запроса: {str(e)}")
            return

        if error:
            if "404" in error or "Not Found" in error:
                self.model.update_data([])
                return
            QtWidgets.QMessageBox.critical(self, "Ошибка", error)
            return

        self.model.update_data(data if data else [])

        # Настраиваем ширину колонок
        self.table.setColumnWidth(0, 50)  # №
        self.table.setColumnWidth(1, 300)  # Имя файла
        self.table.setColumnWidth(2, 100)  # Размер
        self.table.setColumnWidth(3, 180)  # Дата

        print(f"[DEBUG] Загружено отчетов: {len(data) if data else 0}")

    def get_selected_filename(self):
        """Получить имя выбранного файла"""
        current_row = self.table.currentIndex().row()
        if current_row < 0:
            return None
        return self.model.get_filename_by_row(current_row)

    def save_selected(self):
        """Сохранить выбранный отчет"""
        filename = self.get_selected_filename()
        if not filename:
            QtWidgets.QMessageBox.information(self, "Инфо", "Выберите отчет для сохранения")
            return

        save_path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Сохранить отчет", filename, "PDF Files (*.pdf)"
        )

        if not save_path:
            return

        try:
            url = f"{self.api_client.server_url}/api/reports/download/{filename}"
            resp = requests.get(url, timeout=30)

            if resp.status_code == 200:
                with open(save_path, 'wb') as f:
                    f.write(resp.content)
                QtWidgets.QMessageBox.information(self, "Успех", f"Файл сохранен:\n{save_path}")
            else:
                QtWidgets.QMessageBox.critical(self, "Ошибка", f"HTTP {resp.status_code}")
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{str(e)}")

    def delete_selected(self):
        """Удалить выбранный отчет с сервера"""
        filename = self.get_selected_filename()
        if not filename:
            QtWidgets.QMessageBox.information(self, "Инфо", "Выберите отчет для удаления")
            return

        reply = QtWidgets.QMessageBox.question(
            self, "Подтверждение удаления",
            f"Удалить отчет с сервера?\n\n{filename}\n\n"
            f"ВНИМАНИЕ: Файл будет удален безвозвратно!",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
        )

        if reply != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        try:
            url = f"{self.api_client.server_url}/api/reports/delete/{filename}"
            resp = requests.delete(url, timeout=10)

            if resp.status_code == 200:
                QtWidgets.QMessageBox.information(self, "Успех", f"Отчет удален с сервера:\n{filename}")
                self.load_reports()
            else:
                QtWidgets.QMessageBox.critical(self, "Ошибка", f"HTTP {resp.status_code}")
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Ошибка", f"Не удалось удалить файл:\n{str(e)}")

    def closeEvent(self, event):
        """При закрытии удаляем временную папку"""
        import shutil
        try:
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        except:
            pass
        event.accept()


class ReportsTableModel(QtCore.QAbstractTableModel):
    """Модель таблицы для отображения отчетов"""

    def __init__(self):
        super().__init__()
        self.reports = []
        self.headers = ['№', 'Имя файла', 'Размер (КБ)', 'Дата создания']

    def update_data(self, reports):
        """Обновить данные в модели"""
        self.beginResetModel()
        self.reports = reports if reports else []
        self.endResetModel()

    def rowCount(self, parent=QtCore.QModelIndex()):
        return len(self.reports)

    def columnCount(self, parent=QtCore.QModelIndex()):
        return len(self.headers)

    def data(self, index, role=QtCore.Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        col = index.column()

        if role == QtCore.Qt.ItemDataRole.DisplayRole:
            report = self.reports[index.row()]

            if col == 0:
                return str(index.row() + 1)
            elif col == 1:
                return report.get('filename', '')
            elif col == 2:
                size_kb = report.get('size', 0) / 1024
                return f"{size_kb:.1f}"
            elif col == 3:
                created = report.get('created', '')
                if created:
                    created = created[:19].replace('T', ' ')
                return created

        elif role == QtCore.Qt.ItemDataRole.TextAlignmentRole:
            if col == 0 or col == 2:
                return QtCore.Qt.AlignmentFlag.AlignCenter
            return QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.AlignmentFlag.AlignVCenter

        elif role == QtCore.Qt.ItemDataRole.ForegroundRole:
            return QtGui.QColor('white')

        return None

    def headerData(self, section, orientation, role=QtCore.Qt.ItemDataRole.DisplayRole):
        if orientation == QtCore.Qt.Orientation.Horizontal and role == QtCore.Qt.ItemDataRole.DisplayRole:
            return self.headers[section]
        return None

    def get_filename_by_row(self, row):
        """Получить имя файла по номеру строки"""
        if 0 <= row < len(self.reports):
            return self.reports[row].get('filename')
        return None