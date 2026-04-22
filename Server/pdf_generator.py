# server/pdf_generator.py
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import datetime
import os
import io
import matplotlib.pyplot as plt

# Настройка matplotlib для работы без GUI
plt.switch_backend('Agg')


class PDFReportGenerator:
    """Генератор PDF отчетов по результатам аудита"""

    def __init__(self):
        # Регистрируем шрифты с поддержкой кириллицы
        self.register_fonts()
        # Настраиваем matplotlib для поддержки кириллицы
        self.setup_matplotlib()

    def register_fonts(self):
        """Регистрирует шрифты для поддержки кириллицы"""
        try:
            font_paths = {
                'arial': 'C:/Windows/Fonts/arial.ttf',
                'arialbd': 'C:/Windows/Fonts/arialbd.ttf',
            }

            if os.path.exists(font_paths['arial']):
                pdfmetrics.registerFont(TTFont('Arial', font_paths['arial']))
                pdfmetrics.registerFont(TTFont('Arial-Bold', font_paths['arialbd']))
                self.default_font = 'Arial'
                self.default_font_bold = 'Arial-Bold'
            else:
                self.default_font = 'Helvetica'
                self.default_font_bold = 'Helvetica-Bold'

        except Exception as e:
            print(f"Ошибка регистрации шрифтов: {e}")
            self.default_font = 'Helvetica'
            self.default_font_bold = 'Helvetica-Bold'

    def setup_matplotlib(self):
        """Настраивает matplotlib для поддержки кириллицы"""
        try:
            plt.rcParams['font.family'] = 'Arial'
        except:
            pass

    def create_pie_chart(self, success, failed, warning, error):
        """
        Создает круговую диаграмму (пирог) распределения статусов проверок

        Returns:
            io.BytesIO: буфер с PNG изображением
        """
        labels = ['УСПЕШНО', 'НЕУДАЧА', 'ПРЕДУПРЕЖДЕНИЕ', 'ОШИБКА']
        sizes = [success, failed, warning, error]
        colors_list = ['#4CAF50', '#F44336', '#FFC107', '#9E9E9E']
        explode = (0.02, 0.02, 0.02, 0.02)

        # Фильтруем нулевые значения
        filtered_data = [(l, s, c) for l, s, c in zip(labels, sizes, colors_list) if s > 0]
        if not filtered_data:
            return None

        labels = [d[0] for d in filtered_data]
        sizes = [d[1] for d in filtered_data]
        colors_list = [d[2] for d in filtered_data]

        fig, ax = plt.subplots(figsize=(8, 6))

        wedges, texts, autotexts = ax.pie(
            sizes,
            labels=labels,
            colors=colors_list,
            autopct=lambda pct: f'{pct:.1f}%' if pct > 3 else '',
            startangle=90,
            explode=explode[:len(sizes)] if len(sizes) <= len(explode) else None,
            textprops={'fontsize': 12, 'fontweight': 'bold'}
        )

        # Настраиваем цвета текста
        for autotext in autotexts:
            autotext.set_color('white')
            autotext.set_fontsize(11)
            autotext.set_fontweight('bold')

        ax.set_title('РАСПРЕДЕЛЕНИЕ СТАТУСОВ ПРОВЕРОК', fontsize=14, fontweight='bold', pad=20)

        # Добавляем легенду
        ax.legend(wedges, labels, loc='lower center', bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=10)

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white')
        plt.close(fig)
        buf.seek(0)

        return buf

    def create_bar_chart(self, devices_data):
        """
        Создает столбчатую диаграмму оценок безопасности по устройствам

        Args:
            devices_data: список кортежей (имя_устройства, оценка)

        Returns:
            io.BytesIO: буфер с PNG изображением
        """
        if not devices_data:
            return None

        names = [d[0] for d in devices_data]
        scores = [d[1] for d in devices_data]

        # Определяем цвета в зависимости от оценки
        bar_colors = []
        for score in scores:
            if score >= 80:
                bar_colors.append('#4CAF50')
            elif score >= 60:
                bar_colors.append('#8BC34A')
            elif score >= 40:
                bar_colors.append('#FFC107')
            elif score >= 20:
                bar_colors.append('#FF9800')
            else:
                bar_colors.append('#F44336')

        fig, ax = plt.subplots(figsize=(10, max(4, len(names) * 0.8)))

        bars = ax.barh(names, scores, color=bar_colors, edgecolor='black', linewidth=0.5)

        # Добавляем значения на столбцы
        for bar, score in zip(bars, scores):
            width = bar.get_width()
            ax.text(
                width + 1, bar.get_y() + bar.get_height() / 2,
                f'{score:.1f}%',
                va='center', ha='left',
                fontsize=11, fontweight='bold'
            )

        ax.set_xlabel('Оценка безопасности (%)', fontsize=12, fontweight='bold')
        ax.set_title('ОЦЕНКА БЕЗОПАСНОСТИ ПО УСТРОЙСТВАМ', fontsize=14, fontweight='bold', pad=20)
        ax.set_xlim(0, 105)
        ax.grid(axis='x', linestyle='--', alpha=0.5)

        # Инвертируем ось Y, чтобы первое устройство было сверху
        ax.invert_yaxis()

        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight', facecolor='white')
        plt.close(fig)
        buf.seek(0)

        return buf

    def generate_report(self, report_data, output_path=None):
        """
        Генерирует PDF отчет

        Args:
            report_data: словарь с данными для отчета
            output_path: путь для сохранения (если None - генерируется автоматически)

        Returns:
            str: путь к сохраненному файлу
        """
        if output_path is None:
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"отчет_безопасности_{timestamp}.pdf"

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=1.5 * cm,
            leftMargin=1.5 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm
        )

        styles = getSampleStyleSheet()

        styles['Title'].fontName = self.default_font_bold
        styles['Title'].fontSize = 18
        styles['Title'].spaceAfter = 0.5 * cm

        styles['Heading1'].fontName = self.default_font_bold
        styles['Heading1'].fontSize = 14
        styles['Heading1'].spaceAfter = 0.3 * cm

        styles['Heading2'].fontName = self.default_font_bold
        styles['Heading2'].fontSize = 12
        styles['Heading2'].spaceAfter = 0.2 * cm

        styles['Normal'].fontName = self.default_font
        styles['Normal'].fontSize = 10

        cell_style = ParagraphStyle(
            'CellStyle',
            parent=styles['Normal'],
            fontName=self.default_font,
            fontSize=8,
            leading=10,
            alignment=0,
            wordWrap='CJK'
        )

        content = []

        # Заголовок
        content.append(Paragraph("ОТЧЕТ ПО БЕЗОПАСНОСТИ УСТРОЙСТВ", styles['Title']))
        content.append(Spacer(1, 0.5 * cm))

        # Дата
        current_date = datetime.datetime.now().strftime('%d.%m.%Y %H:%M')
        content.append(Paragraph(f"Дата формирования: {current_date}", styles['Normal']))
        content.append(Spacer(1, 1 * cm))

        # Общая статистика
        if 'summary' in report_data:
            content.append(Paragraph("ОБЩАЯ СТАТИСТИКА", styles['Heading1']))
            content.append(Spacer(1, 0.3 * cm))

            summary = report_data['summary']

            stats_data = [
                ["Всего устройств:", str(summary.get('total_devices', 0))],
                ["Всего проверок:", str(summary.get('total_checks', 0))],
                ["УСПЕШНО:", str(summary.get('success', 0))],
                ["НЕУДАЧА:", str(summary.get('failed', 0))],
                ["ПРЕДУПРЕЖДЕНИЕ:", str(summary.get('warning', 0))],
                ["ОШИБКА:", str(summary.get('error', 0))],
            ]

            stats_table = Table(stats_data, colWidths=[5 * cm, 3 * cm])
            stats_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), self.default_font),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ]))

            content.append(stats_table)
            content.append(Spacer(1, 0.5 * cm))

            # Оценка безопасности
            score = summary.get('score', 0)

            content.append(Paragraph("ОЦЕНКА БЕЗОПАСНОСТИ:", styles['Heading2']))

            score_style = ParagraphStyle(
                'ScoreStyle',
                parent=styles['Normal'],
                fontName=self.default_font_bold,
                fontSize=24,
                alignment=1,
                spaceAfter=0.3 * cm
            )
            content.append(Paragraph(f"{score:.1f}%", score_style))
            content.append(Spacer(1, 0.3 * cm))

            if score >= 80:
                rating = "ОТЛИЧНО"
            elif score >= 60:
                rating = "ХОРОШО"
            elif score >= 40:
                rating = "УДОВЛЕТВОРИТЕЛЬНО"
            elif score >= 20:
                rating = "ПЛОХО"
            else:
                rating = "КРИТИЧЕСКИ"

            rating_style = ParagraphStyle(
                'RatingStyle',
                parent=styles['Normal'],
                fontName=self.default_font_bold,
                fontSize=14,
                alignment=1,
                textColor=colors.black,
                spaceBefore=0.2 * cm
            )
            content.append(Paragraph(rating, rating_style))
            content.append(Spacer(1, 0.5 * cm))

            # ========== ПИРОГ (PIE CHART) ==========
            pie_buf = self.create_pie_chart(
                summary.get('success', 0),
                summary.get('failed', 0),
                summary.get('warning', 0),
                summary.get('error', 0)
            )

            if pie_buf:
                img = Image(pie_buf, width=14 * cm, height=10 * cm)
                content.append(img)
                content.append(Spacer(1, 0.5 * cm))

            # ========== СТОЛБЧАТАЯ ДИАГРАММА ПО УСТРОЙСТВАМ ==========
            if 'devices' in report_data and report_data['devices']:
                devices_scores = []
                for device in report_data['devices']:
                    total = sum(device['stats'].values())
                    if total > 0:
                        device_score = (device['stats']['success'] * 2 + device['stats']['warning']) / (total * 2) * 100
                        devices_scores.append((device['device_name'], device_score))

                if devices_scores:
                    # Сортируем по оценке (от худших к лучшим)
                    devices_scores.sort(key=lambda x: x[1])

                    bar_buf = self.create_bar_chart(devices_scores)
                    if bar_buf:
                        content.append(Spacer(1, 0.5 * cm))
                        img = Image(bar_buf, width=16 * cm, height=max(5, len(devices_scores) * 1.2) * cm)
                        content.append(img)
                        content.append(Spacer(1, 0.5 * cm))

        # Результаты по устройствам
        if 'devices' in report_data:
            content.append(Paragraph("ДЕТАЛЬНЫЕ РЕЗУЛЬТАТЫ ПО УСТРОЙСТВАМ", styles['Heading1']))
            content.append(Spacer(1, 0.5 * cm))

            for device in report_data['devices']:
                # Название устройства
                device_header = f"УСТРОЙСТВО: {device['device_name']} ({device['ip_address']})"
                content.append(Paragraph(device_header, styles['Heading2']))
                content.append(Spacer(1, 0.2 * cm))

                # Статистика по устройству
                if 'stats' in device:
                    stats = device['stats']
                    stats_line = f"УСПЕШНО: {stats.get('success', 0)}  НЕУДАЧА: {stats.get('failed', 0)}  ПРЕДУПРЕЖДЕНИЕ: {stats.get('warning', 0)}  ОШИБКА: {stats.get('error', 0)}"
                    content.append(Paragraph(stats_line, styles['Normal']))
                    content.append(Spacer(1, 0.3 * cm))

                # Таблица с проверками
                table_data = []

                header_para = Paragraph("№", cell_style)
                name_para = Paragraph("Проверка", cell_style)
                status_para = Paragraph("Статус", cell_style)
                rec_para = Paragraph("Рекомендация", cell_style)
                table_data.append([header_para, name_para, status_para, rec_para])

                for i, check in enumerate(device.get('checks', []), 1):
                    status = check['status']

                    num_para = Paragraph(str(i), cell_style)
                    name_para = Paragraph(check['name'], cell_style)
                    status_para = Paragraph(status, cell_style)

                    rec_text = check.get('recommendation', '')
                    if not rec_text or rec_text == 'OK':
                        rec_text = '—'

                    rec_para = Paragraph(rec_text, cell_style)
                    table_data.append([num_para, name_para, status_para, rec_para])

                if len(table_data) > 1:
                    col_widths = [0.7 * cm, 4 * cm, 3.3 * cm, 7 * cm]

                    table = Table(table_data, colWidths=col_widths, repeatRows=0)
                    table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('FONTNAME', (0, 0), (-1, 0), self.default_font_bold),
                        ('FONTSIZE', (0, 0), (-1, 0), 9),
                        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                        ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),

                        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                        ('FONTNAME', (0, 1), (-1, -1), self.default_font),
                        ('FONTSIZE', (0, 1), (-1, -1), 8),
                        ('ALIGN', (0, 1), (0, -1), 'CENTER'),
                        ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                        ('ALIGN', (2, 1), (2, -1), 'CENTER'),
                        ('ALIGN', (3, 1), (3, -1), 'LEFT'),
                        ('VALIGN', (0, 1), (-1, -1), 'TOP'),

                        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),

                        ('TOPPADDING', (0, 1), (-1, -1), 4),
                        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
                        ('LEFTPADDING', (0, 1), (-1, -1), 4),
                        ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                    ]))

                    content.append(table)
                    content.append(Spacer(1, 0.7 * cm))

        try:
            doc.build(content)
            return output_path
        except Exception as e:
            raise Exception(f"Ошибка при построении PDF: {str(e)}")


