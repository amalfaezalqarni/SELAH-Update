"""لوحة الموظف (مكالماته فقط) ولوحة المشرف (الكل)."""
from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st
import db
import reports
from agents.insights import MIN_CALLS, build_insights, team_metrics
from agents.llm import AgentError
from agents.recommend import cached_report, make_report, signature
from i18n import CATEGORIES, EMOTIONS, PRIORITIES, SENTIMENTS, lang, name, t
from ui import BLUE, GREEN, RED, YELLOW, colored_words, heartbeat, stat_cards


def get_insights(calls, scope):
    """Agent 2 مخزن مؤقتاً: ما يعاد إلا لو تغيرت المكالمات."""
    key = (tuple((c["id"], c["call_date"]) for c in calls), str(pd.Timestamp.today().date()))
    saved = st.session_state.get(f"ins_{scope}")
    if not saved or saved[0] != key:
        with st.spinner(t("Agent 2 يبحث عن المشاكل المتكررة...", "Agent 2 is detecting recurring problems...")):
            saved = st.session_state[f"ins_{scope}"] = (key, build_insights(calls))
    return saved[1]


def overview(ins):
    s = ins["sentiments"]
    stat_cards([(t("المكالمات المحللة", "Analyzed calls"), ins["total"], BLUE),
                (name(SENTIMENTS, "positive"), s["positive"], GREEN),
                (name(SENTIMENTS, "neutral"), s["neutral"], YELLOW),
                (name(SENTIMENTS, "negative"), s["negative"], RED),
                (t("مؤشر الرضا", "Satisfaction index"), f"{100 - ins['avg_score']:.0f}/100", BLUE)])
    a, b = st.columns(2)
    emo = pd.DataFrame({"x": [name(EMOTIONS, k) for k in ins["emotions"]], "y": list(ins["emotions"].values())})
    a.subheader(t("توزيع المشاعر", "Emotion distribution"))
    a.plotly_chart(px.bar(emo, x="x", y="y", labels={"x": "", "y": t("مكالمات", "Calls")},
                          color_discrete_sequence=[BLUE]), width="stretch")
    b.subheader(t("أكثر الشكاوى", "Most common complaints"))
    common = sorted(ins["problems"], key=lambda p: -p["calls"])[:8]
    if common:
        b.dataframe(pd.DataFrame([{t("الشكوى", "Complaint"): p["title_" + lang()],
                                   t("مكالمات", "Calls"): p["calls"]} for p in common]),
                    hide_index=True, width="stretch")
    else:
        b.info(t("ما فيه شكاوى", "No complaints"))


def problems_view(ins):
    if not ins["sufficient"]:
        st.warning(t(f"نحتاج {MIN_CALLS} مكالمات على الأقل قبل استخراج المشاكل المتكررة (عندك {ins['total']})",
                     f"At least {MIN_CALLS} calls are needed for insights (you have {ins['total']})"))
        return
    if not ins["recurring"]:
        st.info(t("ما فيه مشاكل متكررة", "No recurring problems"))
        return
    st.dataframe(pd.DataFrame([{
        t("المشكلة", "Problem"): p["title_" + lang()], t("التصنيف", "Category"): name(CATEGORIES, p["category"]),
        t("مكالمات", "Calls"): p["calls"],
        t("المشاعر", "Emotions"): ", ".join(f"{name(EMOTIONS, k)} ({v})" for k, v in p["emotions"].items()),
        t("متوسط الغضب", "Avg anger"): p["avg_score"],
        t("الاتجاه", "Trend"): t("⬆️ صاعد", "⬆️ Rising") if p["rising"] else "—",
        t("الخطورة", "Criticality"): p["criticality"], t("الأولوية", "Priority"): name(PRIORITIES, p["priority"]),
    } for p in ins["recurring"]]), hide_index=True, width="stretch")
    st.caption(t("الخطورة = الانتشار (50) + شدة الغضب (40) + الاتجاه الصاعد (10)",
                 "Criticality = frequency (50) + anger (40) + rising trend (10)"))
    if ins["trend"]:
        st.subheader(t("تكرار المشاكل عبر الأسابيع", "Problem frequency over time"))
        tr = pd.DataFrame(ins["trend"])
        tr["category"] = tr.category.map(lambda c: name(CATEGORIES, c))
        fig = px.line(tr, x="week", y="calls", color="category", markers=True,
                      labels={"week": t("الأسبوع", "Week"), "calls": t("مكالمات", "Calls"), "category": ""})
        fig.update_xaxes(type="category", categoryorder="category ascending")
        st.plotly_chart(fig, width="stretch")
        st.caption(t("الأسبوع الحالي ممكن يكون ناقص", "The current week may be incomplete"))


