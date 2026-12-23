import io
import os
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor('#243F56')
BLUE = colors.HexColor('#3D7A9A')
CYAN = colors.HexColor('#5AA8C4')
SOFT = colors.HexColor('#F3F8FB')
LINE = colors.HexColor('#D9E7EF')
MUTED = colors.HexColor('#60798A')

_FONT_REGULAR = 'Helvetica'
_FONT_BOLD = 'Helvetica-Bold'


def _register_chinese_font():
    global _FONT_REGULAR, _FONT_BOLD
    if _FONT_REGULAR != 'Helvetica':
        return
    regular_candidates = [
        r'C:\Windows\Fonts\Deng.ttf',
        r'C:\Windows\Fonts\simhei.ttf',
    ]
    bold_candidates = [
        r'C:\Windows\Fonts\Dengb.ttf',
        r'C:\Windows\Fonts\simhei.ttf',
    ]
    regular = next((path for path in regular_candidates if os.path.exists(path)), None)
    bold = next((path for path in bold_candidates if os.path.exists(path)), regular)
    if not regular:
        return
    try:
        pdfmetrics.registerFont(TTFont('FocusGuardChinese', regular))
        pdfmetrics.registerFont(TTFont('FocusGuardChineseBold', bold or regular))
        _FONT_REGULAR = 'FocusGuardChinese'
        _FONT_BOLD = 'FocusGuardChineseBold'
    except Exception:
        _FONT_REGULAR = 'Helvetica'
        _FONT_BOLD = 'Helvetica-Bold'


def _safe(value):
    return escape(str(value if value is not None else ''))


def _average(values):
    return sum(values) / len(values) if values else 0