def prepare_report_data_from_db(results, devices_info=None):
    """
    Подготавливает данные из БД для генерации отчета
    Берет ТОЛЬКО ПОСЛЕДНИЙ АУДИТ для каждого устройства
    """
    print(f"[PDF] Получено результатов из БД: {len(results)}")

    report_data = {
        'summary': {
            'total_devices': 0,
            'total_checks': 0,
            'success': 0,
            'failed': 0,
            'warning': 0,
            'error': 0,
            'score': 0
        },
        'devices': []
    }

    if not results:
        return report_data

    # Группируем по устройствам и округляем даты до секунд
    devices_dict = {}

    for row in results:
        device_name = row['device_name']

        audit_date = row['audit_date']
        if hasattr(audit_date, 'strftime'):
            audit_date_str = audit_date.strftime('%Y-%m-%d %H:%M:%S')
        else:
            audit_date_str = str(audit_date)
            if '.' in audit_date_str:
                audit_date_str = audit_date_str.split('.')[0]

        key = f"{device_name}_{audit_date_str}"

        if key not in devices_dict:
            devices_dict[key] = {
                'device_name': device_name,
                'ip_address': row['ip_address'],
                'audit_date': audit_date_str,
                'checks': []
            }

        devices_dict[key]['checks'].append({
            'name': row['check_name'],
            'description': row.get('check_description', ''),
            'status': row['status'],
            'recommendation': row.get('recommendation', '')
        })

    print(f"[PDF] Сгруппировано аудитов: {len(devices_dict)}")

    # Для каждого устройства находим последний аудит
    latest_audits = {}

    for key, data in devices_dict.items():
        device_name = data['device_name']
        audit_date = data['audit_date']

        if device_name not in latest_audits:
            latest_audits[device_name] = data
        elif audit_date > latest_audits[device_name]['audit_date']:
            latest_audits[device_name] = data

    print(f"[PDF] Последние аудиты: {len(latest_audits)}")

    # Формируем итоговый отчет
    for device_name, device_data in latest_audits.items():
        checks = device_data['checks']

        stats = {'success': 0, 'failed': 0, 'warning': 0, 'error': 0}
        for check in checks:
            status = check['status']
            if status == 'УСПЕШНО':
                stats['success'] += 1
                report_data['summary']['success'] += 1
            elif status == 'НЕУДАЧА':
                stats['failed'] += 1
                report_data['summary']['failed'] += 1
            elif status == 'ПРЕДУПРЕЖДЕНИЕ':
                stats['warning'] += 1
                report_data['summary']['warning'] += 1
            else:
                stats['error'] += 1
                report_data['summary']['error'] += 1

        report_data['devices'].append({
            'device_name': device_name,
            'ip_address': device_data['ip_address'],
            'audit_date': device_data['audit_date'],
            'checks': checks,
            'stats': stats
        })

        report_data['summary']['total_checks'] += len(checks)

    report_data['summary']['total_devices'] = len(report_data['devices'])

    total = report_data['summary']['total_checks']
    if total > 0:
        score = (report_data['summary']['success'] * 2 + report_data['summary']['warning']) / (total * 2) * 100
        report_data['summary']['score'] = round(score, 1)

    print(
        f"[PDF] ИТОГО: устройств={report_data['summary']['total_devices']}, проверок={report_data['summary']['total_checks']}")

    return report_data