# server/server_api.py
"""
Серверная часть системы аудита безопасности
Запуск: python server_api.py
По умолчанию слушает порт 5000
"""

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import threading
import os
import datetime
import glob
import pyodbc

from database import DatabaseManager
from audit_manager import AuditManager
from scheduler import AuditScheduler
from pdf_generator import PDFReportGenerator, prepare_report_data_from_db
from notifier import NotificationManager

app = Flask(__name__)
CORS(app)

# Инициализация менеджеров
db = DatabaseManager()
audit_manager = AuditManager()
scheduler = AuditScheduler()
notifier = NotificationManager()

# Переменная для отслеживания состояния аудита
audit_in_progress = False
audit_progress_message = ""

# Папка для хранения отчетов
REPORTS_FOLDER = os.path.join(os.path.dirname(__file__), 'reports')

# Создаём папку если её нет
if not os.path.exists(REPORTS_FOLDER):
    os.makedirs(REPORTS_FOLDER)
    print(f"[SERVER] Создана папка для отчетов: {REPORTS_FOLDER}")


# ========== КОЛБЭКИ ==========

def on_audit_progress(message):
    """Прогресс аудита"""
    global audit_progress_message
    audit_progress_message = message
    print(f"[AUDIT] {message}")


def on_audit_finished(results):
    """Аудит завершён"""
    global audit_in_progress, audit_progress_message
    audit_in_progress = False
    audit_progress_message = "Аудит завершён"

    print(f"[AUDIT] ========== АУДИТ ЗАВЕРШЁН ==========")
    print(f"[AUDIT] Обработано устройств: {len(results)}")

    # Сохраняем результаты в БД
    saved_count = 0
    for device_result in results:
        device_name = device_result.get('device_name', 'Unknown')
        success = device_result.get('success', False)
        results_count = len(device_result.get('results', []))

        print(f"[AUDIT] Устройство: {device_name}, success={success}, проверок={results_count}")

        if device_result.get('results'):
            try:
                db_success, msg = db.save_audit_results(
                    device_result['device_id'],
                    device_result['results']
                )
                if db_success:
                    saved_count += 1
                    print(f"[AUDIT]   -> Результаты сохранены в БД")
                else:
                    print(f"[AUDIT]   -> Ошибка сохранения: {msg}")
            except Exception as e:
                print(f"[AUDIT]   -> Исключение при сохранении: {e}")

    print(f"[AUDIT] Сохранено в БД для {saved_count} устройств")
    print(f"[AUDIT] ======================================")

    # Автоматически генерируем отчет
    report_filename = None
    report_data = None

    try:
        print("[AUDIT] Автоматическая генерация отчета...")
        db_results, error = db.generate_report_data()
        if not error and db_results:
            report_data = prepare_report_data_from_db(db_results)
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            report_filename = f"отчет_безопасности_{timestamp}.pdf"
            filepath = os.path.join(REPORTS_FOLDER, report_filename)

            generator = PDFReportGenerator()
            generator.generate_report(report_data, filepath)
            print(f"[AUDIT] Отчет автоматически сохранен: {report_filename}")
    except Exception as e:
        print(f"[AUDIT] Ошибка автоматической генерации отчета: {e}")

    # Отправляем уведомление (используем те же данные, что и для PDF)
    try:
        if notifier.is_enabled and notifier.has_valid_email():
            print("[NOTIFIER] Отправка уведомления о завершении аудита...")

            if report_data is None:
                # Если отчет не сгенерировался, пробуем получить данные
                db_results, error = db.generate_report_data()
                if not error and db_results:
                    report_data = prepare_report_data_from_db(db_results)

            if report_data:
                summary = report_data.get('summary', {})

                device_count = summary.get('total_devices', 0)
                total_checks = summary.get('total_checks', 0)
                success = summary.get('success', 0)
                failed = summary.get('failed', 0)
                warning = summary.get('warning', 0)
                error = summary.get('error', 0)
                score = summary.get('score', 0)

                current_time = datetime.datetime.now().strftime('%d.%m.%Y %H:%M')

                message = "РЕЗУЛЬТАТЫ АУДИТА БЕЗОПАСНОСТИ\n"
                message += "=" * 40 + "\n\n"
                message += f"Дата: {current_time}\n"
                message += f"Устройств проверено: {device_count}\n"
                message += f"Всего проверок: {total_checks}\n\n"

                message += "СТАТИСТИКА:\n"
                message += f"  ✅ УСПЕШНО: {success}\n"
                message += f"  ❌ НЕУДАЧА: {failed}\n"
                message += f"  ⚠️ ПРЕДУПРЕЖДЕНИЕ: {warning}\n"
                message += f"  ❓ ОШИБКА: {error}\n\n"

                if total_checks > 0:
                    message += f"ОЦЕНКА БЕЗОПАСНОСТИ: {score:.1f}%\n"

                    if score >= 80:
                        message += "🏆 ОТЛИЧНО\n"
                    elif score >= 60:
                        message += "👍 ХОРОШО\n"
                    elif score >= 40:
                        message += "👌 УДОВЛЕТВОРИТЕЛЬНО\n"
                    elif score >= 20:
                        message += "⚠️ ПЛОХО\n"
                    else:
                        message += "🚨 КРИТИЧЕСКИ\n"

                message += "\n" + "=" * 40 + "\n"
                message += "Подробный отчет во вложении (PDF)"

                subject = f"Отчет аудита безопасности от {current_time}"
                report_path = os.path.join(REPORTS_FOLDER, report_filename) if report_filename else None

                notifier.send_notification(subject, message, report_path)
            else:
                print("[NOTIFIER] Не удалось подготовить данные для уведомления")

    except Exception as e:
        print(f"[NOTIFIER] Ошибка отправки уведомления: {e}")
        import traceback
        traceback.print_exc()


