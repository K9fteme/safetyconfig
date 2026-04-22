# server/audit_manager.py
from ssh_manager import SSHManager
from cisco_analyzer import CiscoSecurityAnalyzer
import datetime


class AuditManager:
    """Класс для управления процессом аудита (без Qt сигналов)"""

    def __init__(self):
        self.ssh_manager = SSHManager()
        self.devices_queue = []
        self.current_index = 0
        self.results = []
        self.on_progress = None
        self.on_finished = None
        self.is_running = False  # Флаг выполнения аудита
        print("[AUDIT] AuditManager инициализирован")

    def start_audit(self, devices):
        # Проверяем, не запущен ли уже аудит
        if self.is_running:
            print("[AUDIT] Аудит уже выполняется, игнорируем повторный запуск")
            return

        self.is_running = True
        print(f"[AUDIT] start_audit вызван, устройств: {len(devices)}")

        self.devices_queue = devices
        self.current_index = 0
        self.results = []

        if not devices:
            print("[AUDIT] Нет устройств")
            self.is_running = False
            if self.on_finished:
                self.on_finished([])
            return

        if self.on_progress:
            self.on_progress(f"Начинаем аудит {len(devices)} устройств")

        self.process_next_device()

    def process_next_device(self):
        print(f"[AUDIT] process_next_device: index={self.current_index}, всего={len(self.devices_queue)}")

        if self.current_index >= len(self.devices_queue):
            print(f"[AUDIT] Все устройства обработаны, результатов: {len(self.results)}")
            self.is_running = False  # Сбрасываем флаг
            if self.on_finished:
                self.on_finished(self.results)
            return

        device = self.devices_queue[self.current_index]
        device_name = device['device_name']

        if self.on_progress:
            self.on_progress(f"[{self.current_index + 1}/{len(self.devices_queue)}] Обработка {device_name}")

        print(f"[AUDIT] Подключение к {device_name} ({device['ip_address']})...")

        # Шаг 1: Подключаемся к устройству
        success = self.ssh_manager.connect_device(
            device_name,
            device['ip_address'],
            device['login'],
            device['password']
        )

        if not success:
            # Не удалось подключиться
            error_msg = f"Не удалось подключиться к {device_name}"
            print(f"[AUDIT] {error_msg}")
            self._add_error_result(device, error_msg)
            self.ssh_manager.disconnect_device(device_name)
            self.current_index += 1
            self.process_next_device()
            return

        print(f"[AUDIT] Подключено к {device_name}, запрашиваем конфиг...")

        if self.on_progress:
            self.on_progress(f"Подключено к {device_name}, читаем конфиг...")

        # Шаг 2: Скачиваем конфиг
        config_text = self.ssh_manager.download_config(device_name)

        if config_text is None:
            error_msg = f"Не удалось скачать конфиг с {device_name}"
            print(f"[AUDIT] {error_msg}")
            self._add_error_result(device, error_msg)
            self.ssh_manager.disconnect_device(device_name)
            self.current_index += 1
            self.process_next_device()
            return

        print(f"[AUDIT] Конфиг {device_name} получен, длина: {len(config_text)} символов")

        if self.on_progress:
            self.on_progress(f"Конфиг {device_name} получен, анализ...")

        # Шаг 3: Анализируем конфиг
        self._analyze_config(device, config_text)

        # Шаг 4: Отключаемся
        self.ssh_manager.disconnect_device(device_name)

        self.current_index += 1
        self.process_next_device()

    def _add_error_result(self, device, error):
        """Добавить результат с ошибкой"""
        check_names = [
            "AAA Аутентификация",
            "Шифрование паролей",
            "Баннер безопасности",
            "Настройки логирования",
            "SSH вместо Telnet",
            "NTP синхронизация",
            "CDP безопасность",
            "SNMP безопасность",
            "ACL на интерфейсах",
            "ACL на VTY линиях"
        ]

        fake_results = []
        for name in check_names:
            fake_results.append({
                'name': name,
                'description': 'Не удалось выполнить проверку',
                'status': 'ОШИБКА',
                'recommendation': error
            })

        self.results.append({
            'device_id': device['id'],
            'device_name': device['device_name'],
            'ip': device['ip_address'],
            'success': False,
            'results': fake_results,
            'timestamp': datetime.datetime.now().isoformat()
        })
        print(f"[AUDIT] Результат с ошибкой для {device['device_name']} добавлен")

    def _analyze_config(self, device, config_text):
        """Анализировать конфигурацию"""
        try:
            analyzer = CiscoSecurityAnalyzer(config_text)
            check_results = analyzer.analyze_all()

            results_for_db = []
            for check in check_results:
                results_for_db.append({
                    'name': check.name,
                    'description': check.description,
                    'status': check.status,
                    'recommendation': check.recommendation
                })

            self.results.append({
                'device_id': device['id'],
                'device_name': device['device_name'],
                'ip': device['ip_address'],
                'success': True,
                'results': results_for_db,
                'timestamp': datetime.datetime.now().isoformat()
            })
            print(f"[AUDIT] Успешный анализ {device['device_name']}, проверок: {len(results_for_db)}")

            # Выводим статистику
            success_count = sum(1 for r in results_for_db if r['status'] == 'УСПЕШНО')
            failed_count = sum(1 for r in results_for_db if r['status'] == 'НЕУДАЧА')
            warning_count = sum(1 for r in results_for_db if r['status'] == 'ПРЕДУПРЕЖДЕНИЕ')
            error_count = sum(1 for r in results_for_db if r['status'] == 'ОШИБКА')
            print(
                f"[AUDIT]   -> УСПЕШНО: {success_count}, НЕУДАЧА: {failed_count}, ПРЕДУПРЕЖДЕНИЕ: {warning_count}, ОШИБКА: {error_count}")

        except Exception as e:
            error_msg = f"Ошибка анализа конфига: {str(e)}"
            print(f"[AUDIT] {error_msg}")
            self._add_error_result(device, error_msg)

    def get_results_for_db(self):
        return self.results

    def cleanup(self):
        self.ssh_manager.disconnect_all()