# server/notifier.py
import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from PyQt6.QtCore import QObject, pyqtSignal
import datetime


class NotificationManager(QObject):
    """Менеджер для отправки уведомлений через Яндекс.Почту"""

    notification_sent = pyqtSignal(str)
    notification_failed = pyqtSignal(str)
    settings_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()

        # Настройки Яндекс.Почты
        self.email_address = None
        self.email_password = None
        self.smtp_server = "smtp.yandex.ru"
        self.smtp_port = 465  # SSL
        self.is_enabled = False

        print("[NOTIFIER] NotificationManager инициализирован (Яндекс.Почта)")

    def update_settings(self, email, email_password, is_enabled):
        """Обновить настройки уведомлений"""
        self.email_address = email if email else None
        self.email_password = email_password if email_password else None
        self.is_enabled = is_enabled

        has_email = bool(self.email_address and self.email_password)

        if is_enabled and not has_email:
            self.notification_failed.emit("Не указаны настройки почты")
            return False

        self.settings_changed.emit(is_enabled)
        print(f"[NOTIFIER] Настройки обновлены: email={self.email_address}, активно={is_enabled}")
        return True

    def has_valid_email(self):
        """Проверяет, настроена ли почта"""
        return bool(self.email_address and self.email_password)

    def send_notification(self, subject, message, attachment_path=None):
        """Отправить уведомление на почту"""
        if not self.is_enabled:
            return False

        if not self.has_valid_email():
            self.notification_failed.emit("Не настроена почта")
            return False

        try:
            self._send_email(subject, message, attachment_path)
            self.notification_sent.emit(f"✅ Письмо отправлено на {self.email_address}")
            return True
        except Exception as e:
            error_msg = f"Ошибка отправки письма: {str(e)}"
            print(f"[NOTIFIER] {error_msg}")
            self.notification_failed.emit(error_msg)
            return False

    def _send_email(self, subject, message, attachment_path=None):
        """Отправка письма через Яндекс.Почту (SMTP SSL)"""
        if not self.email_address or not self.email_password:
            raise Exception("Не указаны учетные данные почты")

        print(f"[NOTIFIER] Отправка письма на {self.email_address}...")

        msg = MIMEMultipart()
        msg['From'] = self.email_address
        msg['To'] = self.email_address
        msg['Subject'] = subject
        msg.attach(MIMEText(message, 'plain', 'utf-8'))

        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, 'rb') as f:
                part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
                part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment_path)}"'
                msg.attach(part)

        with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port) as server:
            server.login(self.email_address, self.email_password)
            server.send_message(msg)

        print(f"[NOTIFIER] Письмо успешно отправлено")