def on_scheduled_audit():
    """Вызывается планировщиком для запуска аудита"""
    global audit_in_progress
    print("[SCHEDULER] Колбэк on_scheduled_audit вызван")

    if audit_in_progress:
        print("[SCHEDULER] Аудит уже выполняется (глобальный флаг), пропускаем")
        return

    try:
        devices, error = db.get_all_devices()
        if error:
            print(f"[SCHEDULER] Ошибка получения устройств: {error}")
            return

        if not devices:
            print("[SCHEDULER] Нет устройств для аудита")
            return

        print(f"[SCHEDULER] Запуск аудита для {len(devices)} устройств")
        audit_in_progress = True

        # Запускаем в отдельном потоке
        def run():
            audit_manager.start_audit(devices)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()

    except Exception as e:
        print(f"[SCHEDULER] Ошибка при запуске аудита: {e}")
        audit_in_progress = False


# Устанавливаем колбэки
audit_manager.on_progress = on_audit_progress
audit_manager.on_finished = on_audit_finished
scheduler.on_audit_triggered = on_scheduled_audit


# ========== ИНИЦИАЛИЗАЦИЯ ПРИ ЗАПУСКЕ ==========

def init_server():
    """Инициализация сервера при запуске"""
    print("=" * 50)
    print("Инициализация сервера аудита безопасности")
    print("=" * 50)

    # Создаём БД если не существует
    success, message = db.create_database_if_not_exists()
    print(f"БД: {message}")

    # Загружаем настройки расписания
    settings, error = db.get_schedule_settings()
    if settings:
        scheduler.update_settings(
            settings['time_step_minutes'],
            str(settings['start_datetime']),
            settings['is_enabled']
        )
        print(f"[SCHEDULER] Загружены настройки: шаг={settings['time_step_minutes']}мин, активно={settings['is_enabled']}")
    else:
        print("[SCHEDULER] Сохранённых настроек нет")

    # Загружаем настройки уведомлений
    notify_settings, _ = db.get_notification_settings()
    if notify_settings:
        notifier.update_settings(
            notify_settings.get('email', ''),
            notify_settings.get('email_password', ''),
            notify_settings.get('is_enabled', False)
        )
        print(f"[NOTIFIER] Загружены настройки уведомлений: email={notify_settings.get('email')}, активно={notify_settings.get('is_enabled')}")

    print(f"[SERVER] Папка отчетов: {REPORTS_FOLDER}")
    print("=" * 50)
    print("Сервер готов к работе")
    print("=" * 50)


# ========== УСТРОЙСТВА ==========

@app.route('/api/devices', methods=['GET'])
def get_devices():
    """Получить список всех устройств"""
    try:
        devices, error = db.get_all_devices()
        if error:
            return jsonify({'error': error}), 500

        # Скрываем пароли в ответе
        for device in devices:
            device['password'] = '***'

        return jsonify(devices)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/devices/<int:device_id>', methods=['GET'])
