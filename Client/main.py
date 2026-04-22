# client/main.py
from PyQt6 import QtWidgets, QtCore
from PyQt6.QtWidgets import QMessageBox, QFileDialog
import sys
import datetime
import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

from MainWindow import Ui_MainWindow
from models import DevicesTableModel
from api_client import APIClient


class MainApp(QtWidgets.QMainWindow, Ui_MainWindow):
    def __init__(self):
        print("[DEBUG] Начало __init__")
        super().__init__()
        self.setupUi(self)
        print("[DEBUG] setupUi() OK")

        # Создаём СИНХРОННЫЙ API-клиент
        self.api_client = APIClient()
        print("[DEBUG] APIClient создан")

        # Настройка таблицы
        self.setup_table_view()
        print("[DEBUG] setup_table_view() OK")

        # Подключаем кнопки устройств
        self.btn_add_device.clicked.connect(self.open_add_window)
        self.btn_edit_device.clicked.connect(self.open_edit_window)
        self.btn_del_device.clicked.connect(self.delete_device)
        self.btn_export.clicked.connect(self.export_to_excel)
        self.btn_import.clicked.connect(self.import_from_excel)

        print("[DEBUG] Кнопки устройств подключены")

        # Подключаем кнопки действий
        self.btn_start_audit.clicked.connect(self.start_audit)
        self.btn_get_report.clicked.connect(self.show_reports)
        print("[DEBUG] Кнопки действий подключены")

        # Подключаем кнопки расписания
        self.btn_commit_time.clicked.connect(self.save_schedule)
        self.btn_deny_time.clicked.connect(self.disable_schedule)
        print("[DEBUG] Кнопки расписания подключены")

        # Подключаем кнопки уведомлений
        self.btn_commit_notify.clicked.connect(self.save_notification_settings)
        self.btn_deny_notify.clicked.connect(self.disable_notifications)
        print("[DEBUG] Кнопки уведомлений подключены")

        # Устанавливаем значения по умолчанию для расписания
        self.setup_default_schedule()
        print("[DEBUG] setup_default_schedule() OK")

        # Окно добавления/редактирования
        self.add_window = None

        print("[DEBUG] __init__ завершён, запускаем загрузку данных...")

        # Загружаем данные с задержкой
        QtCore.QTimer.singleShot(500, self.refresh_devices)
        QtCore.QTimer.singleShot(700, self.load_schedule_settings)
        QtCore.QTimer.singleShot(900, self.load_notification_settings)

    def setup_default_schedule(self):
        """Устанавливает значения по умолчанию для полей расписания"""
        # Временной шаг по умолчанию - 5 минут
        default_time = QtCore.QTime(0, 5)
        self.timeEdit_time_step.setTime(default_time)

        # Дата и время старта = СЕЙЧАС (округляем до 5 минут вверх)
        now = QtCore.QDateTime.currentDateTime()
        minute = now.time().minute()
        remainder = minute % 5
        if remainder != 0:
            now = now.addSecs((5 - remainder) * 60)

        self.dateTimeEdit_time_start.setDateTime(now)
        print(f"[DEBUG] setup_default_schedule: время старта = {now.toString('yyyy-MM-dd hh:mm:ss')}")

    def setup_table_view(self):
        """Настройка таблицы устройств"""
        self.model = DevicesTableModel()
        self.tableView_contr_device.setModel(self.model)
        self.tableView_contr_device.horizontalHeader().setStretchLastSection(True)
        self.tableView_contr_device.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.tableView_contr_device.setSelectionMode(
            QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.tableView_contr_device.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)

    def refresh_devices(self):
        """Обновить список устройств с сервера"""
        print("[DEBUG] refresh_devices() вызван")
        try:
            data, error = self.api_client.get_devices()
            if error:
                print(f"[ERROR] get_devices: {error}")
                QtWidgets.QMessageBox.critical(self, "Ошибка загрузки", error)
                return

            print(f"[DEBUG] Получено устройств: {len(data)}")
            self.model.update_data(data)
            self.tableView_contr_device.viewport().update()
            self.tableView_contr_device.resizeColumnsToContents()

        except Exception as e:
            print(f"[ERROR] Ошибка в refresh_devices: {e}")
            QtWidgets.QMessageBox.critical(self, "Ошибка", str(e))

    def load_schedule_settings(self):
        """Загрузить настройки расписания с сервера (кроме даты старта)"""
        print("[DEBUG] load_schedule_settings() вызван")
        try:
            data, error = self.api_client.get_schedule()
            if error:
                print(f"[ERROR] get_schedule: {error}")
                return

            # Если данных нет — оставляем значения по умолчанию
            if not data:
                print("[DEBUG] Настроек расписания в БД нет, оставляем по умолчанию")
                return

            # Загружаем временной шаг из БД
            minutes = data.get('time_step_minutes', 5)
            time = QtCore.QTime(0, minutes % 60, minutes // 60)
            self.timeEdit_time_step.setTime(time)

            # ВАЖНО: НЕ загружаем start_datetime из БД!
            # Оставляем текущее время, которое уже установлено в setup_default_schedule()

            # Загружаем статус (вкл/выкл)
            is_enabled = data.get('is_enabled', False)
            self.rbtn_timetable.setChecked(is_enabled)

            print(f"[DEBUG] Расписание загружено из БД: шаг={minutes}мин, активно={is_enabled}")
            print(
                f"[DEBUG] Дата старта оставлена текущая: {self.dateTimeEdit_time_start.dateTime().toString('yyyy-MM-dd hh:mm:ss')}")

        except Exception as e:
            print(f"[ERROR] Ошибка в load_schedule_settings: {e}")

    def export_to_excel(self):
        """Экспорт устройств в Excel файл (с реальными паролями)"""
        # Запрашиваем устройства с сервера (с паролями)
        print("[DEBUG] Запрос устройств для экспорта...")
        devices, error = self.api_client.get_devices_for_export()

        if error:
            QMessageBox.critical(self, "Ошибка", f"Не удалось получить устройства:\n{error}")
            return

        if not devices:
            QMessageBox.information(self, "Инфо", "Нет устройств для экспорта")
            return

        # Выбираем путь для сохранения
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить Excel файл",
            f"устройства_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            "Excel Files (*.xlsx)"
        )

        if not file_path:
            return

        try:
            # Создаем workbook
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Устройства"

            # Заголовки
            headers = ['ID', 'Имя устройства', 'IP адрес', 'Логин', 'Пароль']
            header_fill = PatternFill(start_color="1a237e", end_color="1a237e", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True)

            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col, value=header)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center')

            # Данные
            for row, device in enumerate(devices, 2):
                ws.cell(row=row, column=1, value=device['id'])
                ws.cell(row=row, column=2, value=device['device_name'])
                ws.cell(row=row, column=3, value=device['ip_address'])
                ws.cell(row=row, column=4, value=device['login'])
                ws.cell(row=row, column=5, value=device['password'])

            # Автоширина колонок
            for col in range(1, 6):
                ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 20

            wb.save(file_path)

            QMessageBox.information(
                self, "Успех",
                f"Экспортировано {len(devices)} устройств в файл:\n{file_path}\n\n"
                f"⚠️ ВНИМАНИЕ: Файл содержит реальные пароли!\n"
                f"Храните его в безопасном месте."
            )
            print(f"[DEBUG] Экспортировано {len(devices)} устройств в {file_path}")

        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при экспорте:\n{str(e)}")
            print(f"[ERROR] Ошибка экспорта: {e}")
            import traceback
            traceback.print_exc()

    def import_from_excel(self):
        """Импорт устройств из Excel файла (с полной заменой)"""
        # Выбираем файл
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите Excel файл",
            "",
            "Excel Files (*.xlsx *.xls)"
        )

        if not file_path:
            return

        try:
            # Читаем Excel
            wb = openpyxl.load_workbook(file_path)
            ws = wb.active

            devices_to_import = []
            errors = []

            # Пропускаем заголовок (первая строка)
            for row in range(2, ws.max_row + 1):
                device_name = ws.cell(row=row, column=2).value
                ip_address = ws.cell(row=row, column=3).value
                login = ws.cell(row=row, column=4).value
                password = ws.cell(row=row, column=5).value

                # Проверяем обязательные поля
                if not all([device_name, ip_address, login, password]):
                    errors.append(f"Строка {row}: пропущены обязательные поля")
                    continue

                # Валидация IP
                if not self._validate_ip(str(ip_address)):
                    errors.append(f"Строка {row}: некорректный IP адрес '{ip_address}'")
                    continue

                devices_to_import.append({
                    'device_name': str(device_name).strip(),
                    'ip_address': str(ip_address).strip(),
                    'login': str(login).strip(),
                    'password': str(password).strip()
                })

            if errors:
                error_msg = "Обнаружены ошибки:\n" + "\n".join(errors[:10])
                if len(errors) > 10:
                    error_msg += f"\n... и еще {len(errors) - 10} ошибок"

                reply = QMessageBox.question(
                    self, "Ошибки в файле",
                    f"{error_msg}\n\nПродолжить импорт корректных записей?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.No:
                    return

            if not devices_to_import:
                QMessageBox.warning(self, "Предупреждение", "Нет корректных записей для импорта")
                return

            # Подтверждение замены
            reply = QMessageBox.question(
                self, "Подтверждение импорта",
                f"Будет импортировано {len(devices_to_import)} устройств.\n\n"
                f"ВНИМАНИЕ: Все существующие устройства будут УДАЛЕНЫ!\n"
                f"История аудитов также будет удалена!\n\n"
                f"Продолжить?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if reply != QMessageBox.StandardButton.Yes:
                return

            # Отправляем на сервер через API
            print(f"[DEBUG] Массовый импорт {len(devices_to_import)} устройств...")

            data, error = self.api_client.import_devices_batch(devices_to_import)

            if error:
                QMessageBox.critical(self, "Ошибка", f"Ошибка импорта: {error}")
                return

            # Обновляем таблицу
            self.refresh_devices()

            imported = data.get('imported', 0)
            server_errors = data.get('errors', [])

            msg = f"Импорт завершен!\n\n"
            msg += f"✅ Успешно импортировано: {imported}\n"
            if server_errors:
                msg += f"❌ Ошибок на сервере: {len(server_errors)}\n"
            if errors:
                msg += f"⚠️ Пропущено строк с ошибками: {len(errors)}"

            QMessageBox.information(self, "Результат импорта", msg)
            print(f"[DEBUG] Импорт завершен: импортировано={imported}")

        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при импорте:\n{str(e)}")
            print(f"[ERROR] Ошибка импорта: {e}")
            import traceback
            traceback.print_exc()

    def _validate_ip(self, ip):
        """Валидация IP адреса"""
        parts = ip.split('.')
        if len(parts) != 4:
            return False
        for part in parts:
            if not part.isdigit():
                return False
            num = int(part)
            if num < 0 or num > 255:
                return False
        return True

    # ========== УПРАВЛЕНИЕ УСТРОЙСТВАМИ ==========

    def open_add_window(self):
        """Открыть окно добавления устройства"""
        if not self.add_window:
            self.add_window = AddDeviceWindow(self.api_client, self)
        self.add_window.set_mode('add')

        if self.add_window.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            print("[DEBUG] Устройство добавлено, обновляем таблицу")
            self.refresh_devices()

    def open_edit_window(self):
        """Открыть окно редактирования устройства"""
        current_index = self.tableView_contr_device.currentIndex()
        if not current_index.isValid():
            QtWidgets.QMessageBox.information(self, "Инфо", "Выберите устройство для редактирования")
            return

        device = self.model.get_device_by_row(current_index.row())
        if not device:
            return

        if not self.add_window:
            self.add_window = AddDeviceWindow(self.api_client, self)

        self.add_window.set_mode('edit', device)

        if self.add_window.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            print("[DEBUG] Устройство отредактировано, обновляем таблицу")
            self.refresh_devices()

    def delete_device(self):
        """Удалить выбранное устройство"""
        current_index = self.tableView_contr_device.currentIndex()
        if not current_index.isValid():
            QtWidgets.QMessageBox.information(self, "Инфо", "Выберите устройство для удаления")
            return

        device = self.model.get_device_by_row(current_index.row())
        if not device:
            return

        reply = QtWidgets.QMessageBox.question(
            self, 'Подтверждение',
            f'Удалить устройство "{device["device_name"]}"?\n\n'
            f'ВНИМАНИЕ: Все результаты аудита для этого устройства будут удалены!',
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
        )

        if reply == QtWidgets.QMessageBox.StandardButton.Yes:
            print(f"[DEBUG] Удаление устройства {device['id']}...")
            data, error = self.api_client.delete_device(device['id'])

            if error:
                QtWidgets.QMessageBox.critical(self, "Ошибка", error)
            else:
                QtWidgets.QMessageBox.information(self, "Успех", data.get('message', 'Устройство удалено'))
                self.refresh_devices()

    # ========== АУДИТ ==========

    def start_audit(self):
        """Запустить аудит"""
        print("[DEBUG] Запуск аудита...")
        QtWidgets.QApplication.processEvents()

        data, error = self.api_client.start_audit()

        if error:
            QtWidgets.QMessageBox.critical(self, "Ошибка", error)
        else:
            status = data.get('status')
            if status == 'started':
                msg = data.get('message', 'Аудит запущен')
                QtWidgets.QMessageBox.information(self, "Аудит", msg)
            elif status == 'already_running':
                QtWidgets.QMessageBox.information(self, "Аудит", "Аудит уже выполняется")
            elif status == 'no_devices':
                QtWidgets.QMessageBox.information(self, "Аудит", "Нет устройств для аудита")
            else:
                QtWidgets.QMessageBox.information(self, "Аудит", str(data))

    # ========== ОТЧЕТЫ ==========

    def show_reports(self):
        """Показать окно со списком отчетов"""
        print("[DEBUG] Открытие архива отчетов...")
        try:
            from reports_dialog import ReportsDialog
            dialog = ReportsDialog(self.api_client, self)
            dialog.exec()
        except Exception as e:
            print(f"[ERROR] Ошибка открытия окна отчетов: {e}")
            QtWidgets.QMessageBox.critical(self, "Ошибка", f"Не удалось открыть архив отчетов:\n{str(e)}")

    # ========== РАСПИСАНИЕ ==========

    def save_schedule(self):
        """Сохранить настройки расписания"""
        time_step = self.timeEdit_time_step.time()
        minutes = time_step.hour() * 60 + time_step.minute()
        if minutes == 0:
            minutes = 5

        start_dt = self.dateTimeEdit_time_start.dateTime()
        start_str = start_dt.toString("yyyy-MM-dd hh:mm:ss")

        schedule_data = {
            'time_step_minutes': minutes,
            'start_datetime': start_str,
            'is_enabled': True
        }

        print("[DEBUG] Сохранение расписания...")
        QtWidgets.QApplication.processEvents()

        data, error = self.api_client.save_schedule(schedule_data)

        if error:
            QtWidgets.QMessageBox.critical(self, "Ошибка", error)
        else:
            if data.get('success'):
                self.rbtn_timetable.setChecked(True)
                QtWidgets.QMessageBox.information(self, "Расписание", data.get('message', 'Расписание сохранено'))

    def disable_schedule(self):
        """Отключить расписание"""
        reply = QtWidgets.QMessageBox.question(
            self, 'Отключение расписания',
            'Вы действительно хотите отключить расписание?',
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
        )

        if reply == QtWidgets.QMessageBox.StandardButton.Yes:
            print("[DEBUG] Отключение расписания...")
            QtWidgets.QApplication.processEvents()

            data, error = self.api_client.update_schedule_status(False)

            if error:
                QtWidgets.QMessageBox.critical(self, "Ошибка", error)
            else:
                if data.get('success'):
                    self.rbtn_timetable.setChecked(False)
                    QtWidgets.QMessageBox.information(self, "Расписание", "Расписание отключено")

    # ========== УВЕДОМЛЕНИЯ ==========

    def load_notification_settings(self):
        """Загрузить настройки уведомлений с сервера"""
        print("[DEBUG] load_notification_settings() вызван")
        try:
            data, error = self.api_client.get_notification_settings()
            if error:
                print(f"[ERROR] get_notification_settings: {error}")
                return

            if data:
                # email в поле Email
                self.lineEdit_email.setText(data.get('email', ''))
                # пароль НЕ показываем
                self.lineEdit_app_password.setText('')
                self.lineEdit_app_password.setPlaceholderText("Введите пароль приложения")

                self.rbtn_notify.setChecked(data.get('is_enabled', False))
                print(
                    f"[DEBUG] Уведомления загружены: email={data.get('email')}, активно={data.get('is_enabled', False)}")
        except Exception as e:
            print(f"[ERROR] Ошибка в load_notification_settings: {e}")

    def save_notification_settings(self):
        """Сохранить настройки уведомлений"""
        email = self.lineEdit_email.text().strip()
        app_password = self.lineEdit_app_password.text().strip()

        if not email:
            QtWidgets.QMessageBox.warning(self, "Ошибка", "Укажите email для уведомлений")
            return

        if not app_password:
            QtWidgets.QMessageBox.warning(self, "Ошибка", "Укажите пароль приложения Яндекса")
            return

        settings = {
            'email': email,
            'email_password': app_password,
            'is_enabled': True
        }

        print("[DEBUG] Сохранение настроек уведомлений...")
        QtWidgets.QApplication.processEvents()

        data, error = self.api_client.save_notification_settings(settings)

        if error:
            QtWidgets.QMessageBox.critical(self, "Ошибка", error)
        else:
            if data.get('success'):
                self.rbtn_notify.setChecked(True)
                QtWidgets.QMessageBox.information(self, "Уведомления",
                                                  "Настройки сохранены!\n\n"
                                                  "Проверьте почту — должно прийти тестовое письмо.")
            else:
                QtWidgets.QMessageBox.critical(self, "Ошибка", data.get('error', 'Неизвестная ошибка'))

    def disable_notifications(self):
        """Отключить уведомления"""
        reply = QtWidgets.QMessageBox.question(
            self, 'Отключение уведомлений',
            'Вы действительно хотите отключить уведомления?',
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No
        )

        if reply == QtWidgets.QMessageBox.StandardButton.Yes:
            print("[DEBUG] Отключение уведомлений...")
            QtWidgets.QApplication.processEvents()

            data, error = self.api_client.update_notification_status(False)

            if error:
                QtWidgets.QMessageBox.critical(self, "Ошибка", error)
            else:
                if data.get('success'):
                    self.rbtn_notify.setChecked(False)
                    QtWidgets.QMessageBox.information(self, "Уведомления", "Уведомления отключены")

    def closeEvent(self, event):
        """При закрытии программы"""
        event.accept()


class AddDeviceWindow(QtWidgets.QDialog):
    """Окно добавления/редактирования устройства"""

    def __init__(self, api_client, parent=None):
        super().__init__(parent)
        self.api_client = api_client
        self.mode = 'add'
        self.device_id = None

        self.setWindowTitle("Добавление устройства")
        self.setFixedSize(300, 300)

        # Стили
        gradient_bg = (
            "background-color: qlineargradient(spread:pad, x1:1, y1:1, x2:0, y2:0, "
            "stop:0 rgba(81, 0, 135, 255), stop:0.427447 rgba(41, 61, 132, 235), "
            "stop:1 rgba(155, 79, 165, 255));"
        )
        self.setStyleSheet(f"{gradient_bg} color: white; font-weight: bold; font-size: 10pt;")

        widget_style = (
            "background-color: rgba(255, 255, 255, 30); "
            "border: 1px solid rgba(255,255,255,40); "
            "border-radius: 5px; color: white; padding: 5px;"
        )

        layout = QtWidgets.QVBoxLayout()

        # Имя устройства
        layout.addWidget(QtWidgets.QLabel("Имя устройства"))
        self.edit_name = QtWidgets.QLineEdit()
        self.edit_name.setStyleSheet(widget_style)
        layout.addWidget(self.edit_name)

        # IP адрес
        layout.addWidget(QtWidgets.QLabel("IP адрес"))
        self.edit_ip = QtWidgets.QLineEdit()
        self.edit_ip.setStyleSheet(widget_style)
        layout.addWidget(self.edit_ip)

        # Логин
        layout.addWidget(QtWidgets.QLabel("Логин"))
        self.edit_login = QtWidgets.QLineEdit()
        self.edit_login.setStyleSheet(widget_style)
        layout.addWidget(self.edit_login)

        # Пароль
        layout.addWidget(QtWidgets.QLabel("Пароль"))
        self.edit_password = QtWidgets.QLineEdit()
        self.edit_password.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self.edit_password.setStyleSheet(widget_style)
        layout.addWidget(self.edit_password)

        # Кнопки
        btn_layout = QtWidgets.QHBoxLayout()

        self.btn_save = QtWidgets.QPushButton("Сохранить")
        self.btn_save.setStyleSheet(widget_style)
        self.btn_save.clicked.connect(self.save_device)
        btn_layout.addWidget(self.btn_save)

        btn_cancel = QtWidgets.QPushButton("Отмена")
        btn_cancel.setStyleSheet(widget_style)
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def set_mode(self, mode, device=None):
        """Установить режим работы окна"""
        self.mode = mode
        if mode == 'edit' and device:
            self.setWindowTitle("Редактирование устройства")
            self.device_id = device['id']
            self.edit_name.setText(device['device_name'])
            self.edit_ip.setText(device['ip_address'])
            self.edit_login.setText(device['login'])
            self.edit_password.setText("")
            self.edit_password.setPlaceholderText("Введите новый пароль")
        else:
            self.setWindowTitle("Добавление устройства")
            self.device_id = None
            self.clear_fields()

    def clear_fields(self):
        """Очистить поля ввода"""
        self.edit_name.clear()
        self.edit_ip.clear()
        self.edit_login.clear()
        self.edit_password.clear()
        self.edit_password.setPlaceholderText("")

    def save_device(self):
        """Сохранить устройство"""
        name = self.edit_name.text().strip()
        ip = self.edit_ip.text().strip()
        login = self.edit_login.text().strip()
        password = self.edit_password.text().strip()

        if not all([name, ip, login]):
            QtWidgets.QMessageBox.warning(self, "Ошибка", "Заполните все поля!")
            return

        if self.mode == 'edit' and not password:
            QtWidgets.QMessageBox.warning(self, "Ошибка", "При редактировании пароль обязателен!")
            return

        if not self.validate_ip(ip):
            QtWidgets.QMessageBox.warning(self, "Ошибка", "Введите корректный IP адрес!")
            return

        device_data = {
            'device_name': name,
            'ip_address': ip,
            'login': login,
            'password': password
        }

        self.btn_save.setEnabled(False)
        self.btn_save.setText("Сохранение...")
        QtWidgets.QApplication.processEvents()

        if self.mode == 'add':
            data, error = self.api_client.add_device(device_data)
        else:
            data, error = self.api_client.update_device(self.device_id, device_data)

        self.btn_save.setEnabled(True)
        self.btn_save.setText("Сохранить")

        if error:
            QtWidgets.QMessageBox.critical(self, "Ошибка", error)
        else:
            if data.get('success'):
                self.accept()
            else:
                QtWidgets.QMessageBox.critical(self, "Ошибка", data.get('error', 'Неизвестная ошибка'))

    def validate_ip(self, ip):
        """Простая валидация IP адреса"""
        parts = ip.split('.')
        if len(parts) != 4:
            return False
        for part in parts:
            if not part.isdigit():
                return False
            num = int(part)
            if num < 0 or num > 255:
                return False
        return True

    def closeEvent(self, event):
        """При закрытии окна"""
        self.clear_fields()
        event.accept()


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = MainApp()
    window.show()
    sys.exit(app.exec())