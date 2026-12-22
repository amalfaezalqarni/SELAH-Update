"""تقارير CSV و PDF."""
import os
import pandas as pd
from fpdf import FPDF
from i18n import CATEGORIES, PRIORITIES, SENTIMENTS, lang, name, t

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "DejaVuSans.ttf")


def safe_cell(v):
    """يمنع Excel من تنفيذ نص المكالمة كمعادلة."""
    return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v


def to_csv(rows):
    return pd.DataFrame(rows).map(safe_cell).to_csv(index=False).encode("utf-8-sig")


def to_pdf(insights, report):
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("dejavu", "", FONT)
    pdf.set_text_shaping(True)
    rtl = lang() == "ar"

    def line(text, size=11, color=(13, 39, 68)):
        pdf.set_font("dejavu", size=size)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, size * .6, str(text), align="R" if rtl else "L", new_x="LMARGIN", new_y="NEXT")

    blue = (21, 101, 192)
    line(t("تقرير تجربة العملاء", "Customer Experience Report"), 18, blue)
    line(t("عدد المكالمات", "Analyzed calls") + f": {insights['total']}")
    for k, v in insights["sentiments"].items():
        line(f"{name(SENTIMENTS, k)}: {v}")
    line(t("أبرز المشاكل", "Top problems"), 14, blue)
    for p in insights["problems"][:6]:
        line(f"{p['title_' + lang()]} ({name(CATEGORIES, p['category'])}) - "
             f"{t('مكالمات', 'calls')}: {p['calls']} - {name(PRIORITIES, p['priority'])}")
    if report:
        line(t("ملخص الإدارة", "Management summary"), 14, blue)
        line(report["summary_" + lang()])
        line(t("التوصيات", "Recommendations"), 14, blue)
        for r in report["recommendations"]:
            line(f"[{name(PRIORITIES, r['priority'])}] {r['problem_' + lang()]}", 12)
            line(t("للموظف: ", "Employee: ") + r["action_employee_" + lang()])
            line(t("للإدارة: ", "Management: ") + r["action_management_" + lang()])
            line(t("الأثر المتوقع: ", "Expected impact: ") + r["impact_" + lang()])
    return bytes(pdf.output())