def recommendations_view(ins, scope):
    report, stale = cached_report(scope, ins)
    if st.button(t("ولّد التوصيات (Agent 3)", "Generate recommendations (Agent 3)"), type="primary",
                 key=f"rec_{scope}", disabled=not ins["recurring"] or not ins["sufficient"]):
        try:
            with st.spinner(t("Agent 3 يكتب التوصيات...", "Agent 3 is writing recommendations...")):
                report, stale = make_report(scope, ins), False
        except AgentError as e:
            st.error(str(e))
    if not ins["sufficient"] or not ins["recurring"]:
        st.info(t("التوصيات تظهر لما تتوفر بيانات كافية ومشاكل متكررة",
                  "Recommendations need enough calls and recurring problems"))
        return None
    if stale:
        st.warning(t("وصلت مكالمات جديدة، أعد توليد التوصيات", "Data changed; regenerate the recommendations"))
        return None
    if not report:
        return None
    st.subheader(t("ملخص الإدارة", "Management insights"))
    st.write(report["summary_" + lang()])
    for r in report["recommendations"]:
        icon = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}[r["priority"]]
        with st.expander(f"{icon} {name(PRIORITIES, r['priority'])} · {r['problem_' + lang()]} ({r['calls']})",
                         expanded=r["priority"] == "High"):
            st.write(t("**للموظف:** ", "**Employee:** ") + r["action_employee_" + lang()])
            st.write(t("**للإدارة:** ", "**Management:** ") + r["action_management_" + lang()])
            st.write(t("**الأثر المتوقع:** ", "**Expected impact:** ") + r["impact_" + lang()])
    return report


def calls_view(user, calls):
    st.subheader(t("ملخصات المكالمات", "Call summaries"))
    for c in calls[:50]:
        a = c["analysis"]
        icon = {"negative": "🔴", "neutral": "🟡", "positive": "🟢"}[a["sentiment"]]
        who = f" · {c['username']}" if user["role"] == "supervisor" else ""
        with st.expander(f"{icon} #{c['id']} · {c['call_date']}{who} · {name(EMOTIONS, a['emotion'])} · {a['score']:.0f}"):
            st.write(a["summary_" + lang()])
            for x in a["complaints"]:
                st.write(f"• {name(CATEGORIES, x['category'])}: {x['title_' + lang()]} — «{x['evidence']}»")
            if a["keywords"]:
                st.write(t("**كلمات مهمة:** ", "**Keywords:** ") + "، ".join(a["keywords"]))
            if st.toggle(t("النص ونبضه", "Transcript and pulse"), key=f"tg{c['id']}"):
                heartbeat(a["words"], a["scores"], f"hb{c['id']}")
                colored_words(a["words"], a["scores"])
    if len(calls) > 50:
        st.caption(t("معروض آخر 50 مكالمة", "Showing the latest 50 calls"))
    words = Counter(k for c in calls for k in c["analysis"]["keywords"])
    repeated = [f"{k} ({v})" for k, v in words.most_common(15) if v > 1]
    if repeated:
        st.write(t("**عبارات متكررة:** ", "**Recurring expressions:** ") + "، ".join(repeated))


def followups(user, calls):
    open_calls = [c for c in calls if c["analysis"]["negative_experience"] and not c["followed_up"]]
    if not open_calls:
        st.success(t("ما فيه مكالمات تحتاج متابعة", "Nothing needs follow-up"))
    for c in sorted(open_calls, key=lambda c: -c["analysis"]["score"])[:30]:
        a, b = st.columns([5, 1])
        who = f" · {c['username']}" if user["role"] == "supervisor" else ""
        a.error(f"#{c['id']}{who} · {c['call_date']} · {c['analysis']['summary_' + lang()]}")
        if b.button(t("تمت المتابعة", "Done"), key=f"fu{c['id']}"):
            db.mark_followed(user, c["id"])
            st.rerun()


