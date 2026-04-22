# server/cisco_analyzer.py
"""
Cisco Security Configuration Analyzer
Универсальный анализатор безопасности конфигураций Cisco IOS
34 проверки, применимые к любому типу устройства (L2/L3/роутер)
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional


@dataclass
class SecurityCheck:
    """Класс для хранения информации о проверке безопасности"""
    name: str
    description: str
    status: str  # УСПЕШНО, НЕУДАЧА, ПРЕДУПРЕЖДЕНИЕ, ОШИБКА
    recommendation: str


class CiscoSecurityAnalyzer:
    def __init__(self, config_text: str):
        self.config = config_text
        self.config_lines = config_text.split('\n')
        self.results: List[SecurityCheck] = []

    def analyze_all(self) -> List[SecurityCheck]:
        """Запускает все 34 проверки безопасности"""
        self.results = []

        checks = [
            # AAA (6)
            self._check_aaa_new_model,
            self._check_aaa_auth_login,
            self._check_aaa_auth_enable,
            self._check_login_auth_console,
            self._check_login_auth_vty,
            self._check_username_privilege,

            # Passwords (4)
            self._check_enable_secret,
            self._check_service_password_encryption,
            self._check_username_secret,
            self._check_login_retry_lockout,

            # SSH (6)
            self._check_hostname_configured,
            self._check_ip_domain_name,
            self._check_rsa_modulus,
            self._check_ssh_version,
            self._check_ssh_timeout,
            self._check_ssh_auth_retries,

            # Line Security (4)
            self._check_transport_input_ssh,
            self._check_exec_timeout_console,
            self._check_exec_timeout_vty,
            self._check_no_password_vty,

            # Disable Services (5)
            self._check_no_tcp_small_servers,
            self._check_no_udp_small_servers,
            self._check_no_ip_finger,
            self._check_no_ip_domain_lookup,
            self._check_no_service_config,

            # Enable Services (2)
            self._check_tcp_keepalives_in,
            self._check_tcp_keepalives_out,

            # Banner (3)
            self._check_banner_exec,
            self._check_banner_login,
            self._check_banner_motd,

            # Logging (3)
            self._check_logging_buffered,
            self._check_no_logging_console,
            self._check_service_timestamps_log,

            # SNMP Basic (1)
            self._check_snmp_secure,
        ]

        for check in checks:
            try:
                result = check()
                if result:
                    self.results.append(result)
            except Exception as e:
                self.results.append(SecurityCheck(
                    name=check.__name__.replace('_check_', '').replace('_', ' ').title(),
                    description="Ошибка при выполнении проверки",
                    status="ОШИБКА",
                    recommendation=f"Техническая ошибка: {str(e)}"
                ))

        return self.results

    # ========== AAA (6 проверок) ==========

    def _check_aaa_new_model(self) -> SecurityCheck:
        """Проверка 1: Включена ли AAA new-model"""
        has_aaa = 'aaa new-model' in self.config.lower()

        return SecurityCheck(
            name="AAA new-model",
            description="Проверка включения централизованной AAA",
            status="УСПЕШНО" if has_aaa else "НЕУДАЧА",
            recommendation="Включите AAA: 'aaa new-model'" if not has_aaa else "OK"
        )

    def _check_aaa_auth_login(self) -> SecurityCheck:
        """Проверка 2: Настроена ли AAA аутентификация для логина"""
        has_auth = re.search(r'aaa authentication login default', self.config, re.IGNORECASE) is not None

        return SecurityCheck(
            name="AAA authentication login",
            description="Проверка настройки AAA аутентификации при входе",
            status="УСПЕШНО" if has_auth else "НЕУДАЧА",
            recommendation="Настройте: 'aaa authentication login default local'" if not has_auth else "OK"
        )

    def _check_aaa_auth_enable(self) -> SecurityCheck:
        """Проверка 3: Настроена ли AAA аутентификация для enable"""
        has_auth = re.search(r'aaa authentication enable default', self.config, re.IGNORECASE) is not None

        return SecurityCheck(
            name="AAA authentication enable",
            description="Проверка настройки AAA аутентификации для привилегированного режима",
            status="УСПЕШНО" if has_auth else "НЕУДАЧА",
            recommendation="Настройте: 'aaa authentication enable default enable'" if not has_auth else "OK"
        )

    def _check_login_auth_console(self) -> SecurityCheck:
        """Проверка 4: Используется ли AAA для console"""
        pattern = r'line con 0.*?login authentication'
        has_auth = re.search(pattern, self.config, re.IGNORECASE | re.DOTALL) is not None

        return SecurityCheck(
            name="Login authentication (console)",
            description="Проверка использования AAA для консольного доступа",
            status="УСПЕШНО" if has_auth else "НЕУДАЧА",
            recommendation="Настройте на line con 0: 'login authentication default'" if not has_auth else "OK"
        )

    def _check_login_auth_vty(self) -> SecurityCheck:
        """Проверка 5: Используется ли AAA для VTY"""
        pattern = r'line vty.*?login authentication'
        has_auth = re.search(pattern, self.config, re.IGNORECASE | re.DOTALL) is not None

        return SecurityCheck(
            name="Login authentication (VTY)",
            description="Проверка использования AAA для удаленного доступа",
            status="УСПЕШНО" if has_auth else "НЕУДАЧА",
            recommendation="Настройте на line vty: 'login authentication default'" if not has_auth else "OK"
        )

    def _check_username_privilege(self) -> SecurityCheck:
        """Проверка 6: Имеют ли локальные пользователи privilege 1"""
        # Ищем всех пользователей
        users = re.findall(r'username (\S+)', self.config, re.IGNORECASE)

        if not users:
            return SecurityCheck(
                name="Username privilege 1",
                description="Проверка привилегий локальных пользователей",
                status="ПРЕДУПРЕЖДЕНИЕ",
                recommendation="Нет локальных пользователей. Если AAA настроен через сервер - OK"
            )

        # Проверяем привилегии
        high_priv_users = []
        for user in users:
            pattern = rf'username {user}.*?privilege\s+(\d+)'
            match = re.search(pattern, self.config, re.IGNORECASE)
            if match:
                priv = int(match.group(1))
                if priv == 15:
                    high_priv_users.append(user)
            else:
                # По умолчанию privilege 1
                pass

        if high_priv_users:
            return SecurityCheck(
                name="Username privilege 1",
                description="Проверка привилегий локальных пользователей",
                status="НЕУДАЧА",
                recommendation=f"Пользователи с privilege 15: {', '.join(high_priv_users)}. Установите privilege 1"
            )

        return SecurityCheck(
            name="Username privilege 1",
            description="Проверка привилегий локальных пользователей",
            status="УСПЕШНО",
            recommendation="OK"
        )

    # ========== Passwords (4 проверки) ==========

    def _check_enable_secret(self) -> SecurityCheck:
        """Проверка 7: Используется ли enable secret"""
        has_secret = 'enable secret' in self.config.lower()
        has_password = 'enable password' in self.config.lower()

        if has_secret:
            status = "УСПЕШНО"
            recommendation = "OK"
        elif has_password:
            status = "НЕУДАЧА"
            recommendation = "Замените 'enable password' на 'enable secret'"
        else:
            status = "НЕУДАЧА"
            recommendation = "Настройте 'enable secret <password>'"

        return SecurityCheck(
            name="Enable secret",
            description="Проверка использования безопасного пароля привилегированного режима",
            status=status,
            recommendation=recommendation
        )

    def _check_service_password_encryption(self) -> SecurityCheck:
        """Проверка 8: Включено ли шифрование паролей"""
        has_encryption = 'service password-encryption' in self.config.lower()

        return SecurityCheck(
            name="Service password-encryption",
            description="Проверка шифрования паролей в конфигурации",
            status="УСПЕШНО" if has_encryption else "НЕУДАЧА",
            recommendation="Включите: 'service password-encryption'" if not has_encryption else "OK"
        )

    def _check_username_secret(self) -> SecurityCheck:
        """Проверка 9: Используется ли username secret"""
        users_with_password = re.findall(r'username \S+ password', self.config, re.IGNORECASE)
        users_with_secret = re.findall(r'username \S+ secret', self.config, re.IGNORECASE)

        if users_with_password and not users_with_secret:
            return SecurityCheck(
                name="Username secret",
                description="Проверка использования безопасного хранения паролей пользователей",
                status="НЕУДАЧА",
                recommendation="Замените 'username ... password' на 'username ... secret'"
            )
        elif users_with_secret:
            return SecurityCheck(
                name="Username secret",
                description="Проверка использования безопасного хранения паролей пользователей",
                status="УСПЕШНО",
                recommendation="OK"
            )
        else:
            return SecurityCheck(
                name="Username secret",
                description="Проверка использования безопасного хранения паролей пользователей",
                status="ПРЕДУПРЕЖДЕНИЕ",
                recommendation="Нет локальных пользователей. Если AAA через сервер - OK"
            )

    def _check_login_retry_lockout(self) -> SecurityCheck:
        """Проверка 10: Настроена ли блокировка после неудачных попыток"""
        pattern = r'aaa local authentication attempts max-fail\s+(\d+)'
        match = re.search(pattern, self.config, re.IGNORECASE)

        if match:
            attempts = int(match.group(1))
            if attempts <= 5:
                return SecurityCheck(
                    name="Login retry lockout",
                    description="Проверка блокировки после неудачных попыток входа",
                    status="УСПЕШНО",
                    recommendation=f"OK (max-fail = {attempts})"
                )
            else:
                return SecurityCheck(
                    name="Login retry lockout",
                    description="Проверка блокировки после неудачных попыток входа",
                    status="ПРЕДУПРЕЖДЕНИЕ",
                    recommendation=f"Слишком много попыток ({attempts}). Рекомендуется 3-5"
                )
        else:
            return SecurityCheck(
                name="Login retry lockout",
                description="Проверка блокировки после неудачных попыток входа",
                status="НЕУДАЧА",
                recommendation="Настройте: 'aaa local authentication attempts max-fail 3'"
            )

    # ========== SSH (6 проверок) ==========

    def _check_hostname_configured(self) -> SecurityCheck:
        """Проверка 11: Настроен ли hostname"""
        match = re.search(r'^hostname\s+(\S+)', self.config, re.IGNORECASE | re.MULTILINE)

        if match:
            hostname = match.group(1)
            if hostname.lower() == 'router':
                return SecurityCheck(
                    name="Hostname configured",
                    description="Проверка настройки имени устройства",
                    status="ПРЕДУПРЕЖДЕНИЕ",
                    recommendation="Замените стандартный hostname 'Router' на уникальное имя"
                )
            return SecurityCheck(
                name="Hostname configured",
                description="Проверка настройки имени устройства",
                status="УСПЕШНО",
                recommendation=f"OK (hostname: {hostname})"
            )
        else:
            return SecurityCheck(
                name="Hostname configured",
                description="Проверка настройки имени устройства",
                status="НЕУДАЧА",
                recommendation="Настройте hostname: 'hostname <имя>'"
            )

    def _check_ip_domain_name(self) -> SecurityCheck:
        """Проверка 12: Настроен ли домен"""
        has_domain = re.search(r'ip domain-?name\s+\S+', self.config, re.IGNORECASE) is not None

        return SecurityCheck(
            name="IP domain-name",
            description="Проверка настройки доменного имени (требуется для SSH)",
            status="УСПЕШНО" if has_domain else "НЕУДАЧА",
            recommendation="Настройте: 'ip domain-name <домен>'" if not has_domain else "OK"
        )

    def _check_rsa_modulus(self) -> SecurityCheck:
        """Проверка 13: Сгенерирован ли RSA ключ достаточной длины"""
        # Проверяем наличие crypto key
        has_crypto = 'crypto key generate rsa' in self.config.lower()

        if not has_crypto:
            return SecurityCheck(
                name="RSA modulus ≥ 2048",
                description="Проверка наличия RSA ключа для SSH",
                status="НЕУДАЧА",
                recommendation="Сгенерируйте RSA ключ: 'crypto key generate rsa modulus 2048'"
            )

        # Ищем modulus
        match = re.search(r'modulus\s+(\d+)', self.config, re.IGNORECASE)
        if match:
            modulus = int(match.group(1))
            if modulus >= 2048:
                return SecurityCheck(
                    name="RSA modulus ≥ 2048",
                    description="Проверка длины RSA ключа",
                    status="УСПЕШНО",
                    recommendation=f"OK (modulus = {modulus})"
                )
            else:
                return SecurityCheck(
                    name="RSA modulus ≥ 2048",
                    description="Проверка длины RSA ключа",
                    status="НЕУДАЧА",
                    recommendation=f"Увеличьте modulus до 2048 (сейчас {modulus})"
                )

        return SecurityCheck(
            name="RSA modulus ≥ 2048",
            description="Проверка длины RSA ключа",
            status="ПРЕДУПРЕЖДЕНИЕ",
            recommendation="Не удалось определить длину ключа. Убедитесь, что modulus ≥ 2048"
        )

    def _check_ssh_version(self) -> SecurityCheck:
        """Проверка 14: Используется ли SSH version 2"""
        has_version = re.search(r'ip ssh version\s+2', self.config, re.IGNORECASE) is not None

        return SecurityCheck(
            name="SSH version 2",
            description="Проверка использования SSH версии 2",
            status="УСПЕШНО" if has_version else "НЕУДАЧА",
            recommendation="Включите SSH v2: 'ip ssh version 2'" if not has_version else "OK"
        )

    def _check_ssh_timeout(self) -> SecurityCheck:
        """Проверка 15: Настроен ли SSH timeout"""
        match = re.search(r'ip ssh time-?out\s+(\d+)', self.config, re.IGNORECASE)

        if match:
            timeout = int(match.group(1))
            if timeout <= 120:
                return SecurityCheck(
                    name="SSH timeout",
                    description="Проверка таймаута SSH сессий",
                    status="УСПЕШНО",
                    recommendation=f"OK (timeout = {timeout} сек)"
                )
            else:
                return SecurityCheck(
                    name="SSH timeout",
                    description="Проверка таймаута SSH сессий",
                    status="ПРЕДУПРЕЖДЕНИЕ",
                    recommendation=f"Слишком большой timeout ({timeout} сек). Рекомендуется ≤ 120"
                )
        else:
            return SecurityCheck(
                name="SSH timeout",
                description="Проверка таймаута SSH сессий",
                status="НЕУДАЧА",
                recommendation="Настройте: 'ip ssh time-out 60'"
            )

    def _check_ssh_auth_retries(self) -> SecurityCheck:
        """Проверка 16: Настроено ли ограничение попыток SSH"""
        match = re.search(r'ip ssh authentication-?retries\s+(\d+)', self.config, re.IGNORECASE)

        if match:
            retries = int(match.group(1))
            if retries <= 5:
                return SecurityCheck(
                    name="SSH authentication retries",
                    description="Проверка ограничения попыток аутентификации SSH",
                    status="УСПЕШНО",
                    recommendation=f"OK (retries = {retries})"
                )
            else:
                return SecurityCheck(
                    name="SSH authentication retries",
                    description="Проверка ограничения попыток аутентификации SSH",
                    status="ПРЕДУПРЕЖДЕНИЕ",
                    recommendation=f"Слишком много попыток ({retries}). Рекомендуется ≤ 5"
                )
        else:
            return SecurityCheck(
                name="SSH authentication retries",
                description="Проверка ограничения попыток аутентификации SSH",
                status="НЕУДАЧА",
                recommendation="Настройте: 'ip ssh authentication-retries 3'"
            )

    # ========== Line Security (4 проверки) ==========

    def _check_transport_input_ssh(self) -> SecurityCheck:
        """Проверка 17: Разрешен ли только SSH на VTY"""
        # Ищем секции line vty
        vty_sections = re.findall(r'line vty.*?(?=^line|^!|$)', self.config, re.IGNORECASE | re.DOTALL | re.MULTILINE)

        if not vty_sections:
            return SecurityCheck(
                name="Transport input SSH",
                description="Проверка использования SSH для удаленного доступа",
                status="ПРЕДУПРЕЖДЕНИЕ",
                recommendation="Не найдены VTY линии"
            )

        has_telnet = False
        has_ssh = False

        for section in vty_sections:
            if 'transport input telnet' in section.lower():
                has_telnet = True
            if 'transport input ssh' in section.lower():
                has_ssh = True

        if has_telnet:
            return SecurityCheck(
                name="Transport input SSH",
                description="Проверка использования SSH для удаленного доступа",
                status="НЕУДАЧА",
                recommendation="Обнаружен Telnet! Замените на 'transport input ssh'"
            )
        elif has_ssh:
            return SecurityCheck(
                name="Transport input SSH",
                description="Проверка использования SSH для удаленного доступа",
                status="УСПЕШНО",
                recommendation="OK"
            )
        else:
            return SecurityCheck(
                name="Transport input SSH",
                description="Проверка использования SSH для удаленного доступа",
                status="НЕУДАЧА",
                recommendation="Настройте на VTY: 'transport input ssh'"
            )

    def _check_exec_timeout_console(self) -> SecurityCheck:
        """Проверка 18: Настроен ли exec-timeout на console"""
        pattern = r'line con 0.*?exec-timeout\s+(\d+)\s+(\d+)'
        match = re.search(pattern, self.config, re.IGNORECASE | re.DOTALL)

        if match:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            total_seconds = minutes * 60 + seconds

            if total_seconds <= 600:  # 10 минут
                return SecurityCheck(
                    name="EXEC timeout (console)",
                    description="Проверка автоматического выхода при бездействии на консоли",
                    status="УСПЕШНО",
                    recommendation=f"OK ({minutes} мин {seconds} сек)"
                )
            else:
                return SecurityCheck(
                    name="EXEC timeout (console)",
                    description="Проверка автоматического выхода при бездействии на консоли",
                    status="ПРЕДУПРЕЖДЕНИЕ",
                    recommendation=f"Слишком большой timeout ({minutes} мин). Рекомендуется ≤ 10 мин"
                )
        else:
            return SecurityCheck(
                name="EXEC timeout (console)",
                description="Проверка автоматического выхода при бездействии на консоли",
                status="НЕУДАЧА",
                recommendation="Настройте на line con 0: 'exec-timeout 10 0'"
            )

    def _check_exec_timeout_vty(self) -> SecurityCheck:
        """Проверка 19: Настроен ли exec-timeout на VTY"""
        pattern = r'line vty.*?exec-timeout\s+(\d+)\s+(\d+)'
        match = re.search(pattern, self.config, re.IGNORECASE | re.DOTALL)

        if match:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            total_seconds = minutes * 60 + seconds

            if total_seconds <= 600:
                return SecurityCheck(
                    name="EXEC timeout (VTY)",
                    description="Проверка автоматического выхода при бездействии на VTY",
                    status="УСПЕШНО",
                    recommendation=f"OK ({minutes} мин {seconds} сек)"
                )
            else:
                return SecurityCheck(
                    name="EXEC timeout (VTY)",
                    description="Проверка автоматического выхода при бездействии на VTY",
                    status="ПРЕДУПРЕЖДЕНИЕ",
                    recommendation=f"Слишком большой timeout ({minutes} мин). Рекомендуется ≤ 10 мин"
                )
        else:
            return SecurityCheck(
                name="EXEC timeout (VTY)",
                description="Проверка автоматического выхода при бездействии на VTY",
                status="НЕУДАЧА",
                recommendation="Настройте на line vty: 'exec-timeout 10 0'"
            )

    def _check_no_password_vty(self) -> SecurityCheck:
        """Проверка 20: Нет ли статических паролей на VTY"""
        vty_sections = re.findall(r'line vty.*?(?=^line|^!|$)', self.config, re.IGNORECASE | re.DOTALL | re.MULTILINE)

        has_password = False
        for section in vty_sections:
            if re.search(r'^\s*password\s+\S+', section, re.MULTILINE):
                has_password = True
                break

        if has_password:
            return SecurityCheck(
                name="No password on VTY",
                description="Проверка отсутствия статических паролей на VTY",
                status="НЕУДАЧА",
                recommendation="Удалите 'password' с VTY. Используйте AAA аутентификацию"
            )
        else:
            return SecurityCheck(
                name="No password on VTY",
                description="Проверка отсутствия статических паролей на VTY",
                status="УСПЕШНО",
                recommendation="OK"
            )

    # ========== Disable Services (5 проверок) ==========

    def _check_no_tcp_small_servers(self) -> SecurityCheck:
        """Проверка 21: Отключены ли TCP small servers"""
        has_no = 'no service tcp-small-servers' in self.config.lower()
        has_yes = re.search(r'^service tcp-small-servers', self.config, re.IGNORECASE | re.MULTILINE) is not None

        if has_no or not has_yes:
            return SecurityCheck(
                name="No TCP small servers",
                description="Проверка отключения малых TCP-серверов",
                status="УСПЕШНО",
                recommendation="OK"
            )
        else:
            return SecurityCheck(
                name="No TCP small servers",
                description="Проверка отключения малых TCP-серверов",
                status="НЕУДАЧА",
                recommendation="Отключите: 'no service tcp-small-servers'"
            )

    def _check_no_udp_small_servers(self) -> SecurityCheck:
        """Проверка 22: Отключены ли UDP small servers"""
        has_no = 'no service udp-small-servers' in self.config.lower()
        has_yes = re.search(r'^service udp-small-servers', self.config, re.IGNORECASE | re.MULTILINE) is not None

        if has_no or not has_yes:
            return SecurityCheck(
                name="No UDP small servers",
                description="Проверка отключения малых UDP-серверов",
                status="УСПЕШНО",
                recommendation="OK"
            )
        else:
            return SecurityCheck(
                name="No UDP small servers",
                description="Проверка отключения малых UDP-серверов",
                status="НЕУДАЧА",
                recommendation="Отключите: 'no service udp-small-servers'"
            )

    def _check_no_ip_finger(self) -> SecurityCheck:
        """Проверка 23: Отключен ли Finger"""
        has_no = 'no ip finger' in self.config.lower()
        has_yes = re.search(r'^ip finger', self.config, re.IGNORECASE | re.MULTILINE) is not None

        if has_no or not has_yes:
            return SecurityCheck(
                name="No IP finger",
                description="Проверка отключения сервиса Finger",
                status="УСПЕШНО",
                recommendation="OK"
            )
        else:
            return SecurityCheck(
                name="No IP finger",
                description="Проверка отключения сервиса Finger",
                status="НЕУДАЧА",
                recommendation="Отключите: 'no ip finger'"
            )

    def _check_no_ip_domain_lookup(self) -> SecurityCheck:
        """Проверка 24: Отключен ли DNS lookup"""
        has_no = 'no ip domain-lookup' in self.config.lower()

        return SecurityCheck(
            name="No IP domain-lookup",
            description="Проверка отключения DNS-запросов",
            status="УСПЕШНО" if has_no else "НЕУДАЧА",
            recommendation="Отключите: 'no ip domain-lookup'" if not has_no else "OK"
        )

    def _check_no_service_config(self) -> SecurityCheck:
        """Проверка 25: Отключена ли загрузка конфигурации по сети"""
        has_no = 'no service config' in self.config.lower()

        return SecurityCheck(
            name="No service config",
            description="Проверка отключения загрузки конфигурации по TFTP",
            status="УСПЕШНО" if has_no else "НЕУДАЧА",
            recommendation="Отключите: 'no service config'" if not has_no else "OK"
        )

    # ========== Enable Services (2 проверки) ==========

    def _check_tcp_keepalives_in(self) -> SecurityCheck:
        """Проверка 26: Включены ли TCP keepalives для входящих"""
        has_yes = 'service tcp-keepalives-in' in self.config.lower()

        return SecurityCheck(
            name="TCP keepalives in",
            description="Проверка включения TCP keepalive для входящих соединений",
            status="УСПЕШНО" if has_yes else "НЕУДАЧА",
            recommendation="Включите: 'service tcp-keepalives-in'" if not has_yes else "OK"
        )

    def _check_tcp_keepalives_out(self) -> SecurityCheck:
        """Проверка 27: Включены ли TCP keepalives для исходящих"""
        has_yes = 'service tcp-keepalives-out' in self.config.lower()

        return SecurityCheck(
            name="TCP keepalives out",
            description="Проверка включения TCP keepalive для исходящих соединений",
            status="УСПЕШНО" if has_yes else "НЕУДАЧА",
            recommendation="Включите: 'service tcp-keepalives-out'" if not has_yes else "OK"
        )

    # ========== Banner (3 проверки) ==========

    def _check_banner_exec(self) -> SecurityCheck:
        """Проверка 28: Настроен ли banner exec"""
        has_banner = re.search(r'^banner exec', self.config, re.IGNORECASE | re.MULTILINE) is not None

        return SecurityCheck(
            name="Banner exec",
            description="Проверка наличия баннера после входа",
            status="УСПЕШНО" if has_banner else "НЕУДАЧА",
            recommendation="Настройте: 'banner exec ^C ... ^C'" if not has_banner else "OK"
        )

    def _check_banner_login(self) -> SecurityCheck:
        """Проверка 29: Настроен ли banner login"""
        has_banner = re.search(r'^banner login', self.config, re.IGNORECASE | re.MULTILINE) is not None

        return SecurityCheck(
            name="Banner login",
            description="Проверка наличия баннера при входе",
            status="УСПЕШНО" if has_banner else "НЕУДАЧА",
            recommendation="Настройте: 'banner login ^C ... ^C'" if not has_banner else "OK"
        )

    def _check_banner_motd(self) -> SecurityCheck:
        """Проверка 30: Настроен ли banner motd"""
        has_banner = re.search(r'^banner motd', self.config, re.IGNORECASE | re.MULTILINE) is not None

        return SecurityCheck(
            name="Banner motd",
            description="Проверка наличия баннера дня",
            status="УСПЕШНО" if has_banner else "НЕУДАЧА",
            recommendation="Настройте: 'banner motd ^C ... ^C'" if not has_banner else "OK"
        )

    # ========== Logging (3 проверки) ==========

    def _check_logging_buffered(self) -> SecurityCheck:
        """Проверка 31: Настроено ли буферизованное логирование"""
        match = re.search(r'logging buffered(?:\s+(\d+))?', self.config, re.IGNORECASE)

        if match:
            size = match.group(1)
            if size:
                size_int = int(size)
                if size_int >= 16384:
                    return SecurityCheck(
                        name="Logging buffered",
                        description="Проверка настройки локального буфера логов",
                        status="УСПЕШНО",
                        recommendation=f"OK (размер = {size_int} байт)"
                    )
                else:
                    return SecurityCheck(
                        name="Logging buffered",
                        description="Проверка настройки локального буфера логов",
                        status="ПРЕДУПРЕЖДЕНИЕ",
                        recommendation=f"Увеличьте буфер до 16384+ (сейчас {size_int})"
                    )
            else:
                return SecurityCheck(
                    name="Logging buffered",
                    description="Проверка настройки локального буфера логов",
                    status="УСПЕШНО",
                    recommendation="OK (используется размер по умолчанию)"
                )
        else:
            return SecurityCheck(
                name="Logging buffered",
                description="Проверка настройки локального буфера логов",
                status="НЕУДАЧА",
                recommendation="Настройте: 'logging buffered 16384'"
            )

    def _check_no_logging_console(self) -> SecurityCheck:
        """Проверка 32: Отключено ли логирование на консоль"""
        has_no = 'no logging console' in self.config.lower()

        return SecurityCheck(
            name="No logging console",
            description="Проверка отключения логирования на консоль",
            status="УСПЕШНО" if has_no else "ПРЕДУПРЕЖДЕНИЕ",
            recommendation="Отключите: 'no logging console' (снижает нагрузку CPU)" if not has_no else "OK"
        )

    def _check_service_timestamps_log(self) -> SecurityCheck:
        """Проверка 33: Настроены ли временные метки для логов"""
        has_timestamps = re.search(r'service timestamps log datetime', self.config, re.IGNORECASE) is not None

        return SecurityCheck(
            name="Service timestamps log",
            description="Проверка добавления временных меток в логи",
            status="УСПЕШНО" if has_timestamps else "НЕУДАЧА",
            recommendation="Включите: 'service timestamps log datetime msec'" if not has_timestamps else "OK"
        )

    # ========== SNMP Basic (1 проверка) ==========

    def _check_snmp_secure(self) -> SecurityCheck:
        """Проверка 34: Безопасность SNMP"""
        has_snmp_server = 'snmp-server' in self.config.lower()

        # Если SNMP отключен - OK
        if not has_snmp_server or 'no snmp-server' in self.config.lower():
            return SecurityCheck(
                name="SNMP secure",
                description="Проверка безопасности SNMP",
                status="УСПЕШНО",
                recommendation="SNMP отключен - OK"
            )

        # Проверяем community строки
        has_public = re.search(r'snmp-server community\s+public', self.config, re.IGNORECASE) is not None
        has_private = re.search(r'snmp-server community\s+private', self.config, re.IGNORECASE) is not None
        has_rw = re.search(r'snmp-server community\s+\S+\s+RW', self.config, re.IGNORECASE) is not None

        issues = []
        if has_public:
            issues.append("public community")
        if has_private:
            issues.append("private community")
        if has_rw:
            issues.append("RW доступ")

        if issues:
            return SecurityCheck(
                name="SNMP secure",
                description="Проверка безопасности SNMP",
                status="НЕУДАЧА",
                recommendation=f"Обнаружены проблемы: {', '.join(issues)}. Отключите или защитите SNMP"
            )

        # Проверяем SNMPv3
        has_snmpv3 = re.search(r'snmp-server group.*v3', self.config, re.IGNORECASE) is not None

        if has_snmpv3:
            return SecurityCheck(
                name="SNMP secure",
                description="Проверка безопасности SNMP",
                status="УСПЕШНО",
                recommendation="OK (используется SNMPv3)"
            )
        else:
            return SecurityCheck(
                name="SNMP secure",
                description="Проверка безопасности SNMP",
                status="ПРЕДУПРЕЖДЕНИЕ",
                recommendation="Рекомендуется использовать SNMPv3 или отключить SNMP"
            )

    # ========== Генерация отчета ==========

    def generate_report(self) -> str:
        """Генерирует отчет о проверке"""
        report = []
        report.append("=" * 70)
        report.append(" CISCO АНАЛИЗАТОР БЕЗОПАСНОСТИ - УНИВЕРСАЛЬНЫЙ ПРОФИЛЬ")
        report.append("=" * 70)
        report.append(f"Дата анализа: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")
        report.append("")

        # Статистика
        status_counts = {"УСПЕШНО": 0, "НЕУДАЧА": 0, "ПРЕДУПРЕЖДЕНИЕ": 0, "ОШИБКА": 0}

        for result in self.results:
            status_counts[result.status] += 1

        report.append(f"СТАТИСТИКА (Всего проверок: {len(self.results)}):")
        report.append(f"  ✅ УСПЕШНО:          {status_counts['УСПЕШНО']}")
        report.append(f"  ❌ НЕУДАЧА:           {status_counts['НЕУДАЧА']}")
        report.append(f"  ⚠️  ПРЕДУПРЕЖДЕНИЕ:    {status_counts['ПРЕДУПРЕЖДЕНИЕ']}")
        report.append(f"  ❓ ОШИБКА:            {status_counts['ОШИБКА']}")

        # Оценка безопасности
        score = (status_counts['УСПЕШНО'] * 2 + status_counts['ПРЕДУПРЕЖДЕНИЕ']) / (len(self.results) * 2)
        percentage = score * 100

        report.append("")
        report.append(f"ОЦЕНКА БЕЗОПАСНОСТИ: {percentage:.1f}%")

        if percentage >= 80:
            rating = "ОТЛИЧНО 🏆"
        elif percentage >= 60:
            rating = "ХОРОШО 👍"
        elif percentage >= 40:
            rating = "УДОВЛЕТВОРИТЕЛЬНО 👌"
        elif percentage >= 20:
            rating = "ПЛОХО ⚠️"
        else:
            rating = "КРИТИЧЕСКИ 🚨"

        report.append(f"Рейтинг: {rating}")
        report.append("")
        report.append("=" * 70)
        report.append(" ПОДРОБНЫЕ РЕЗУЛЬТАТЫ:")
        report.append("=" * 70)

        for i, result in enumerate(self.results, 1):
            status_emoji = {
                "УСПЕШНО": "✅",
                "НЕУДАЧА": "❌",
                "ПРЕДУПРЕЖДЕНИЕ": "⚠️",
                "ОШИБКА": "❓"
            }.get(result.status, "•")

            report.append(f"\n{i}. {status_emoji} {result.name}")
            report.append(f"   📝 Описание: {result.description}")
            report.append(f"   📊 Статус: {result.status}")
            report.append(f"   💡 Рекомендация: {result.recommendation}")

        return '\n'.join(report)