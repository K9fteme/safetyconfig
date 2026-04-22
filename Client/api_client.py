# client/api_client.py
import requests
import json


class APIClient:
    """
    HTTP клиент для общения с сервером аудита
    СИНХРОННАЯ ВЕРСИЯ - возвращает (data, error)
    """

    def __init__(self, server_url="http://192.168.1.36:5000"):
        self.server_url = server_url
        self.timeout = 30

    def _make_request(self, method, endpoint, action, **kwargs):
        """Синхронный запрос, возвращает (data, error)"""
        try:
            url = f"{self.server_url}{endpoint}"
            kwargs.setdefault('timeout', self.timeout)

            if method == 'GET':
                resp = requests.get(url, **kwargs)
            elif method == 'POST':
                resp = requests.post(url, **kwargs)
            elif method == 'PUT':
                resp = requests.put(url, **kwargs)
            elif method == 'DELETE':
                resp = requests.delete(url, **kwargs)
            else:
                return None, f"Неподдерживаемый метод: {method}"

            if resp.status_code == 200:
                try:
                    return resp.json(), None
                except json.JSONDecodeError:
                    return {"success": True, "message": resp.text}, None
            else:
                try:
                    error_data = resp.json()
                    return None, error_data.get('error', f'HTTP {resp.status_code}')
                except:
                    return None, f'HTTP {resp.status_code}: {resp.text[:200]}'

        except requests.exceptions.ConnectionError:
            return None, "Не удалось подключиться к серверу"
        except requests.exceptions.Timeout:
            return None, f"Таймаут запроса ({self.timeout} сек)"
        except Exception as e:
            return None, str(e)

    # ========== УСТРОЙСТВА ==========
    def get_devices(self):
        return self._make_request('GET', '/api/devices', 'get_devices')

    def add_device(self, device_data):
        return self._make_request('POST', '/api/devices', 'add_device', json=device_data)

    def update_device(self, device_id, device_data):
        return self._make_request('PUT', f'/api/devices/{device_id}', 'update_device', json=device_data)

    def delete_device(self, device_id):
        return self._make_request('DELETE', f'/api/devices/{device_id}', 'delete_device')

    def import_devices_batch(self, devices_list):
        """Массовый импорт устройств (с заменой всех существующих)"""
        return self._make_request('POST', '/api/devices/batch', 'import_devices_batch', json=devices_list)

    # ========== АУДИТ ==========
    def start_audit(self):
        return self._make_request('POST', '/api/audit/start', 'start_audit')

    # ========== РАСПИСАНИЕ ==========
    def get_schedule(self):
        return self._make_request('GET', '/api/schedule', 'get_schedule')

    def save_schedule(self, schedule_data):
        return self._make_request('POST', '/api/schedule', 'save_schedule', json=schedule_data)

    def update_schedule_status(self, is_enabled):
        return self._make_request('PUT', '/api/schedule/status', 'update_schedule_status',
                                  json={'is_enabled': is_enabled})

    # ========== ОТЧЕТЫ ==========
    def generate_report(self, device_id=None):
        url = '/api/report/generate'
        if device_id:
            url += f'?device_id={device_id}'
        return self._make_request('GET', url, 'generate_report')

    def get_reports_list(self):
        """Получить список всех отчетов с сервера"""
        return self._make_request('GET', '/api/reports/list', 'get_reports_list')

    # ========== УВЕДОМЛЕНИЯ ==========
    def get_notification_settings(self):
        return self._make_request('GET', '/api/notifications', 'get_notifications')

    def save_notification_settings(self, settings):
        return self._make_request('POST', '/api/notifications', 'save_notifications', json=settings)

    def update_notification_status(self, is_enabled):
        return self._make_request('PUT', '/api/notifications/status', 'update_notification_status',
                                  json={'is_enabled': is_enabled})

    def get_devices_for_export(self):
        """Получить устройства с паролями для экспорта"""
        return self._make_request('GET', '/api/devices/export', 'export_devices')