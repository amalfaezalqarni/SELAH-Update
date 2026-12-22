import streamlit as st
import db
from i18n import t
from ui import style
from views import dashboard, tools

st.set_page_config(page_title="نبض العميل | Customer Pulse", page_icon="💙", layout="wide")
choice = st.sidebar.radio("Language / اللغة", ["العربية", "English"],
                          index=0 if st.session_state.get("lang", "ar") == "ar" else 1)
st.session_state.lang = "ar" if choice == "العربية" else "en"
style()


def sign_in():
    if not db.has_users():
        st.subheader(t("أول تشغيل: أنشئ حساب المشرف", "First run: create the supervisor account"))
        with st.form("setup"):
            u = st.text_input(t("اسم المستخدم", "Username"))
            p = st.text_input(t("كلمة المرور (8 أحرف أو أكثر)", "Password (8+ characters)"), type="password")
            if st.form_submit_button(t("إنشاء", "Create")):
                try:
                    db.add_user(u, p, "supervisor")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        return
    with st.form("login"):
        u = st.text_input(t("اسم المستخدم", "Username"))
        p = st.text_input(t("كلمة المرور", "Password"), type="password")
        if st.form_submit_button(t("دخول", "Sign in"), type="primary"):
            user = db.login(u, p)
            if user:
                st.session_state.user = user
                st.rerun()
            st.error(t("بيانات الدخول غير صحيحة", "Wrong username or password"))


user = st.session_state.get("user")
if not user:
    sign_in()
    st.stop()

st.sidebar.write(f"👤 {user['username']}")
pages = {"dash": t("لوحة المشرف", "Supervisor dashboard") if user["role"] == "supervisor"
         else t("لوحة الموظف", "Employee dashboard"),
         "tools": t("تحليل المكالمات", "Call analysis")}
keys = list(pages)
page = st.sidebar.radio(t("الصفحة", "Page"), keys, format_func=pages.get,   # يبقى الاختيار لو تغيرت اللغة
                        index=keys.index(st.session_state.get("page", "dash")), key=f"page_{st.session_state.lang}")
st.session_state.page = page
if st.sidebar.button(t("خروج", "Sign out")):
    st.session_state.clear()      # يمسح النصوص والنتائج عشان ما يشوفها المستخدم التالي
    st.rerun()

if page == "tools":
    tools.render(user)
elif user["role"] == "supervisor":
    dashboard.supervisor(user)
else:
    dashboard.employee(user)