def get_device(device_id):
    """Получить одно устройство по ID (для редактирования)"""
    try:
        devices, error = db.get_all_devices()
        if error:
            return jsonify({'error': error}), 500

        for device in devices:
            if device['id'] == device_id:
                return jsonify(device)

        return jsonify({'error': 'Устройство не найдено'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/devices', methods=['POST'])
def add_device():
    """Добавить новое устройство"""
    try:
        data = request.json

        required = ['device_name', 'ip_address', 'login', 'password']
        for field in required:
            if field not in data or not data[field]:
                return jsonify({'error': f'Поле "{field}" обязательно'}), 400

        success, message = db.add_device(
            data['device_name'],
            data['ip_address'],
            data['login'],
            data['password']
        )

        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/devices/<int:device_id>', methods=['PUT'])
def update_device(device_id):
    """Обновить устройство"""
    try:
        data = request.json

        required = ['device_name', 'ip_address', 'login', 'password']
        for field in required:
            if field not in data or not data[field]:
                return jsonify({'error': f'Поле "{field}" обязательно'}), 400

        success, message = db.update_device(
            device_id,
            data['device_name'],
            data['ip_address'],
            data['login'],
            data['password']
        )

        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/devices/<int:device_id>', methods=['DELETE'])
def delete_device(device_id):
    """Удалить устройство"""
    try:
        success, message = db.delete_device(device_id)

        if success:
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ========== АУДИТ ==========

@app.route('/api/audit/start', methods=['POST'])
def start_audit():
    """Запустить аудит всех устройств"""
    global audit_in_progress, audit_progress_message

    try:
        if audit_in_progress:
            return jsonify({'status': 'already_running', 'message': 'Аудит уже выполняется'})

        devices, error = db.get_all_devices()
        if error:
            return jsonify({'error': error}), 500

        if not devices:
            return jsonify({'status': 'no_devices', 'message': 'Нет устройств для аудита'})

        audit_in_progress = True
        audit_progress_message = "Запуск аудита..."

        print(f"[API] Запуск аудита для {len(devices)} устройств")

        # Запускаем в отдельном потоке
        def run():
            audit_manager.start_audit(devices)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()

        return jsonify({
            'status': 'started',
            'device_count': len(devices),
            'message': f'Аудит запущен для {len(devices)} устройств'
        })

    except Exception as e:
        audit_in_progress = False
        print(f"[API] Ошибка запуска аудита: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/audit/status', methods=['GET'])
def get_audit_status():
    """Получить статус текущего аудита"""
    global audit_in_progress, audit_progress_message
    return jsonify({
        'in_progress': audit_in_progress,
        'message': audit_progress_message
    })


# ========== РАСПИСАНИЕ ==========

@app.route('/api/schedule', methods=['GET'])
def get_schedule():
    """Получить настройки расписания"""
    try:
        settings, error = db.get_schedule_settings()
        if error:
            return jsonify({'error': error}), 500

        if settings:
            if 'start_datetime' in settings:
                settings['start_datetime'] = str(settings['start_datetime'])
            return jsonify(settings)
        else:
            return jsonify(None)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/schedule', methods=['POST'])
def save_schedule():
    """Сохранить настройки расписания"""
    try:
        data = request.json

        success, message = db.save_schedule_settings(
            data['time_step_minutes'],
            data['start_datetime'],
            data['is_enabled']
        )

        if success:
            scheduler.update_settings(
                data['time_step_minutes'],
                data['start_datetime'],
                data['is_enabled']
            )
            print(f"[SCHEDULER] Настройки сохранены: шаг={data['time_step_minutes']}мин, активно={data['is_enabled']}")
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/schedule/status', methods=['PUT'])
def update_schedule_status():
    """Включить/выключить расписание"""
    try:
        data = request.json
        is_enabled = data.get('is_enabled', False)

        success, message = db.update_schedule_status(is_enabled)

        if success:
            if is_enabled:
                scheduler.enable()
            else:
                scheduler.disable()
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ========== ГЕНЕРАЦИЯ ОТЧЕТА ==========

@app.route('/api/report/generate', methods=['GET'])
def generate_report():
    """Сгенерировать PDF отчет и сохранить в архив"""
    try:
        device_id = request.args.get('device_id', type=int)

        results, error = db.generate_report_data(device_id)
        if error:
            return jsonify({'error': error}), 500

        if not results:
            return jsonify({'error': 'Нет данных для отчета'}), 404

        report_data = prepare_report_data_from_db(results)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"отчет_безопасности_{timestamp}.pdf"

        # Сохраняем в папку reports
        filepath = os.path.join(REPORTS_FOLDER, filename)

        generator = PDFReportGenerator()
        generator.generate_report(report_data, filepath)

        print(f"[SERVER] Отчет сохранен: {filepath}")

        return jsonify({
            'success': True,
            'filename': filename,
            'path': filepath,
            'message': f'Отчет сохранён: {filename}'
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ========== АРХИВ ОТЧЕТОВ ==========

@app.route('/api/reports/list', methods=['GET'])
def list_reports():
    """Получить список всех отчетов"""
    try:
        reports = []
        pattern = os.path.join(REPORTS_FOLDER, '*.pdf')
        for filepath in glob.glob(pattern):
            filename = os.path.basename(filepath)
            stat = os.stat(filepath)
            reports.append({
                'filename': filename,
                'size': stat.st_size,
                'created': datetime.datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'modified': datetime.datetime.fromtimestamp(stat.st_mtime).isoformat()
            })

        # Сортируем по дате создания (новые сверху)
        reports.sort(key=lambda x: x['created'], reverse=True)

        return jsonify(reports)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/reports/download/<filename>', methods=['GET'])
def download_report_file(filename):
    """Скачать файл отчета"""
    try:
        # Защита от path traversal
        safe_filename = os.path.basename(filename)
        filepath = os.path.join(REPORTS_FOLDER, safe_filename)

        if not os.path.exists(filepath):
            return jsonify({'error': 'Файл не найден'}), 404

        return send_file(
            filepath,
            as_attachment=True,
            download_name=safe_filename,
            mimetype='application/pdf'
        )

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/reports/delete/<filename>', methods=['DELETE'])
def delete_report_file(filename):
    """Удалить файл отчета"""
    try:
        safe_filename = os.path.basename(filename)
        filepath = os.path.join(REPORTS_FOLDER, safe_filename)

        if not os.path.exists(filepath):
            return jsonify({'error': 'Файл не найден'}), 404

        os.remove(filepath)
        print(f"[SERVER] Отчет удален: {safe_filename}")
        return jsonify({'success': True, 'message': f'Файл {safe_filename} удален'})

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ========== УВЕДОМЛЕНИЯ ==========

@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    """Получить настройки уведомлений"""
    try:
        settings, error = db.get_notification_settings()
        if error:
            return jsonify({'error': error}), 500

        if settings:
            return jsonify(settings)
        else:
            return jsonify({'email': '', 'email_password': '', 'is_enabled': False})

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/notifications', methods=['POST'])
def save_notifications():
    """Сохранить настройки уведомлений"""
    try:
        data = request.json
        print(f"[API] Получены настройки уведомлений: email={data.get('email')}, is_enabled={data.get('is_enabled')}")

        email = data.get('email', '')
        email_password = data.get('email_password', '')
        is_enabled = data.get('is_enabled', False)

        # Сохраняем в БД
        success, message = db.save_notification_settings(email, email_password, is_enabled)

        if success:
            # Обновляем нотификатор
            notifier.update_settings(email, email_password, is_enabled)
            print(f"[NOTIFIER] Настройки обновлены: email={email}, активно={is_enabled}")

            # Отправляем тестовое письмо если уведомления включены
            if is_enabled and email and email_password:
                print(f"[API] Отправка тестового письма на {email}...")
                try:
                    result = notifier.send_notification(
                        "✅ Уведомления настроены",
                        "Система аудита безопасности подключена.\n\n"
                        "Вы будете получать отчеты о результатах аудита."
                    )
                    print(f"[API] Результат отправки тестового письма: {result}")
                except Exception as e:
                    print(f"[API] Ошибка отправки тестового письма: {e}")
                    import traceback
                    traceback.print_exc()

            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        print(f"[API] Ошибка сохранения уведомлений: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/notifications/status', methods=['PUT'])
def update_notification_status():
    """Включить/выключить уведомления"""
    try:
        data = request.json
        is_enabled = data.get('is_enabled', False)

        success, message = db.update_notification_status(is_enabled)

        if success:
            notifier.is_enabled = is_enabled
            print(f"[NOTIFIER] Статус уведомлений изменен: {is_enabled}")
            return jsonify({'success': True, 'message': message})
        else:
            return jsonify({'success': False, 'error': message}), 500

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/devices/batch', methods=['POST'])
def import_devices_batch():
    """Массовый импорт устройств (с полной заменой)"""
    try:
        devices_list = request.json

        if not isinstance(devices_list, list):
            return jsonify({'error': 'Ожидается список устройств'}), 400

        # Удаляем все существующие устройства
        current_devices, error = db.get_all_devices()
        if error:
            return jsonify({'error': f'Ошибка получения устройств: {error}'}), 500

        for device in current_devices:
            db.delete_device(device['id'])

        # Добавляем новые устройства
        imported = 0
        errors = []

        for device_data in devices_list:
            success, msg = db.add_device(
                device_data.get('device_name', ''),
                device_data.get('ip_address', ''),
                device_data.get('login', ''),
                device_data.get('password', '')
            )
            if success:
                imported += 1
            else:
                errors.append(f"{device_data.get('device_name', 'Unknown')}: {msg}")

        return jsonify({
            'success': True,
            'imported': imported,
            'errors': errors,
            'message': f'Импортировано {imported} устройств'
        })

    except Exception as e:
        print(f"[API] Ошибка импорта: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/devices/export', methods=['GET'])
def export_devices():
    """Получить все устройства с паролями для экспорта"""
    try:
        devices, error = db.get_all_devices()
        if error:
            return jsonify({'error': error}), 500

        # НЕ скрываем пароли!
        return jsonify(devices)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========== ЗАПУСК ==========

if __name__ == '__main__':
    init_server()
    print("\n" + "=" * 50)
    print("Сервер запущен на http://localhost:5000")
    print("Для остановки нажмите Ctrl+C")
    print("=" * 50 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)