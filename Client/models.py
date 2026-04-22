# client/models.py
from PyQt6.QtCore import QAbstractTableModel, Qt, QModelIndex
from PyQt6.QtGui import QColor


class DevicesTableModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.devices = []
        self.headers = ['ID', 'Имя устройства', 'IP адрес', 'Логин', 'Пароль']

    def update_data(self, devices):
        """Обновить данные в модели"""
        self.beginResetModel()
        self.devices = devices if devices else []
        self.endResetModel()
        print(f"[DEBUG] Модель обновлена, устройств: {len(self.devices)}")

    def rowCount(self, parent=QModelIndex()):
        return len(self.devices)

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        if role == Qt.ItemDataRole.DisplayRole:
            device = self.devices[index.row()]
            col = index.column()
            if col == 0:
                return str(device['id'])
            elif col == 1:
                return device['device_name']
            elif col == 2:
                return device['ip_address']
            elif col == 3:
                return device['login']
            elif col == 4:
                return '•' * 8

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignCenter

        elif role == Qt.ItemDataRole.ForegroundRole:
            return QColor('white')

        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.headers[section]
        return None

    def get_device_by_row(self, row):
        """Получить устройство по номеру строки"""
        if 0 <= row < len(self.devices):
            return self.devices[row]
        return None