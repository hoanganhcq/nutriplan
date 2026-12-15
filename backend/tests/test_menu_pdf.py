import pymupdf
import pytest

from app.services.menu_plan_service import _pdf_export


def sample_plan(count=1):
    return {
        "startDate": "2026-12-16",
        "memberName": "Nguyễn Thị Ánh",
        "energyGoalKcal": 2200,
        "validation": {"hardConstraintsPassed": False},
        "days": [{
            "date": "2026-12-16",
            "meals": [{
                "mealType": "breakfast",
                "items": [{
                    "name": "Cơm trắng chín, giò heo hầm và rau muống luộc",
                    "grams": 707.6,
                    "nutrition": {"energyKcal": 1050.01, "sodiumMg": 1309.2},
                    "locked": False,
                } for _ in range(count)],
            }],
        }],
    }


@pytest.mark.parametrize("scale", ["normal", "large", "xlarge"])
def test_pdf_embeds_vietnamese_font_and_wraps_table(scale, tmp_path):
    content = _pdf_export(sample_plan(40), scale)
    document = pymupdf.open(stream=content, filetype="pdf")
    assert len(document) > 1
    text = " ".join(" ".join(page.get_text() for page in document).split())
    assert "Nguyễn Thị Ánh" in text
    assert "Bữa sáng" in text
    assert "Cơm trắng chín" in text
    assert "1.309,2" in text
    assert "BẢN DỰ THẢO" in text
    for page in document:
        assert "Món ăn" in page.get_text()  # Repeated table heading.
        fonts = [font for font in page.get_fonts() if "DejaVuSans" in font[3]]
        assert len(fonts) == 2
        for font in fonts:
            assert document.extract_font(font[0])[3]  # Embedded, not substituted.
        for x0, y0, x1, y1, *_ in page.get_text("words"):
            assert 30 <= x0 < x1 <= page.rect.width - 30
            assert 15 <= y0 < y1 <= page.rect.height - 15
    if scale == "large":
        document[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(
            str(tmp_path / "menu-preview.png")
        )
        (tmp_path / "menu-preview.pdf").write_bytes(content)
        print(f"Preview: {tmp_path}")


def test_pdf_can_hide_nutrition_columns():
    content = _pdf_export(sample_plan(), "large", include_nutrition=False)
    document = pymupdf.open(stream=content, filetype="pdf")
    text = document[0].get_text()
    assert "Món ăn" in text
    assert "Natri" not in text
    assert "1.050,01" not in text