class ReportGenerator:
    @staticmethod
    def generate_training_report(user_info, records, statistics):
        """生成包含趋势、能力结构、建议和明细的中文训练报告。"""
        _register_chinese_font()
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=17 * mm,
            leftMargin=17 * mm,
            topMargin=18 * mm,
            bottomMargin=17 * mm,
            title='FocusGuard 专注力训练报告',
            author='FocusGuard',
        )
        story = []

        title_style = ParagraphStyle(
            'Title',
            fontName=_FONT_BOLD,
            fontSize=22,
            leading=30,
            textColor=NAVY,
            alignment=TA_CENTER,
        )
        subtitle_style = ParagraphStyle(
            'Subtitle',
            fontName=_FONT_REGULAR,
            fontSize=9,
            leading=15,
            textColor=MUTED,
            alignment=TA_CENTER,
        )
        heading_style = ParagraphStyle(
            'Heading',
            fontName=_FONT_BOLD,
            fontSize=13,
            leading=19,
            textColor=BLUE,
            spaceBefore=8,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            'Body',
            fontName=_FONT_REGULAR,
            fontSize=9,
            leading=16,
            textColor=colors.HexColor('#40586A'),
            wordWrap='CJK',
        )
        small_style = ParagraphStyle(
            'Small',
            fontName=_FONT_REGULAR,
            fontSize=7.5,
            leading=12,
            textColor=MUTED,
            wordWrap='CJK',
        )
        insight_style = ParagraphStyle(
            'Insight',
            fontName=_FONT_REGULAR,
            fontSize=9,
            leading=16,
            textColor=NAVY,
            leftIndent=8,
            rightIndent=8,
            wordWrap='CJK',
        )

        header_table = Table([
            [Paragraph('FocusGuard', title_style)],
            [Paragraph('专注力训练综合报告', subtitle_style)],
        ], colWidths=[doc.width])
        header_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), SOFT),
            ('BOX', (0, 0), (-1, -1), 0.8, LINE),
            ('TOPPADDING', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 1), (-1, 1), 14),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 7 * mm))

        child_name = user_info.get('child_name') or '训练学员'
        child_age = user_info.get('child_age') or '--'
        metadata = [
            [Paragraph(f'<b>儿童姓名</b>：{_safe(child_name)}', body_style),
             Paragraph(f'<b>年龄</b>：{_safe(child_age)} 岁', body_style)],
            [Paragraph(f'<b>报告时间</b>：{datetime.now().strftime("%Y-%m-%d %H:%M")}', body_style),
             Paragraph(f'<b>记录数量</b>：{len(records)} 次', body_style)],
        ]
        meta_table = Table(metadata, colWidths=[doc.width / 2, doc.width / 2])
        meta_table.setStyle(TableStyle([
            ('TEXTCOLOR', (0, 0), (-1, -1), NAVY),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 3 * mm))

        scores = [int(record.get('score') or 0) for record in records]
        durations = [int(record.get('duration') or 0) for record in records]
        dates = sorted({
            str(record.get('created_at') or '')[:10]
            for record in records
            if str(record.get('created_at') or '')[:10]
        })
        average_score = _average(scores)
        best_score = max(scores, default=0)
        total_minutes = int(sum(durations) / 60)

        kpi_data = [[
            Paragraph(f'<b>{len(records)}</b><br/><font size="7">训练次数</font>', body_style),
            Paragraph(f'<b>{total_minutes}</b><br/><font size="7">训练分钟</font>', body_style),
            Paragraph(f'<b>{average_score:.1f}</b><br/><font size="7">平均得分</font>', body_style),
            Paragraph(f'<b>{best_score}</b><br/><font size="7">最高得分</font>', body_style),
            Paragraph(f'<b>{len(dates)}</b><br/><font size="7">活跃天数</font>', body_style),
        ]]
        kpi_table = Table(kpi_data, colWidths=[doc.width / 5] * 5)
        kpi_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), SOFT),
            ('BOX', (0, 0), (-1, -1), 0.6, LINE),
            ('INNERGRID', (0, 0), (-1, -1), 0.4, colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ]))
        story.append(Paragraph('核心指标', heading_style))
        story.append(kpi_table)
        story.append(Spacer(1, 4 * mm))

        half = max(1, len(scores) // 2)
        early = _average(scores[:half])
        recent = _average(scores[-half:]) if scores else 0
        change = (recent - early) / early * 100 if early else 0
        if change > 3:
            conclusion = f'近期平均得分较前段提升约 {change:.1f}%，训练表现呈上升趋势。'
        elif change < -3:
            conclusion = f'近期平均得分较前段下降约 {abs(change):.1f}%，建议先恢复稳定节奏。'
        else:
            conclusion = f'本期平均得分 {average_score:.1f} 分，整体训练状态保持稳定。'

        scene_names = {
            'schulte': '视觉专注',
            'visual': '视觉专注',
            'anti': '抑制控制',
            'exec': '执行切换',
            'math': '执行切换',
            'adaptive': '综合专注',
        }
        normalized_stats = []
        for stat in statistics:
            scene = stat.get('scene_type')
            normalized_stats.append({
                'name': scene_names.get(scene, scene or '综合训练'),
                'count': int(stat.get('total_count') or 0),
                'average': float(stat.get('avg_score') or 0),
                'best': int(stat.get('best_score') or 0),
                'duration': int(stat.get('total_duration') or 0),
            })
        ranked = sorted(
            [item for item in normalized_stats if item['count']],
            key=lambda item: item['average'],
            reverse=True,
        )
        strongest = ranked[0] if ranked else None
        weakest = ranked[-1] if ranked else None

        summary_text = conclusion
        if strongest:
            summary_text += f' 当前优势方向为{strongest["name"]}（平均{strongest["average"]:.1f}分）。'
        if weakest:
            summary_text += f' 下一阶段可优先加强{weakest["name"]}。'
        story.append(Paragraph('综合结论', heading_style))
        summary_table = Table([
            [Paragraph(_safe(summary_text), insight_style)],
        ], colWidths=[doc.width])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#EAF5FA')),
            ('BOX', (0, 0), (-1, -1), 0.6, colors.HexColor('#D8EAF3')),
            ('TOPPADDING', (0, 0), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 9),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 4 * mm))

        story.append(Paragraph('能力结构', heading_style))
        type_data = [['训练方向', '次数', '平均分', '最高分', '累计时长']]
        for item in normalized_stats:
            type_data.append([
                item['name'],
                str(item['count']),
                f'{item["average"]:.1f}',
                str(item['best']),
                f'{item["duration"] // 60}分钟',
            ])
        if len(type_data) == 1:
            type_data.append(['暂无数据', '0', '0', '0', '0分钟'])
        type_table = Table(type_data, colWidths=[doc.width * .28, doc.width * .16, doc.width * .18, doc.width * .18, doc.width * .20])
        type_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), _FONT_BOLD),
            ('FONTNAME', (0, 1), (-1, -1), _FONT_REGULAR),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 0.5, LINE),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, SOFT]),
            ('TOPPADDING', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ]))
        story.append(type_table)
        story.append(Spacer(1, 4 * mm))

        story.append(Paragraph('训练建议', heading_style))
        suggestions = []
        if len(records) < 5:
            suggestions.append('当前有效记录较少，建议继续积累训练数据后再比较能力变化。')
        if weakest:
            suggestions.append(f'下一阶段优先安排{weakest["name"]}，单次保持短时而规律，避免疲劳训练。')
        if len(dates) < 7:
            suggestions.append('训练日期较分散，可以尝试固定每周训练节奏。')
        if change < -3:
            suggestions.append('近期表现波动时，先检查睡眠、任务难度和训练时长。')
        suggestions.extend([
            '结合正确率、反应时间和停止信号表现调整难度，不只比较总分。',
            '家庭和学校使用具体、可观察的目标，并及时给出正向反馈。',
        ])
        for suggestion in suggestions:
            story.append(Paragraph(f'• {_safe(suggestion)}', insight_style))
        story.append(Spacer(1, 4 * mm))

        story.append(Paragraph('最近训练明细', heading_style))
        detail_data = [['日期时间', '训练方向', '得分', '时长']]
        for record in records[:18]:
            scene = record.get('scene_type')
            detail_data.append([
                str(record.get('created_at') or '')[:16],
                scene_names.get(scene, scene or '综合训练'),
                str(int(record.get('score') or 0)),
                f'{int(record.get("duration") or 0) // 60}分钟',
            ])
        if len(detail_data) == 1:
            detail_data.append(['暂无训练记录', '--', '--', '--'])
        detail_table = Table(detail_data, colWidths=[doc.width * .38, doc.width * .28, doc.width * .16, doc.width * .18])
        detail_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EAF4FB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), BLUE),
            ('FONTNAME', (0, 0), (-1, 0), _FONT_BOLD),
            ('FONTNAME', (0, 1), (-1, -1), _FONT_REGULAR),
            ('FONTSIZE', (0, 0), (-1, -1), 7.5),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 0.4, LINE),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, SOFT]),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(detail_table)
        story.append(Spacer(1, 5 * mm))
        story.append(Paragraph(
            '说明：本报告基于FocusGuard训练记录自动生成，不构成医学诊断。建议结合家庭、学校观察和专业评估综合判断。',
            small_style,
        ))

        def draw_footer(canvas, document):
            canvas.saveState()
            canvas.setStrokeColor(LINE)
            canvas.line(17 * mm, 13 * mm, A4[0] - 17 * mm, 13 * mm)
            canvas.setFont(_FONT_REGULAR, 7)
            canvas.setFillColor(MUTED)
            canvas.drawString(17 * mm, 9 * mm, 'FocusGuard · 专注力训练与成长追踪')
            canvas.drawRightString(A4[0] - 17 * mm, 9 * mm, f'第 {document.page} 页')
            canvas.restoreState()

        doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
        buffer.seek(0)
        return buffer