def reports_view(ins, calls, scope):
    report, stale = cached_report(scope, ins)
    report = None if stale or not ins["sufficient"] else report
    rows = [{"id": c["id"], "date": c["call_date"], "employee": c["username"], "team": c["team"],
             "sentiment": c["analysis"]["sentiment"], "emotion": c["analysis"]["emotion"],
             "score": c["analysis"]["score"], "summary": c["analysis"]["summary_" + lang()],
             "complaints": " | ".join(x["title_" + lang()] for x in c["analysis"]["complaints"])} for c in calls]
    st.download_button(t("تنزيل المكالمات CSV", "Download calls CSV"), reports.to_csv(rows), "calls.csv", "text/csv")
    if report:
        st.download_button(t("تنزيل التوصيات CSV", "Download recommendations CSV"),
                           reports.to_csv(report["recommendations"]), "recommendations.csv", "text/csv")
    key = f"pdf_{scope}"
    stamp = (signature(ins), lang(), bool(report))
    if st.button(t("جهّز تقرير PDF", "Prepare PDF report"), key=f"mk_{scope}"):
        st.session_state[key] = (stamp, reports.to_pdf(ins, report))
    if key in st.session_state and st.session_state[key][0] == stamp:
        st.download_button(t("تنزيل PDF", "Download PDF"), st.session_state[key][1],
                           "cx_report.pdf", "application/pdf")


def employee(user):
    calls = db.calls_for(user)
    if not calls:
        st.info(t("ما عندك مكالمات محللة. ارفع تسجيل أو صورة من صفحة التحليل.",
                  "No analyzed calls yet. Upload a recording or screenshot on the analysis page."))
        return
    scope = f"user:{user['id']}"
    ins = get_insights(calls, scope)
    tabs = st.tabs([t("نظرة عامة", "Overview"), t("مكالماتي", "My calls"), t("تحتاج متابعة", "Follow-up"),
                    t("المشاكل", "Problems"), t("التوصيات", "Recommendations")])
    with tabs[0]:
        overview(ins)
    with tabs[1]:
        calls_view(user, calls)
    with tabs[2]:
        followups(user, calls)
    with tabs[3]:
        problems_view(ins)
    with tabs[4]:
        recommendations_view(ins, scope)


def users_admin():
    with st.form("new_user", clear_on_submit=True):
        u = st.text_input(t("اسم المستخدم", "Username"))
        p = st.text_input(t("كلمة المرور (8 أحرف أو أكثر)", "Password (8+ characters)"), type="password")
        role = st.selectbox(t("الدور", "Role"), ["employee", "supervisor"])
        team = st.text_input(t("الفريق", "Team"))
        if st.form_submit_button(t("إضافة", "Add user")):
            try:
                db.add_user(u, p, role, team)
                st.success(t("تمت الإضافة", "User added"))
            except ValueError as e:
                st.error(str(e))
    st.dataframe(pd.DataFrame(db.users()), hide_index=True, width="stretch")


def supervisor(user):
    if user["role"] != "supervisor":        # حماية إضافية غير إخفاء الصفحة
        st.error("403")
        return
    calls = db.calls_for(user)
    tabs = st.tabs([t("نظرة عامة", "Overview"), t("المشاكل والاتجاهات", "Problems & trends"),
                    t("التوصيات", "Recommendations"), t("الأداء", "Performance"), t("المكالمات", "Calls"),
                    t("متابعة", "Follow-up"), t("التقارير", "Reports"), t("المستخدمين", "Users")])
    with tabs[7]:
        users_admin()
    if not calls:
        with tabs[0]:
            st.info(t("ما فيه مكالمات محللة بعد", "No analyzed calls yet"))
        return
    ins = get_insights(calls, "org")
    with tabs[0]:
        overview(ins)
    with tabs[1]:
        problems_view(ins)
    with tabs[2]:
        recommendations_view(ins, "org")
    with tabs[3]:
        st.caption(t("الفرق = نسبة المكالمات السلبية ناقص المتوقع لنفس أنواع المشاكل عند الآخرين. "
                     f"أقل من الصفر أفضل. ما ينحسب لأقل من {MIN_CALLS} مكالمات. "
                     "مشاعر العميل تتأثر بالمشكلة نفسها، فلا تعتبرها تقييم نهائي للموظف.",
                     "Difference = negative rate minus the rate others get on the same problem types. Below zero "
                     f"is better. Needs {MIN_CALLS}+ calls. Not a final performance rating."))
        for title, key in ((t("الموظفين", "Employees"), "username"), (t("الفرق", "Teams"), "team")):
            st.subheader(title)
            st.dataframe(pd.DataFrame(team_metrics(calls, key)), hide_index=True, width="stretch")
    with tabs[4]:
        calls_view(user, calls)
    with tabs[5]:
        followups(user, calls)
    with tabs[6]:
        reports_view(ins, calls, "org")
