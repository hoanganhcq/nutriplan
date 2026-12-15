"""Portable menu PDFs with embedded Vietnamese fonts and measured table layout."""

from functools import lru_cache
from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

MEALS = {
    "breakfast": "Bữa sáng", "lunch": "Bữa trưa", "dinner": "Bữa tối",
    "snack": "Bữa phụ", "snack2": "Bữa phụ 2", "snack3": "Bữa phụ 3",
}


@lru_cache(maxsize=1)
def _register_fonts():
    fonts = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    pdfmetrics.registerFont(TTFont("MenuSans", str(fonts / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(
        TTFont("MenuSansBold", str(fonts / "DejaVuSans-Bold.ttf"))
    )


def _number(value):
    if value is None:
        return "—"
    return f"{value:,.2f}".rstrip("0").rstrip(".").translate(
        str.maketrans({",": ".", ".": ","})
    )


def render_menu_pdf(plan_or_lines, font_scale, include_nutrition=True):
    _register_fonts()
    size = {"normal": 9, "large": 11, "xlarge": 13}[font_scale]
    body = ParagraphStyle(
        "MenuBody", fontName="MenuSans", fontSize=size, leading=size * 1.45,
        textColor=colors.HexColor("#263c32"), spaceAfter=0,
        splitLongWords=True,
    )
    heading = ParagraphStyle(
        "MenuHeading", parent=body, fontName="MenuSansBold", fontSize=19,
        leading=26, textColor=colors.HexColor("#244c3c"), spaceAfter=12,
    )
    header = ParagraphStyle(
        "MenuTableHeader", parent=body, fontName="MenuSansBold", fontSize=size,
    )
    numeric = ParagraphStyle("MenuNumeric", parent=body, alignment=TA_RIGHT)
    footer = ParagraphStyle("MenuFooter", parent=body, fontSize=8, leading=11)

    def paragraph(value, style=body):
        return Paragraph(escape(str(value)), style)

    output = BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=A4, rightMargin=32, leftMargin=32,
        topMargin=32, bottomMargin=48, title="NutriPlan - Thực đơn",
        author="NutriPlan", pdfVersion=(1, 4),
    )
    story = []
    is_plan = isinstance(plan_or_lines, dict)
    is_draft = is_plan and not plan_or_lines.get("validation", {}).get(
        "hardConstraintsPassed", False
    )
    if not is_plan:
        story.extend(paragraph(line) for line in plan_or_lines)
    else:
        plan = plan_or_lines
        story.append(paragraph("NutriPlan · Thực đơn", heading))
        story.append(paragraph(f"Ngày: {plan['startDate']}"))
        story.append(paragraph(f"Thành viên: {plan.get('memberName') or 'Thành viên'}"))
        if plan.get("energyGoalKcal") is not None:
            goal = _number(plan["energyGoalKcal"])
            story.append(paragraph(f"Mục tiêu năng lượng: {goal} kcal/ngày"))
        if is_draft:
            story.append(paragraph(
                "BẢN DỰ THẢO — Chưa xác nhận phù hợp bệnh lý."
            ))
        story.append(Spacer(1, 16))
        widths = [65, 215, 73, 88, doc.width - 441]
        if not include_nutrition:
            widths = [70, doc.width - 150, 80]
        for day in plan["days"]:
            if len(plan["days"]) > 1:
                story.append(paragraph(f"Ngày {day['date']}", header))
                story.append(Spacer(1, 8))
            titles = ["Bữa ăn", "Món ăn", "Khẩu phần"]
            if include_nutrition:
                titles += ["Năng lượng (kcal)", "Natri (mg)"]
            rows = [[paragraph(title, header) for title in titles]]
            meal_spans = []
            for meal in day["meals"]:
                first_row = len(rows)
                for item in meal["items"]:
                    name = item["name"]
                    if item.get("locked"):
                        name += " (đã khóa)"
                    label = MEALS.get(meal["mealType"], meal["mealType"])
                    values = [label if len(rows) == first_row else "", name,
                              f"{_number(item.get('grams'))} g"]
                    if include_nutrition:
                        nutrition = item.get("nutrition") or {}
                        values += [_number(nutrition.get("energyKcal")),
                                   _number(nutrition.get("sodiumMg"))]
                    rows.append([
                        paragraph(value, numeric if index > 1 else body)
                        for index, value in enumerate(values)
                    ])
                # Bound merged blocks so unusually long meals can span pages.
                block_start = first_row
                block_height = 0
                for row_index in range(first_row, len(rows)):
                    height = max(
                        cell.wrap(width - 14, 10000)[1]
                        for cell, width in zip(rows[row_index], widths)
                    ) + 18
                    if block_height and block_height + height > 400:
                        meal_spans.append(
                            ("SPAN", (0, block_start), (0, row_index - 1))
                        )
                        block_start = row_index
                        rows[row_index][0] = paragraph(label)
                        block_height = 0
                    block_height += height
                if len(rows) > first_row:
                    meal_spans.extend([
                        ("SPAN", (0, block_start), (0, len(rows) - 1)),
                        ("VALIGN", (0, first_row), (0, len(rows) - 1), "MIDDLE"),
                        ("BACKGROUND", (0, first_row), (0, len(rows) - 1),
                         colors.HexColor("#f0f5f2")),
                    ])
            table = LongTable(
                rows, colWidths=widths, repeatRows=1, hAlign="LEFT", splitInRow=1
            )
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4eee8")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#f6f9f7")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#b9cbc0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                *meal_spans,
            ]))
            story.append(table)

    def draw_footer(canvas, document):
        canvas.saveState()
        if is_draft:
            canvas.setSubject("BAN DU THAO")
        note = paragraph(
            "Thông tin hỗ trợ, không thay thế tư vấn của bác sĩ.", footer
        )
        note.wrap(document.width - 45, 25)
        note.drawOn(canvas, document.leftMargin, 23)
        canvas.setFont("MenuSans", 8)
        canvas.drawRightString(A4[0] - 32, 23, f"Trang {document.page}")
        canvas.restoreState()

    doc.build(story or [Spacer(1, 1)], onFirstPage=draw_footer,
              onLaterPages=draw_footer)
    return output.getvalue()
