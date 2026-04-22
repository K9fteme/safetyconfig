# server/database.py
import pyodbc
from PyQt6.QtCore import QObject, pyqtSignal


class DatabaseManager(QObject):
    # Сигналы для обновления UI
    data_changed = pyqtSignal()
    error_occurred = pyqtSignal(str)

    def __init__(self, server=r'DESKTOP-2MSM82E\SQLEXPRESS', database='DeviceAudit'):
        super().__init__()
        self.server = server
        self.database = database

    def get_connection_string(self, database=None):
        """Строит строку подключения"""
        if database is None:
            database = self.database

        return (
            f'DRIVER={{ODBC Driver 18 for SQL Server}};'
            f'SERVER={self.server};'
            f'DATABASE={database};'
            f'Trusted_Connection=yes;'
            f'Connection Timeout=30;'
            f'Encrypt=no;'
        )

    def create_database_if_not_exists(self):
        """Создает базу данных и таблицы, если их нет"""
        try:
            # Подключаемся к master для создания БД
            master_conn_str = self.get_connection_string('master')

            with pyodbc.connect(master_conn_str) as conn:
                conn.autocommit = True
                cursor = conn.cursor()

                # Проверяем существование БД
                cursor.execute(f"SELECT COUNT(*) FROM sys.databases WHERE name = '{self.database}'")
                if cursor.fetchone()[0] == 0:
                    cursor.execute(f"CREATE DATABASE {self.database}")
                    print(f"[DB] База данных '{self.database}' создана")

            # Создаем таблицы в нашей БД
            devices_conn_str = self.get_connection_string()

            with pyodbc.connect(devices_conn_str) as conn:
                cursor = conn.cursor()

                # Таблица устройств
                cursor.execute("""
                    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Devices' AND xtype='U')
                    CREATE TABLE Devices (
                        id INT IDENTITY(1,1) PRIMARY KEY,
                        device_name NVARCHAR(100) NOT NULL,
                        ip_address NVARCHAR(45) NOT NULL,
                        login NVARCHAR(100) NOT NULL,
                        password NVARCHAR(255) NOT NULL,
                        created_at DATETIME DEFAULT GETDATE()
                    )
                """)

                # Таблица результатов аудита
                cursor.execute("""
                    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='AuditResults' AND xtype='U')
                    CREATE TABLE AuditResults (
                        id INT IDENTITY(1,1) PRIMARY KEY,
                        device_id INT NOT NULL,
                        audit_date DATETIME DEFAULT GETDATE(),
                        check_name NVARCHAR(100) NOT NULL,
                        check_description NVARCHAR(500),
                        status NVARCHAR(50) NOT NULL,
                        recommendation NVARCHAR(MAX),
                        FOREIGN KEY (device_id) REFERENCES Devices(id) ON DELETE CASCADE
                    )
                """)

                # Таблица настроек расписания
                cursor.execute("""
                    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='ScheduleSettings' AND xtype='U')
                    CREATE TABLE ScheduleSettings (
                        id INT IDENTITY(1,1) PRIMARY KEY,
                        time_step_minutes INT NOT NULL,
                        start_datetime DATETIME NOT NULL,
                        is_enabled BIT DEFAULT 0,
                        updated_at DATETIME DEFAULT GETDATE()
                    )
                """)

                # Таблица настроек уведомлений
                cursor.execute("""
                    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='NotificationSettings' AND xtype='U')
                    CREATE TABLE NotificationSettings (
                        id INT IDENTITY(1,1) PRIMARY KEY,
                        notification_email NVARCHAR(255),
                        email_password NVARCHAR(255),
                        is_enabled BIT DEFAULT 0,
                        updated_at DATETIME DEFAULT GETDATE()
                    )
                """)

                # Индексы
                cursor.execute("""
                    IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name='IX_AuditResults_DeviceId')
                    CREATE INDEX IX_AuditResults_DeviceId ON AuditResults(device_id)
                """)

                cursor.execute("""
                    IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name='IX_AuditResults_AuditDate')
                    CREATE INDEX IX_AuditResults_AuditDate ON AuditResults(audit_date)
                """)

                conn.commit()

            print(f"[DB] База данных готова к работе")
            return True, "База данных готова к работе"

        except Exception as e:
            error_msg = f"Ошибка при создании БД: {str(e)}"
            print(f"[DB] {error_msg}")
            self.error_occurred.emit(error_msg)
            return False, error_msg

    # ========== УСТРОЙСТВА ==========

    def get_all_devices(self):
        """Получить все устройства"""
        try:
            query = "SELECT id, device_name, ip_address, login, password FROM Devices ORDER BY device_name"
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query)

                columns = [column[0] for column in cursor.description]
                devices = []
                for row in cursor.fetchall():
                    devices.append(dict(zip(columns, row)))
                return devices, None
        except Exception as e:
            return None, str(e)

    def add_device(self, device_name, ip_address, login, password):
        """Добавить устройство"""
        try:
            query = """
                INSERT INTO Devices (device_name, ip_address, login, password) 
                VALUES (?, ?, ?, ?)
            """
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, (device_name, ip_address, login, password))
                conn.commit()
                self.data_changed.emit()
                return True, "Устройство добавлено"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    def update_device(self, device_id, device_name, ip_address, login, password):
        """Обновить устройство"""
        try:
            query = """
                UPDATE Devices 
                SET device_name=?, ip_address=?, login=?, password=?
                WHERE id=?
            """
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, (device_name, ip_address, login, password, device_id))
                conn.commit()
                self.data_changed.emit()
                return True, "Устройство обновлено"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    def delete_device(self, device_id):
        """Удалить устройство (каскадно удалятся и все его результаты аудита)"""
        try:
            query = "DELETE FROM Devices WHERE id=?"
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, (device_id,))
                conn.commit()
                self.data_changed.emit()
                return True, "Устройство удалено"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    # ========== РЕЗУЛЬТАТЫ АУДИТА ==========

    def save_audit_results(self, device_id, results):
        """
        Сохранить результаты аудита для устройства

        Args:
            device_id: ID устройства
            results: список словарей с результатами
        """
        try:
            query = """
                INSERT INTO AuditResults (device_id, check_name, check_description, status, recommendation)
                VALUES (?, ?, ?, ?, ?)
            """

            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()

                for result in results:
                    # Проверяем тип result (может быть объект или словарь)
                    if hasattr(result, 'name'):
                        name = result.name
                        description = result.description
                        status = result.status
                        recommendation = result.recommendation
                    else:
                        name = result.get('name', 'Unknown')
                        description = result.get('description', '')
                        status = result.get('status', 'ОШИБКА')
                        recommendation = result.get('recommendation', '')

                    cursor.execute(query, (device_id, name, description, status, recommendation))

                conn.commit()
                return True, f"Сохранено {len(results)} результатов"

        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    def get_device_audit_history(self, device_id, limit=10):
        """Получить историю аудита для устройства"""
        try:
            query = """
                SELECT 
                    id,
                    audit_date,
                    check_name,
                    check_description,
                    status,
                    recommendation
                FROM AuditResults 
                WHERE device_id = ?
                ORDER BY audit_date DESC, id
            """

            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, (device_id,))

                columns = [column[0] for column in cursor.description]
                results = []
                for row in cursor.fetchall()[:limit]:
                    results.append(dict(zip(columns, row)))
                return results, None

        except Exception as e:
            return None, str(e)

    def get_last_audit_for_device(self, device_id):
        """Получить последний аудит для устройства"""
        try:
            query = """
                SELECT TOP 1
                    audit_date,
                    check_name,
                    status,
                    recommendation
                FROM AuditResults 
                WHERE device_id = ?
                ORDER BY audit_date DESC
            """

            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, (device_id,))

                columns = [column[0] for column in cursor.description]
                rows = cursor.fetchall()
                if rows:
                    return dict(zip(columns, rows[0])), None
                return None, "Нет данных аудита"

        except Exception as e:
            return None, str(e)

    def get_audit_statistics(self, device_id=None):
        """Получить статистику аудита (для одного устройства или общую)"""
        try:
            if device_id:
                query = """
                    SELECT 
                        status,
                        COUNT(*) as count
                    FROM AuditResults 
                    WHERE device_id = ?
                    GROUP BY status
                """
                params = (device_id,)
            else:
                query = """
                    SELECT 
                        status,
                        COUNT(*) as count
                    FROM AuditResults 
                    GROUP BY status
                """
                params = ()

            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)

                stats = {
                    'УСПЕШНО': 0,
                    'НЕУДАЧА': 0,
                    'ПРЕДУПРЕЖДЕНИЕ': 0,
                    'ОШИБКА': 0
                }

                for row in cursor.fetchall():
                    stats[row[0]] = row[1]

                total = sum(stats.values())
                if total > 0:
                    stats['total'] = total
                    stats['score'] = (stats['УСПЕШНО'] * 2 + stats['ПРЕДУПРЕЖДЕНИЕ']) / (total * 2) * 100
                else:
                    stats['total'] = 0
                    stats['score'] = 0

                return stats, None

        except Exception as e:
            return None, str(e)

    def generate_report_data(self, device_id=None, limit=None):
        """Сгенерировать данные для отчета (без ограничения по умолчанию)"""
        try:
            if device_id:
                query = """
                    SELECT 
                        d.device_name,
                        d.ip_address,
                        ar.audit_date,
                        ar.check_name,
                        ar.check_description,
                        ar.status,
                        ar.recommendation
                    FROM AuditResults ar
                    JOIN Devices d ON ar.device_id = d.id
                    WHERE ar.device_id = ?
                    ORDER BY ar.audit_date DESC, ar.id
                """
                params = (device_id,)
            else:
                query = """
                    SELECT 
                        d.device_name,
                        d.ip_address,
                        ar.audit_date,
                        ar.check_name,
                        ar.check_description,
                        ar.status,
                        ar.recommendation
                    FROM AuditResults ar
                    JOIN Devices d ON ar.device_id = d.id
                    ORDER BY ar.audit_date DESC, ar.id
                """
                params = ()

            print(f"[DB] generate_report_data: device_id={device_id}")

            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)

                columns = [column[0] for column in cursor.description]
                results = []
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))

                print(f"[DB] Получено {len(results)} записей")
                return results, None

        except Exception as e:
            return None, str(e)

    # ========== РАСПИСАНИЕ ==========

    def save_schedule_settings(self, time_step_minutes, start_datetime, is_enabled):
        """Сохранить настройки расписания"""
        try:
            from datetime import datetime

            # Преобразуем строку в datetime объект
            if isinstance(start_datetime, str):
                try:
                    start_date = datetime.strptime(start_datetime, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    try:
                        start_date = datetime.strptime(start_datetime, "%Y-%m-%d %H:%M")
                    except ValueError:
                        start_date = datetime.now()
            else:
                start_date = start_datetime

            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()

                # Очищаем старые настройки
                cursor.execute("DELETE FROM ScheduleSettings")

                # Вставляем новые
                cursor.execute("""
                    INSERT INTO ScheduleSettings (time_step_minutes, start_datetime, is_enabled)
                    VALUES (?, ?, ?)
                """, (time_step_minutes, start_date, is_enabled))

                conn.commit()
                return True, "Настройки расписания сохранены"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    def get_schedule_settings(self):
        """Получить настройки расписания"""
        try:
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT TOP 1 time_step_minutes, start_datetime, is_enabled 
                    FROM ScheduleSettings 
                    ORDER BY id DESC
                """)

                row = cursor.fetchone()
                if row:
                    return {
                        'time_step_minutes': row[0],
                        'start_datetime': row[1],
                        'is_enabled': bool(row[2])
                    }, None
                else:
                    return None, "Настройки не найдены"
        except Exception as e:
            return None, str(e)

    def update_schedule_status(self, is_enabled):
        """Обновить только статус расписания (вкл/выкл)"""
        try:
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE ScheduleSettings 
                    SET is_enabled = ?, updated_at = GETDATE()
                """, (is_enabled,))
                conn.commit()
                return True, "Статус обновлен"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    # ========== УВЕДОМЛЕНИЯ ==========

    def save_notification_settings(self, notification_email, email_password, is_enabled):
        """Сохранить настройки уведомлений"""
        try:
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()

                # Очищаем старые настройки
                cursor.execute("DELETE FROM NotificationSettings")

                # Вставляем новые
                cursor.execute("""
                    INSERT INTO NotificationSettings (notification_email, email_password, is_enabled)
                    VALUES (?, ?, ?)
                """, (notification_email, email_password, is_enabled))

                conn.commit()
                return True, "Настройки уведомлений сохранены"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)

    def get_notification_settings(self):
        """Получить настройки уведомлений"""
        try:
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT TOP 1 notification_email, email_password, is_enabled 
                    FROM NotificationSettings 
                    ORDER BY id DESC
                """)

                row = cursor.fetchone()
                if row:
                    return {
                        'email': row[0] or '',
                        'email_password': row[1] or '',
                        'is_enabled': bool(row[2])
                    }, None
                else:
                    return None, "Настройки не найдены"
        except Exception as e:
            return None, str(e)

    def update_notification_status(self, is_enabled):
        """Обновить только статус уведомлений (вкл/выкл)"""
        try:
            with pyodbc.connect(self.get_connection_string()) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    UPDATE NotificationSettings 
                    SET is_enabled = ?, updated_at = GETDATE()
                """, (is_enabled,))
                conn.commit()
                return True, "Статус обновлен"
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False, str(e)