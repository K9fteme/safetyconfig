# client/MainWindow.py
from PyQt6 import QtCore, QtGui, QtWidgets


class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        MainWindow.setObjectName("MainWindow")
        MainWindow.resize(911, 491)
        MainWindow.setFixedSize(911, 491)

        # Основные стили
        gradient_bg = "background-color: qlineargradient(spread:pad, x1:1, y1:1, x2:0, y2:0, " \
                      "stop:0 rgba(81, 0, 135, 255), stop:0.427447 rgba(41, 61, 132, 235), " \
                      "stop:1 rgba(155, 79, 165, 255));"

        widget_style = "background-color: rgba(255, 255, 255, 30); border: 1px solid rgba(255,255,255,40); border-radius: 7px;"
        widget_style_for_btn = "background-color: rgba(255, 255, 255, 30); border: 1px solid rgba(255,255,255,40); border-radius: 7px; font-size: 10pt; font-weight: bold;"
        text_style = "color: white; font-weight: bold; font-size: 10pt; border: none;"

        MainWindow.setStyleSheet(f"{gradient_bg} color: white; font-weight: bold; font-size: 14pt; border: none;")

        # Расписание
        self.groupBox_timetable = self.create_groupBox(MainWindow, 570, 20, 321, 161, "Расписание")

        self.label_time_step = self.create_label(self.groupBox_timetable, 10, 40, 231, 21, "Укажите временной шаг")
        self.timeEdit_time_step = self.create_timeEdit(self.groupBox_timetable, 250, 40, 61, 22)

        self.label_time_start = self.create_label(self.groupBox_timetable, 10, 80, 161, 21, "Дата старта")
        self.dateTimeEdit_time_start = self.create_dateTimeEdit(self.groupBox_timetable, 180, 80, 131, 22)

        self.btn_commit_time = self.create_button(self.groupBox_timetable, 10, 120, 151, 31, "Применить")
        self.btn_deny_time = self.create_button(self.groupBox_timetable, 180, 120, 131, 31, "Отключить")

        # Радиобаттон как ИНДИКАТОР
        self.rbtn_timetable = self.create_indicator_radio(self.groupBox_timetable, 130, 0, 16, 17)

        # Таблица устройств
        self.tableView_contr_device = QtWidgets.QTableView(MainWindow)
        self.tableView_contr_device.setGeometry(20, 60, 521, 311)

        # Устанавливаем шрифт 10pt для таблицы
        table_font = QtGui.QFont()
        table_font.setPointSize(10)
        table_font.setBold(True)
        self.tableView_contr_device.setFont(table_font)

        self.tableView_contr_device.horizontalHeader().setStyleSheet(
            "QHeaderView::section {background-color: rgba(109, 68, 116, 0.851); color: white; border: 1px solid rgba(255,255,255,80); font-size: 10pt; font-weight: bold;}")
        self.tableView_contr_device.verticalHeader().setStyleSheet(
            "QHeaderView::section {background-color: rgba(109, 68, 116, 0.851); color: white; font-size: 10pt; font-weight: bold;}")
        self.tableView_contr_device.setStyleSheet(
            "QTableView {background-color: rgba(255, 255, 255, 30); border: 1px solid rgba(255,255,255,80); border-radius: 10px; color: white; font-size: 10pt; font-weight: bold;} "
            "QTableView::item {background-color: rgba(255, 255, 255, 10); "
            "border: 1px solid rgba(255,255,255,80); "
            "color: white; "
            "font-size: 10pt; "
            "font-weight: bold;} "
            "QTableView::item:selected {background-color: rgba(109, 68, 116, 0.851); color: white;}"
            "QTableView::item:focus {outline: none;border: 1px solid rgba(255,255,255,80);}")

        # Уведомления
        self.groupBox_notify = self.create_groupBox(MainWindow, 570, 210, 321, 161, "Уведомления")

        self.label_email = self.create_label(self.groupBox_notify, 10, 40, 81, 21, "Email")
        self.lineEdit_email = self.create_lineEdit(self.groupBox_notify, 100, 40, 211, 20)

        self.label_app_password = self.create_label(self.groupBox_notify, 10, 80, 81, 21, "Пароль")
        self.lineEdit_app_password = self.create_lineEdit(self.groupBox_notify, 100, 80, 211, 20)
        self.lineEdit_app_password.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)  # Скрываем пароль точками

        self.btn_commit_notify = self.create_button(self.groupBox_notify, 10, 120, 141, 31, "Применить")
        self.btn_deny_notify = self.create_button(self.groupBox_notify, 170, 120, 141, 31, "Отключить")

        # Радиобаттон как ИНДИКАТОР
        self.rbtn_notify = self.create_indicator_radio(self.groupBox_notify, 150, 0, 16, 17)

        # Заголовок
        self.label_contr_device = QtWidgets.QLabel("Контролируемые устройства", MainWindow)
        self.label_contr_device.setGeometry(20, 20, 521, 31)
        self.label_contr_device.setStyleSheet(widget_style)
        self.label_contr_device.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)

        # Кнопки управления
        self.btn_add_device = self.create_button(MainWindow, 20, 390, 161, 31, "➕ Добавить", widget_style_for_btn)
        self.btn_edit_device = self.create_button(MainWindow, 200, 390, 161, 31, "🖊️️ Редактировать", widget_style_for_btn)
        self.btn_del_device = self.create_button(MainWindow, 380, 390, 161, 31, "❌ Удалить", widget_style_for_btn)

        self.btn_export = self.create_button(MainWindow, 20, 440, 251, 31, "📤 Экспорт в Excel", widget_style_for_btn)
        self.btn_import = self.create_button(MainWindow, 290, 440, 251, 31, "📥 Импорт из Excel", widget_style_for_btn)

        # Кнопки действий
        self.btn_start_audit = self.create_button(MainWindow, 570, 390, 321, 31, "🔍 Запустить аудит", widget_style_for_btn)
        self.btn_get_report = self.create_button(MainWindow, 570, 440, 321, 31, "📁 Архив отчетов", widget_style_for_btn)

        self.retranslateUi(MainWindow)
        QtCore.QMetaObject.connectSlotsByName(MainWindow)

    # Вспомогательные методы для создания элементов
    def create_groupBox(self, parent, x, y, w, h, title):
        group = QtWidgets.QGroupBox(title, parent)
        group.setGeometry(x, y, w, h)
        group.setStyleSheet(
            "background-color: rgba(255, 255, 255, 30); border: 1px solid rgba(255,255,255,40); border-radius: 7px;")
        return group

    def create_label(self, parent, x, y, w, h, text):
        label = QtWidgets.QLabel(text, parent)
        label.setGeometry(x, y, w, h)
        label.setStyleSheet("color: white; font-weight: bold; font-size: 10pt; border: none;")
        label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        return label

    def create_button(self, parent, x, y, w, h, text, style=None):
        btn = QtWidgets.QPushButton(text, parent)
        btn.setGeometry(x, y, w, h)
        btn.setStyleSheet(style or "color: white; font-weight: bold; font-size: 10pt; border: none;")
        return btn

    def create_lineEdit(self, parent, x, y, w, h):
        edit = QtWidgets.QLineEdit(parent)
        edit.setGeometry(x, y, w, h)
        edit.setStyleSheet("color: white; font-weight: bold; font-size: 10pt; border: none;")
        edit.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        return edit

    def create_timeEdit(self, parent, x, y, w, h):
        edit = QtWidgets.QTimeEdit(parent)
        edit.setGeometry(x, y, w, h)
        edit.setStyleSheet("color: white; font-weight: bold; font-size: 10pt; border: none;")
        return edit

    def create_dateTimeEdit(self, parent, x, y, w, h):
        edit = QtWidgets.QDateTimeEdit(parent)
        edit.setGeometry(x, y, w, h)
        edit.setStyleSheet("color: white; font-weight: bold; font-size: 10pt; border: none;")
        return edit

    def create_indicator_radio(self, parent, x, y, w, h):
        """Создает радиобаттон, который работает ТОЛЬКО как индикатор"""
        radio = QtWidgets.QRadioButton(parent)
        radio.setGeometry(x, y, w, h)
        radio.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        return radio

    def retranslateUi(self, MainWindow):
        _translate = QtCore.QCoreApplication.translate
        MainWindow.setWindowTitle(_translate("MainWindow", "SafetyConfig"))