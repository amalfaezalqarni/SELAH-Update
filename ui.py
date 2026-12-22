"""عناصر الواجهة المشتركة (النبض والكروت من التطبيق الأصلي)."""
import html
import plotly.graph_objects as go
import streamlit as st
from i18n import lang, t

GREEN, YELLOW, RED, BLUE = "#2E9E4F", "#F2B705", "#D93025", "#1565C0"


def style():
    d, side = ("rtl", "right") if lang() == "ar" else ("ltr", "left")
    st.markdown(f"""<style>
.stApp {{direction:{d}; text-align:{side}}}
h1,h2,h3 {{text-align:{side} !important}}
.js-plotly-plot, [data-testid="stDataFrame"] {{direction:ltr}}
.hero {{background:linear-gradient(90deg,#0D47A1,#1E88E5);color:#fff;padding:18px 26px;border-radius:14px;margin-bottom:12px}}
.hero h1 {{color:#fff;margin:0;padding:0;font-size:1.9rem}}
.word {{display:inline-block;margin:3px;padding:3px 10px;border-radius:8px;border-bottom:4px solid}}
.card {{background:#fff;border-radius:12px;padding:14px;border-top:6px solid;text-align:center}}
.card b {{font-size:1.7rem}}
</style>
<div class="hero"><h1>💙 {t("نبض العميل", "Customer Pulse")}</h1>
{t("إدارة تجربة العملاء باللهجة الحجازية", "Hijazi customer experience platform")} · Whisper + Qwen</div>""",
                unsafe_allow_html=True)


def level(s):
    if s >= 70:
        return RED, t("غاضب / زعلان", "Angry / upset")
    if s >= 40:
        return YELLOW, t("الوضع عادي", "Neutral")
    return GREEN, t("راضي", "Satisfied")


def stat_cards(items):
    for col, (title, value, color) in zip(st.columns(len(items)), items):
        col.markdown(f'<div class="card" style="border-color:{color}">{title}<br><b>{html.escape(str(value))}</b></div>',
                     unsafe_allow_html=True)


def heartbeat(labels, scores, key, x_title=None, times=None):
    x, y = [], []
    for i, s in enumerate(scores):
        x += [i - .45, i - .2, i - .1, i, i + .12, i + .25, i + .45]
        y += [10, 10, 5, s, 2, 10, 10]
    fig = go.Figure()
    for lo, hi, c in [(0, 40, GREEN), (40, 70, YELLOW), (70, 105, RED)]:
        fig.add_hrect(y0=lo, y1=hi, fillcolor=c, opacity=.10, line_width=0)
    fig.add_scatter(x=x, y=y, mode="lines", line=dict(color=BLUE, width=2), hoverinfo="skip")
    hover = [f"{html.escape(str(w))}<br>{s:.0f}/100 · {level(s)[1]}" + (f"<br>{times[i]:.1f}s" if times else "")
             for i, (w, s) in enumerate(zip(labels, scores))]
    fig.add_scatter(x=list(range(len(scores))), y=scores, mode="markers", text=hover, hoverinfo="text",
                    marker=dict(size=11, color=[level(s)[0] for s in scores]))
    fig.update_layout(height=380, showlegend=False, margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="#fff", paper_bgcolor="rgba(0,0,0,0)",
                      yaxis=dict(range=[0, 105], title=t("مستوى الغضب", "Anger level")),
                      xaxis=dict(title=x_title or t("الكلمات", "Words"), tickvals=list(range(len(labels))),
                                 ticktext=labels, range=[-.5, min(len(labels), 30) - .5],
                                 rangeslider=dict(visible=len(labels) > 30)))
    st.plotly_chart(fig, key=key, width="stretch")


def colored_words(words, scores):
    st.markdown("".join(
        f'<span class="word" style="border-color:{level(s)[0]};background:{level(s)[0]}22">{html.escape(w)}</span>'
        for w, s in zip(words, scores)), unsafe_allow_html=True)
