# server/scheduler.py
import threading
import datetime
import time


class AuditScheduler:
    """
    Планировщик для запуска аудита по расписанию
    """

    def __init__(self):
        self.time_step = 5
        self.start_time = None
        self.is_enabled = False
        self.last_run_minute = None
        self.check_thread = None
        self.stop_flag = False
        self.on_audit_triggered = None
        self.is_audit_running = False

        self.start_check_thread()
        print("[SCHEDULER] Планировщик инициализирован (Python threading)")

    def start_check_thread(self):
        """Запускает фоновый поток проверки времени"""

        def check_loop():
            print("[SCHEDULER] Поток проверки запущен")
            while not self.stop_flag:
                try:
                    self._check_schedule()
                except Exception as e:
                    print(f"[SCHEDULER] Ошибка в потоке проверки: {e}")
                time.sleep(30)  # Проверяем каждые 30 секунд для точности
            print("[SCHEDULER] Поток проверки остановлен")

        self.check_thread = threading.Thread(target=check_loop, daemon=True)
        self.check_thread.start()

    def update_settings(self, time_step_minutes, start_datetime, is_enabled):
        """Обновить настройки расписания"""
        self.time_step = time_step_minutes
        self.start_time = start_datetime
        self.is_enabled = is_enabled
        self.last_run_minute = None  # Сбрасываем при обновлении настроек
        print(f"[SCHEDULER] update_settings: шаг={time_step_minutes}мин, старт={start_datetime}, активно={is_enabled}")

    def _check_schedule(self):
        """Проверка, нужно ли запустить аудит"""
        if not self.is_enabled:
            return

        if not self.start_time:
            return

        try:
            # Парсим время старта
            start_str = self.start_time
            if len(start_str) > 19:
                start_str = start_str[:19]

            # Пробуем разные форматы
            formats_to_try = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%dT%H:%M:%S"
            ]

            start_dt = None
            for fmt in formats_to_try:
                try:
                    start_dt = datetime.datetime.strptime(start_str, fmt)
                    break
                except ValueError:
                    continue

            if start_dt is None:
                print(f"[SCHEDULER] Ошибка парсинга даты: {self.start_time}")
                return

            now = datetime.datetime.now()

            # Если время старта ещё не наступило
            if now < start_dt:
                return

            # Вычисляем разницу в минутах
            delta = now - start_dt
            minutes_passed = int(delta.total_seconds() // 60)

            # Проверяем, кратно ли время шагу
            if minutes_passed % self.time_step == 0:
                current_minute = now.strftime("%Y-%m-%d %H:%M")

                # Чтобы не запускать дважды в одну минуту
                if self.last_run_minute != current_minute:
                    self.last_run_minute = current_minute
                    print(f"[SCHEDULER] ЗАПУСК АУДИТА! Время: {now.strftime('%Y-%m-%d %H:%M:%S')}")

                    # Проверяем, не запущен ли уже аудит
                    if self.is_audit_running:
                        print("[SCHEDULER] Аудит уже выполняется, пропускаем этот запуск")
                        return

                    if self.on_audit_triggered:
                        self.is_audit_running = True

                        def run_audit():
                            try:
                                self.on_audit_triggered()
                            except Exception as e:
                                print(f"[SCHEDULER] Ошибка в on_audit_triggered: {e}")
                            finally:
                                self.is_audit_running = False
                                print("[SCHEDULER] Флаг is_audit_running сброшен")

                        threading.Thread(target=run_audit, daemon=True).start()

        except Exception as e:
            print(f"[SCHEDULER] Ошибка в _check_schedule: {e}")
            import traceback
            traceback.print_exc()

    def disable(self):
        """Отключить расписание"""
        self.is_enabled = False
        self.last_run_minute = None
        print("[SCHEDULER] Расписание отключено")

    def enable(self):
        """Включить расписание"""
        self.is_enabled = True
        self.last_run_minute = None
        print("[SCHEDULER] Расписание включено")

    def stop(self):
        """Остановить поток проверки"""
        self.stop_flag = True
        print("[SCHEDULER] Планировщик остановлен")