# server/ssh_manager.py
import paramiko
import os


class SSHManager:
    """Класс для управления SSH подключениями и сбора конфигов"""

    def __init__(self):
        self.ssh_clients = {}
        self.known_hosts_path = os.path.join(os.path.dirname(__file__), 'known_hosts')
        print("[SSH] SSHManager инициализирован")
        print(f"[SSH] Файл known_hosts: {self.known_hosts_path}")

    def connect_device(self, device_name, ip_address, login, password, port=22):
        """
        Подключение к устройству по SSH с проверкой fingerprint
        Возвращает True при успехе, False при ошибке
        """
        try:
            print(f"[SSH] Подключение к {device_name} ({ip_address})...")

            client = paramiko.SSHClient()

            # Загружаем сохраненные ключи
            if os.path.exists(self.known_hosts_path):
                client.load_host_keys(self.known_hosts_path)
                print(f"[SSH] Загружены known_hosts из {self.known_hosts_path}")
            else:
                print(f"[SSH] Файл known_hosts не найден, будет создан")

            # Устанавливаем политику: спрашивать при новом ключе
            client.set_missing_host_key_policy(paramiko.WarningPolicy())

            try:
                client.connect(
                    hostname=ip_address,
                    port=port,
                    username=login,
                    password=password,
                    timeout=10,
                    look_for_keys=False,
                    allow_agent=False
                )

                # Сохраняем ключи после успешного подключения
                client.save_host_keys(self.known_hosts_path)
                print(f"[SSH] Ключи сохранены в {self.known_hosts_path}")

            except paramiko.BadHostKeyException as e:
                print(f"[SSH] ОШИБКА: Несоответствие ключа для {device_name}!")
                print(f"[SSH]   Ожидаемый ключ: {e.expected_key}")
                print(f"[SSH]   Полученный ключ: {e.got_key}")
                print(f"[SSH]   Возможна MITM-атака или переустановка ОС на устройстве!")
                return False

            except paramiko.AuthenticationException:
                print(f"[SSH] Ошибка аутентификации для {device_name}")
                return False

            except Exception as e:
                print(f"[SSH] Ошибка подключения к {device_name}: {str(e)}")
                return False

            self.ssh_clients[device_name] = client
            print(f"[SSH] Успешно подключено к {device_name}")
            return True

        except Exception as e:
            print(f"[SSH] Неожиданная ошибка: {str(e)}")
            return False

    def download_config(self, device_name):
        """
        Скачать config.txt с устройства
        Возвращает содержимое конфига или None при ошибке
        """
        try:
            client = self.ssh_clients.get(device_name)
            if not client:
                print(f"[SSH] Нет активного подключения к {device_name}")
                return None

            # Получаем домашнюю директорию
            stdin, stdout, stderr = client.exec_command('echo $HOME')
            home_dir = stdout.read().decode().strip()

            if not home_dir:
                stdin, stdout, stderr = client.exec_command('pwd')
                home_dir = stdout.read().decode().strip()

            if not home_dir:
                home_dir = '.'

            remote_path = f"{home_dir}/config.txt"
            print(f"[SSH] Чтение {remote_path} с {device_name}...")

            # Проверяем существование файла
            stdin, stdout, stderr = client.exec_command(f'test -f {remote_path} && echo "EXISTS" || echo "NOT_FOUND"')
            result = stdout.read().decode().strip()

            if result != "EXISTS":
                print(f"[SSH] Файл {remote_path} не найден на {device_name}")
                # Пробуем альтернативные пути
                alt_paths = ['/config.txt', './config.txt', '~/config.txt']
                found = False
                for alt_path in alt_paths:
                    stdin, stdout, stderr = client.exec_command(
                        f'test -f {alt_path} && echo "EXISTS" || echo "NOT_FOUND"')
                    if stdout.read().decode().strip() == "EXISTS":
                        remote_path = alt_path
                        found = True
                        print(f"[SSH] Найден альтернативный путь: {remote_path}")
                        break

                if not found:
                    return None

            # Читаем файл
            stdin, stdout, stderr = client.exec_command(f'cat {remote_path}')
            config_text = stdout.read().decode('utf-8', errors='ignore')

            if not config_text:
                print(f"[SSH] Файл config.txt пуст на {device_name}")
                return None

            print(f"[SSH] Конфиг {device_name} прочитан, {len(config_text)} символов")
            return config_text

        except Exception as e:
            print(f"[SSH] Ошибка при чтении конфига с {device_name}: {str(e)}")
            return None

    def disconnect_device(self, device_name):
        """Закрыть SSH соединение с устройством"""
        try:
            client = self.ssh_clients.pop(device_name, None)
            if client:
                client.close()
                print(f"[SSH] Соединение с {device_name} закрыто")
        except Exception as e:
            print(f"[SSH] Ошибка при закрытии соединения с {device_name}: {str(e)}")

    def disconnect_all(self):
        """Закрыть все активные соединения"""
        for device_name in list(self.ssh_clients.keys()):
            self.disconnect_device(device_name)
        print("[SSH] Все соединения закрыты")