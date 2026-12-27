from __future__ import annotations

import hashlib
import os
from pathlib import Path
import secrets
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

from miyar.analysis import ROLES, analyze, suggest_mapping
from miyar.ingestion import (
    UploadValidationError,
    as_numeric,
    load_business_file,
    load_saved_dataset,
)
from miyar.reporting import create_pdf_report
from miyar.repository import repository_from_environment

st.set_page_config(page_title="Miyar | معيار", page_icon="📊", layout="wide")

COPY = {
    "en": {
        "direction": "ltr", "title": "Miyar | معيار", "tagline": "Business insight, grounded in your data.",
        "language": "Language", "english": "English", "arabic": "العربية",
        "sign_in": "Sign in", "register": "Create account", "email": "Email", "password": "Password",
        "name": "Name", "confirm_password": "Confirm password", "login": "Sign in",
        "create_account": "Create account", "logout": "Sign out", "admin_setup": "Administrator setup",
        "admin_setup_help": "Set MIYAR_ADMIN_EMAIL and a strong MIYAR_ADMIN_PASSWORD (12+ characters), then restart the app.",
        "welcome": "Welcome", "dashboard": "Dashboard", "upload": "Upload data",
        "data_management": "Data management",
        "sales": "Sales", "products": "Products", "finance": "Financial analysis",
        "smart_insights": "Smart Insights",
        "inventory": "Inventory", "reports": "Reports", "plans": "Plans & payments",
        "administration": "Administration", "no_data": "Upload a data file to begin. No sample KPIs are shown.",
        "upload_file": "Choose CSV or Excel file", "upload_help": "CSV, XLS, XLSX · maximum 10 MB by default",
        "preview": "Data preview", "rows": "Rows", "columns": "Columns", "clean_download": "Download cleaned CSV",
        "mapping": "Column mapping", "mapping_help": "Choose only fields that actually represent each measure. Amount and cost must be row-level totals.",
        "unmapped": "Not mapped", "date": "Date", "amount": "Sales / amount", "product": "Product",
        "quantity": "Quantity", "cost": "Row-level cost", "stock": "Stock",
        "missing_values": "Missing values by column", "invalid_numeric": "Invalid numeric values",
        "dashboard_intro": "Measures are calculated only from valid values in mapped columns.",
        "total_sales": "Recorded sales", "average_sale": "Average recorded amount", "total_cost": "Recorded costs",
        "gross_profit": "Sales minus recorded costs", "quantity_sold": "Recorded quantity", "stock_total": "Recorded stock",
        "product_count": "Distinct products", "row_count": "Rows", "unavailable": "Unavailable — map a suitable input column.",
        "insights": "Evidence-based observations", "no_insights": "No supported observations yet. Map suitable columns with valid values.",
        "source": "Source", "trend": "Recorded sales over time", "product_sales": "Recorded sales by product",
        "not_enough_dates": "Map a date and amount column with parseable values to show a time series.",
        "not_enough_products": "Map product and amount columns with valid values to compare products.",
        "financial_note": "A sales-minus-cost measure is shown only when row-level sales and cost fields are mapped.",
        "inventory_note": "Inventory totals require a mapped stock field. The app does not infer inventory from sales.",
        "report_download": "Download PDF summary", "report_note": "PDF contains currently supported computed metrics and their evidence.",
        "plans_heading": "Plans priced in LYD", "no_plans": "No plans are currently available. Contact the administrator.",
        "choose_plan": "Choose a plan", "bank_instructions": "Transfer payment using the bank details provided by the business, then submit your receipt here.",
        "receipt": "Bank-transfer receipt", "submit_receipt": "Submit receipt for review",
        "receipt_help": "PDF, PNG, or JPEG; maximum 5 MB. Receipt is private to your account and administrators.",
        "my_payments": "My submissions", "pending": "Pending review", "approved": "Approved",
        "rejected": "Rejected", "active": "Active", "status": "Status", "plan": "Plan",
        "subscription_access": "Access is activated only after an administrator approves the receipt.",
        "admin_plans": "Create a plan", "plan_name": "Plan name", "price": "Price (LYD)",
        "description": "Description", "create_plan": "Add plan", "review_receipts": "Receipt review",
        "no_receipts": "No receipts are awaiting review.", "approve": "Approve", "reject": "Reject",
        "review_note": "Review note (optional)", "users": "Registered accounts", "receipt_download": "Download private receipt",
        "upload_success": "File loaded and validated.", "receipt_success": "Receipt submitted; subscription remains pending until verified.",
        "error": "Error", "success": "Success", "login_failed": "Email or password is incorrect.",
        "no_admin": "No administrator is configured. Set up admin environment variables to manage plans and receipts.",
        "choose_action": "Select a page", "file_too_big": "File exceeds upload limit.", "data_context": "Analysis is based on the active dataset saved to your account.",
        "saved_datasets": "Saved datasets", "no_saved_datasets": "No datasets saved yet. Upload a CSV or Excel file first.",
        "select_dataset": "Choose a dataset", "load_dataset": "Open dataset", "delete_dataset": "Delete dataset",
        "confirm_delete": "I understand this permanently deletes the selected dataset.",
        "dataset_loaded": "Dataset opened.", "dataset_deleted": "Dataset deleted.",
        "dataset_saved": "Dataset saved to your account.",
    },
    "ar": {
        "direction": "rtl", "title": "معيار | Miyar", "tagline": "رؤى أعمال مستندة إلى بياناتك.",
        "language": "اللغة", "english": "English", "arabic": "العربية",
        "sign_in": "تسجيل الدخول", "register": "إنشاء حساب", "email": "البريد الإلكتروني", "password": "كلمة المرور",
        "name": "الاسم", "confirm_password": "تأكيد كلمة المرور", "login": "دخول",
        "create_account": "إنشاء الحساب", "logout": "تسجيل الخروج", "admin_setup": "إعداد المسؤول",
        "admin_setup_help": "عيّن MIYAR_ADMIN_EMAIL وكلمة مرور قوية MIYAR_ADMIN_PASSWORD (12 حرفاً على الأقل)، ثم أعد تشغيل التطبيق.",
        "welcome": "مرحباً", "dashboard": "لوحة المعلومات", "upload": "رفع البيانات",
        "data_management": "إدارة البيانات",
        "sales": "المبيعات", "products": "المنتجات", "finance": "التحليل المالي",
        "smart_insights": "الرؤى الذكية",
        "inventory": "المخزون", "reports": "التقارير", "plans": "الخطط والمدفوعات",
        "administration": "الإدارة", "no_data": "ارفع ملف بيانات للبدء. لا تُعرض مؤشرات افتراضية.",
        "upload_file": "اختر ملف CSV أو Excel", "upload_help": "CSV وXLS وXLSX · الحد الافتراضي 10 ميغابايت",
        "preview": "معاينة البيانات", "rows": "الصفوف", "columns": "الأعمدة", "clean_download": "تنزيل CSV المنظف",
        "mapping": "تعيين الأعمدة", "mapping_help": "اختر الحقول التي تمثل المقاييس فعلياً. يجب أن تكون المبالغ والتكاليف إجماليات لكل صف.",
        "unmapped": "غير محدد", "date": "التاريخ", "amount": "المبيعات / المبلغ", "product": "المنتج",
        "quantity": "الكمية", "cost": "تكلفة الصف", "stock": "المخزون",
        "missing_values": "القيم المفقودة حسب العمود", "invalid_numeric": "القيم الرقمية غير الصالحة",
        "dashboard_intro": "تُحسب المقاييس من القيم الصالحة في الأعمدة المحددة فقط.",
        "total_sales": "المبيعات المسجلة", "average_sale": "متوسط المبلغ المسجل", "total_cost": "التكاليف المسجلة",
        "gross_profit": "المبيعات مطروحاً منها التكاليف المسجلة", "quantity_sold": "الكمية المسجلة", "stock_total": "المخزون المسجل",
        "product_count": "عدد المنتجات المختلفة", "row_count": "الصفوف", "unavailable": "غير متاح — حدد عمود بيانات مناسباً.",
        "insights": "ملاحظات مستندة إلى البيانات", "no_insights": "لا توجد ملاحظات مدعومة بعد. حدد أعمدة مناسبة ذات قيم صالحة.",
        "source": "المصدر", "trend": "المبيعات المسجلة بمرور الوقت", "product_sales": "المبيعات حسب المنتج",
        "not_enough_dates": "حدد عمودي التاريخ والمبلغ بقيم قابلة للقراءة لعرض السلسلة الزمنية.",
        "not_enough_products": "حدد عمودي المنتج والمبلغ بقيم صالحة للمقارنة.",
        "financial_note": "يظهر صافي المبيعات بعد التكلفة فقط عند تحديد مبيعات وتكلفة لكل صف.",
        "inventory_note": "يتطلب إجمالي المخزون تحديد عمود مخزون. لا يستنتج التطبيق المخزون من المبيعات.",
        "report_download": "تنزيل ملخص PDF", "report_note": "يتضمن PDF المقاييس المحسوبة المدعومة ومصادرها.",
        "plans_heading": "الخطط بالدينار الليبي", "no_plans": "لا توجد خطط متاحة حالياً. تواصل مع المسؤول.",
        "choose_plan": "اختر خطة", "bank_instructions": "حوّل المبلغ عبر بيانات الحساب المصرفي التي تقدمها الشركة، ثم أرسل الإيصال هنا.",
        "receipt": "إيصال التحويل المصرفي", "submit_receipt": "إرسال الإيصال للمراجعة",
        "receipt_help": "PDF أو PNG أو JPEG، بحد أقصى 5 ميغابايت. الإيصال خاص بحسابك والمسؤولين.",
        "my_payments": "طلباتي", "pending": "قيد المراجعة", "approved": "مقبول",
        "rejected": "مرفوض", "active": "نشط", "status": "الحالة", "plan": "الخطة",
        "subscription_access": "يُفعّل الاشتراك فقط بعد موافقة المسؤول على الإيصال.",
        "admin_plans": "إنشاء خطة", "plan_name": "اسم الخطة", "price": "السعر (د.ل)",
        "description": "الوصف", "create_plan": "إضافة خطة", "review_receipts": "مراجعة الإيصالات",
        "no_receipts": "لا توجد إيصالات بانتظار المراجعة.", "approve": "موافقة", "reject": "رفض",
        "review_note": "ملاحظة المراجعة (اختياري)", "users": "الحسابات المسجلة", "receipt_download": "تنزيل الإيصال الخاص",
        "upload_success": "تم تحميل الملف والتحقق منه.", "receipt_success": "تم إرسال الإيصال؛ يبقى الاشتراك معلقاً حتى التحقق.",
        "error": "خطأ", "success": "تم", "login_failed": "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
        "no_admin": "لم يُعد مسؤول. عيّن متغيرات المسؤول لإدارة الخطط والإيصالات.",
        "choose_action": "اختر صفحة", "file_too_big": "الملف يتجاوز حد الرفع.", "data_context": "يعتمد التحليل على مجموعة البيانات النشطة المحفوظة في حسابك.",
        "saved_datasets": "البيانات المحفوظة", "no_saved_datasets": "لا توجد بيانات محفوظة. ارفع ملف CSV أو Excel أولاً.",
        "select_dataset": "اختر مجموعة بيانات", "load_dataset": "فتح البيانات", "delete_dataset": "حذف البيانات",
        "confirm_delete": "أؤكد أن حذف مجموعة البيانات المحددة نهائي.",
        "dataset_loaded": "تم فتح مجموعة البيانات.", "dataset_deleted": "تم حذف مجموعة البيانات.",
        "dataset_saved": "تم حفظ البيانات في حسابك.",
    },
}


def tr(key: str) -> str:
    return COPY[st.session_state.get("language", "en")].get(key, key)


def _init_state() -> None:
    st.session_state.setdefault("language", "en")
    st.session_state.setdefault("user", None)
    st.session_state.setdefault("upload_fingerprint", None)
    st.session_state.setdefault("active_dataset_id", None)
    st.session_state.setdefault("data_owner", None)
    st.session_state.setdefault("dataframe", None)
    st.session_state.setdefault("upload_notices", [])
    st.session_state.setdefault("upload_missing", {})
    st.session_state.setdefault("upload_invalid", {})
    st.session_state.setdefault("mapping", {})


def _theme() -> None:
    direction = COPY[st.session_state["language"]]["direction"]
    st.markdown(
        f"""
        <style>
        :root {{ --navy:#102a43; --teal:#138a8a; --paper:#f5f8fa; }}
        .stApp {{ background:var(--paper); direction:{direction}; }}
        h1,h2,h3 {{ color:var(--navy); }}
        [data-testid="stMetric"] {{ background:white; border:1px solid #dce5eb; padding:1rem; border-radius:12px; }}
        [data-testid="stSidebar"] {{ background:#eaf1f5; }}
        div.stButton > button[kind="primary"] {{ background:var(--teal); border-color:var(--teal); }}
        .block-container {{ padding-top:1.6rem; padding-bottom:3rem; max-width:1400px; }}
        @media(max-width:640px) {{ .block-container {{padding-left:1rem;padding-right:1rem;}} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource
def get_repository():
    return repository_from_environment()


def _auth_screen(repo) -> None:
    st.title(tr("title"))
    st.caption(tr("tagline"))
    lang = st.radio(tr("language"), ["English", "العربية"], horizontal=True)
    st.session_state["language"] = "ar" if lang == "العربية" else "en"
    _theme()
    tabs = st.tabs([tr("sign_in"), tr("register")])
    with tabs[0]:
        with st.form("login_form"):
            email = st.text_input(tr("email"))
            password = st.text_input(tr("password"), type="password")
            submitted = st.form_submit_button(tr("login"), type="primary")
        if submitted:
            user = repo.authenticate(email, password)
            if user:
                _clear_upload()
                st.session_state["user"] = user
                st.rerun()
            st.error(tr("login_failed"))
    with tabs[1]:
        with st.form("register_form"):
            name = st.text_input(tr("name"))
            email = st.text_input(tr("email"), key="register_email")
            password = st.text_input(tr("password"), type="password", key="register_password")
            confirm = st.text_input(tr("confirm_password"), type="password")
            submitted = st.form_submit_button(tr("create_account"), type="primary")
        if submitted:
            if password != confirm:
                st.error("Passwords do not match." if st.session_state["language"] == "en" else "كلمتا المرور غير متطابقتين.")
            else:
                try:
                    repo.create_user(email, password, name)
                    st.success(tr("success"))
                except Exception as exc:
                    st.error(str(exc))
    if not os.environ.get("MIYAR_ADMIN_EMAIL") or not os.environ.get("MIYAR_ADMIN_PASSWORD"):
        st.info(f"**{tr('admin_setup')}:** {tr('admin_setup_help')}")


def _clear_upload() -> None:
    st.session_state["dataframe"] = None
    st.session_state["upload_fingerprint"] = None
    st.session_state["active_dataset_id"] = None
    st.session_state["data_owner"] = None
    st.session_state["mapping"] = {}
    st.session_state["upload_notices"] = []
    st.session_state["upload_missing"] = {}
    st.session_state["upload_invalid"] = {}
    for role in ROLES:
        key = f"map_{role}"
        if key in st.session_state:
            del st.session_state[key]


def _activate_dataset(repo, user: dict, dataset_id: str) -> bool:
    dataset = repo.get_dataset(user["id"], dataset_id)
    if dataset is None:
        return False
    try:
        frame = load_saved_dataset(dataset["content"])
    except (UnicodeDecodeError, pd.errors.ParserError, ValueError) as exc:
        st.error(f"{tr('error')}: {exc}")
        return False
    st.session_state["dataframe"] = frame
    st.session_state["data_owner"] = user["id"]
    st.session_state["active_dataset_id"] = dataset_id
    st.session_state["upload_fingerprint"] = None
    st.session_state["upload_notices"] = []
    st.session_state["upload_missing"] = {
        str(column): int(count) for column, count in frame.isna().sum().items()
    }
    st.session_state["upload_invalid"] = {}
    st.session_state["mapping"] = dataset["mapping"]
    return True


def _session_data(user: dict, repo) -> pd.DataFrame | None:
    if st.session_state.get("data_owner") != user["id"]:
        _clear_upload()
    if st.session_state.get("dataframe") is None:
        datasets = repo.list_datasets(user["id"])
        if not datasets:
            return None
        if not _activate_dataset(repo, user, datasets[0]["id"]):
            return None
    return st.session_state.get("dataframe")


def _read_uploaded_file(uploaded, repo, user: dict) -> None:
    if uploaded is None:
        return
    content = uploaded.getvalue()
    fingerprint = hashlib.sha256(uploaded.name.encode("utf-8") + content).hexdigest()
    if fingerprint == st.session_state["upload_fingerprint"]:
        return
    _clear_upload()
    max_bytes = 10 * 1024 * 1024
    try:
        result = load_business_file(uploaded.name, content, max_bytes=max_bytes)
        mapping = suggest_mapping(list(result.data.columns))
        dataset_id = repo.save_dataset(
            user["id"], uploaded.name, uploaded.name,
            result.data.to_csv(index=False).encode("utf-8-sig"), mapping,
            len(result.data), [str(column) for column in result.data.columns],
        )
        st.session_state["dataframe"] = result.data
        st.session_state["upload_fingerprint"] = fingerprint
        st.session_state["data_owner"] = user["id"]
        st.session_state["active_dataset_id"] = dataset_id
        st.session_state["upload_notices"] = list(result.notices)
        st.session_state["upload_missing"] = result.missing_by_column
        st.session_state["upload_invalid"] = result.invalid_numeric_by_column
        st.session_state["mapping"] = mapping
        st.success(tr("upload_success"))
    except UploadValidationError as exc:
        st.error(f"{tr('error')}: {exc}")
    except (OSError, sqlite3.Error, ValueError) as exc:
        st.error(f"{tr('error')}: {exc}")


def _mapping_editor(data: pd.DataFrame, repo, user: dict) -> dict[str, str | None]:
    st.subheader(tr("mapping"))
    st.caption(tr("mapping_help"))
    suggested = st.session_state.get("mapping", {})
    output = {}
    cols = st.columns(3)
    for index, role in enumerate(ROLES):
        labels = [tr("unmapped")] + list(data.columns)
        current = suggested.get(role)
        current_index = labels.index(current) if current in labels else 0
        chosen = cols[index % 3].selectbox(
            tr(role), labels, index=current_index, key=f"map_{role}"
        )
        output[role] = None if chosen == tr("unmapped") else chosen
    st.session_state["mapping"] = output
    dataset_id = st.session_state.get("active_dataset_id")
    if dataset_id:
        current = repo.get_dataset(user["id"], dataset_id)
        if current and current["mapping"] != output:
            repo.update_dataset_mapping(user["id"], dataset_id, output)
    return output

def _data_management_view(repo, user: dict) -> None:
    st.title(tr("data_management"))
    datasets = repo.list_datasets(user["id"])
    if not datasets:
        st.info(tr("no_saved_datasets"))
        return
    st.subheader(tr("saved_datasets"))
    st.dataframe(pd.DataFrame([
        {
            "File": item["name"],
            "Rows": item["row_count"],
            "Columns": ", ".join(item["columns"]),
            "Saved": item["created_at"],
        }
        for item in datasets
    ]), use_container_width=True, hide_index=True)
    ids = [item["id"] for item in datasets]
    labels = {
        item["id"]: f'{item["name"]} · {item["row_count"]:,} rows · {item["created_at"]}'
        for item in datasets
    }
    selected_id = st.selectbox(
        tr("select_dataset"), ids, format_func=lambda value: labels[value]
    )
    load_col, delete_col = st.columns(2)
    if load_col.button(tr("load_dataset"), type="primary"):
        if _activate_dataset(repo, user, selected_id):
            st.success(tr("dataset_loaded"))
            st.rerun()
    confirmed = st.checkbox(tr("confirm_delete"))
    if delete_col.button(tr("delete_dataset"), disabled=not confirmed):
        if repo.delete_dataset(user["id"], selected_id):
            if st.session_state.get("active_dataset_id") == selected_id:
                _clear_upload()
            st.success(tr("dataset_deleted"))
            st.rerun()


def _metric(data: dict, key: str, label: str, currency: bool = False) -> None:
    value = data.get(key)
    if value is None:
        st.metric(label, "—")
        st.caption(tr("unavailable"))
    else:
        formatted = f"{value:,.2f}" + (" LYD" if currency else "")
        st.metric(label, formatted)


def _localized_observations(result, data: pd.DataFrame, mapping: dict) -> list[dict[str, str]]:
    if st.session_state["language"] == "en":
        return result.observations
    localized = []
    for item in result.observations:
        title = item["title"]
        if title == "Recorded sales":
            column = mapping.get("amount")
            valid = as_numeric(data[column]).dropna() if column in data else pd.Series(dtype=float)
            text = f"بلغ إجمالي المبيعات المسجلة {valid.sum():,.2f} عبر {len(valid):,} صفاً صالحاً."
            localized.append({"title": "المبيعات المسجلة", "text": text, "source": item["source"]})
        elif title == "Recorded gross difference":
            amount_col, cost_col = mapping.get("amount"), mapping.get("cost")
            paired = pd.DataFrame({
                "amount": as_numeric(data[amount_col]),
                "cost": as_numeric(data[cost_col]),
            }).dropna()
            value = (paired["amount"] - paired["cost"]).sum()
            localized.append({
                "title": "فرق المبيعات والتكاليف المسجلة",
                "text": f"بلغ الفرق بين المبيعات والتكاليف المسجلة {value:,.2f} عبر {len(paired):,} صفوف متطابقة.",
                "source": item["source"],
            })
        elif title == "Highest recorded sales date":
            highest = result.sales_by_date.loc[result.sales_by_date["sales"].idxmax()]
            localized.append({
                "title": "أعلى يوم للمبيعات المسجلة",
                "text": f"سجّل يوم {highest['date']} أعلى إجمالي يومي للمبيعات: {highest['sales']:,.2f}.",
                "source": item["source"],
            })
        elif title == "Top recorded product":
            top = result.sales_by_product.iloc[0]
            localized.append({
                "title": "المنتج الأعلى مبيعاً في الملف",
                "text": f"سجّل المنتج {top['product']} أعلى مجموع للمبيعات: {top['sales']:,.2f}.",
                "source": item["source"],
            })
    return localized


def _insights_view(data: pd.DataFrame, mapping: dict) -> None:
    st.title(tr("smart_insights"))
    st.caption(tr("data_context"))
    result = analyze(data, mapping)
    observations = _localized_observations(result, data, mapping)
    if not observations:
        st.info(tr("no_insights"))
        return
    for item in observations:
        st.info(f"**{item['title']}** — {item['text']}\n\n{tr('source')}: {item['source']}")


def _analysis_view(data: pd.DataFrame, mapping: dict, page: str) -> None:
    result = analyze(data, mapping)
    if page == "dashboard":
        st.title(tr("dashboard"))
        st.caption(tr("dashboard_intro"))
        st.caption(tr("data_context"))
        keys = ["total_sales", "average_sale", "row_count", "product_count"]
        labels = ["total_sales", "average_sale", "row_count", "product_count"]
        columns = st.columns(4)
        for col, key, label in zip(columns, keys, labels):
            with col:
                _metric(result.metrics, key, tr(label), key in ("total_sales", "average_sale"))
        st.subheader(tr("insights"))
        observations = _localized_observations(result, data, mapping)
        if observations:
            for item in observations:
                st.info(f"**{item['title']}** — {item['text']}\n\n{tr('source')}: {item['source']}")
        else:
            st.caption(tr("no_insights"))
        if not result.sales_by_date.empty:
            st.plotly_chart(px.line(result.sales_by_date, x="date", y="sales", markers=True, title=tr("trend")), use_container_width=True)
    elif page == "sales":
        st.title(tr("sales"))
        left, right = st.columns(2)
        with left:
            _metric(result.metrics, "total_sales", tr("total_sales"), True)
        with right:
            _metric(result.metrics, "average_sale", tr("average_sale"), True)
        if result.sales_by_date.empty:
            st.info(tr("not_enough_dates"))
        else:
            st.plotly_chart(px.line(result.sales_by_date, x="date", y="sales", markers=True, title=tr("trend")), use_container_width=True)
    elif page == "products":
        st.title(tr("products"))
        _metric(result.metrics, "product_count", tr("product_count"))
        if result.sales_by_product.empty:
            st.info(tr("not_enough_products"))
        else:
            st.plotly_chart(px.bar(result.sales_by_product.head(30), x="product", y="sales", title=tr("product_sales")), use_container_width=True)
            st.dataframe(result.sales_by_product, use_container_width=True, hide_index=True)
    elif page == "finance":
        st.title(tr("finance"))
        left, right = st.columns(2)
        with left:
            _metric(result.metrics, "total_sales", tr("total_sales"), True)
        with right:
            _metric(result.metrics, "gross_profit", tr("gross_profit"), True)
        st.caption(tr("financial_note"))
    elif page == "inventory":
        st.title(tr("inventory"))
        left, right = st.columns(2)
        with left:
            _metric(result.metrics, "stock_total", tr("stock_total"))
        with right:
            _metric(result.metrics, "quantity_sold", tr("quantity_sold"))
        st.caption(tr("inventory_note"))
    return


def _upload_view() -> None:
    st.title(tr("upload"))
    uploaded = st.file_uploader(tr("upload_file"), type=["csv", "xls", "xlsx"], help=tr("upload_help"))
    user = st.session_state["user"]
    repo = get_repository()
    _read_uploaded_file(uploaded, repo, user)
    data = _session_data(user, repo)
    if data is None:
        st.info(tr("no_data"))
        return
    for notice in st.session_state.get("upload_notices", []):
        st.warning(notice)
    _mapping_editor(data, repo, user)
    st.subheader(tr("preview"))
    a, b = st.columns(2)
    a.metric(tr("rows"), f"{len(data):,}")
    b.metric(tr("columns"), len(data.columns))
    st.dataframe(data.head(200), use_container_width=True, hide_index=True)
    missing = st.session_state.get("upload_missing", {})
    if any(missing.values()):
        st.subheader(tr("missing_values"))
        st.dataframe(pd.DataFrame([{"column": k, "missing": v} for k, v in missing.items() if v]), hide_index=True)
    invalid = st.session_state.get("upload_invalid", {})
    if invalid:
        st.subheader(tr("invalid_numeric"))
        st.dataframe(pd.DataFrame([{"column": k, "invalid numeric values": v} for k, v in invalid.items()]), hide_index=True)
    numeric_issues = analyze(data, st.session_state.get("mapping", {})).validation
    if numeric_issues:
        st.warning(f"{tr('invalid_numeric')}: {numeric_issues}")
    st.download_button(
        tr("clean_download"), data=data.to_csv(index=False).encode("utf-8-sig"),
        file_name="miyar-cleaned-data.csv", mime="text/csv",
    )


def _payments_view(repo, user: dict) -> None:
    st.title(tr("plans"))
    st.subheader(tr("plans_heading"))
    plans = repo.list_plans()
    if plans:
        st.dataframe(pd.DataFrame([
            {"Plan": p["name"], "Price (LYD)": f'{p["price_lyd"]:,.2f}', "Description": p["description"]}
            for p in plans
        ]), use_container_width=True, hide_index=True)
        st.caption(tr("bank_instructions"))
        with st.form("receipt_form"):
            plan_names = {f'{plan["name"]} — {plan["price_lyd"]:,.2f} LYD': plan["id"] for plan in plans}
            selected = st.selectbox(tr("choose_plan"), list(plan_names))
            receipt = st.file_uploader(tr("receipt"), type=["pdf", "png", "jpg", "jpeg"], help=tr("receipt_help"), key="receipt_upload")
            submitted = st.form_submit_button(tr("submit_receipt"), type="primary")
        if submitted:
            if receipt is None:
                st.error("Choose a receipt file.")
            else:
                content = receipt.getvalue()
                suffix = Path(receipt.name).suffix.lower()
                max_receipt = 5 * 1024 * 1024
                signatures = {
                    ".pdf": content.startswith(b"%PDF-"),
                    ".png": content.startswith(b"\x89PNG\r\n\x1a\n"),
                    ".jpg": content.startswith(b"\xff\xd8\xff"),
                    ".jpeg": content.startswith(b"\xff\xd8\xff"),
                }
                if len(content) > max_receipt or not signatures.get(suffix, False):
                    st.error("Receipt must be a valid PDF/JPEG/PNG file no larger than 5 MB.")
                else:
                    directory = Path(os.environ.get("MIYAR_DATA_DIR", "data")).resolve() / "receipts"
                    directory.mkdir(parents=True, exist_ok=True)
                    stored_path = directory / f"{secrets.token_hex(24)}{suffix}"
                    try:
                        stored_path.write_bytes(content)
                        repo.create_payment_request(user["id"], plan_names[selected], str(stored_path), receipt.name)
                        st.success(tr("receipt_success"))
                        st.rerun()
                    except Exception:
                        stored_path.unlink(missing_ok=True)
                        st.error("Could not save this receipt. Please retry.")
    else:
        st.info(tr("no_plans"))
    st.caption(tr("subscription_access"))
    payments = repo.list_user_payments(user["id"])
    if payments:
        st.subheader(tr("my_payments"))
        for item in payments:
            status = item["receipt_status"]
            status_label = tr(status) if status in ("pending", "approved", "rejected") else status
            st.write(f"**{item['plan_name']}** · {item['price_lyd']:,.2f} LYD · {tr('status')}: {status_label} · Subscription: {item['subscription_status']}")
            if item["note"]:
                st.caption(item["note"])


def _admin_view(repo, user: dict) -> None:
    st.title(tr("administration"))
    plan_tab, receipt_tab, users_tab = st.tabs([tr("admin_plans"), tr("review_receipts"), tr("users")])
    with plan_tab:
        with st.form("create_plan_form"):
            name = st.text_input(tr("plan_name"))
            price = st.number_input(tr("price"), min_value=0.0, step=1.0, format="%.2f")
            description = st.text_area(tr("description"))
            submitted = st.form_submit_button(tr("create_plan"), type="primary")
        if submitted:
            try:
                repo.create_plan(user["id"], name, price, description)
                st.success(tr("success"))
                st.rerun()
            except (ValueError, PermissionError) as exc:
                st.error(str(exc))
        plans = repo.list_plans(include_inactive=True)
        if plans:
            st.dataframe(pd.DataFrame([
                {"Name": p["name"], "Price (LYD)": p["price_lyd"], "Description": p["description"]}
                for p in plans
            ]), use_container_width=True, hide_index=True)
    with receipt_tab:
        receipts = repo.list_pending_receipts()
        if not receipts:
            st.info(tr("no_receipts"))
        for item in receipts:
            with st.container(border=True):
                st.write(f"**{item['display_name']}** ({item['email']}) · {item['plan_name']} · {item['price_lyd']:,.2f} LYD · {item['original_name']}")
                path = Path(item["file_path"])
                if path.is_file():
                    st.download_button(
                        tr("receipt_download"), data=path.read_bytes(), file_name=item["original_name"],
                        key=f"receipt_{item['receipt_id']}",
                    )
                note = st.text_input(tr("review_note"), key=f"note_{item['receipt_id']}")
                approve_col, reject_col = st.columns(2)
                if approve_col.button(tr("approve"), key=f"approve_{item['receipt_id']}"):
                    try:
                        repo.verify_receipt(user["id"], item["receipt_id"], True, note)
                        st.success(tr("approved"))
                        st.rerun()
                    except (ValueError, PermissionError) as exc:
                        st.error(str(exc))
                if reject_col.button(tr("reject"), key=f"reject_{item['receipt_id']}"):
                    try:
                        repo.verify_receipt(user["id"], item["receipt_id"], False, note)
                        st.success(tr("rejected"))
                        st.rerun()
                    except (ValueError, PermissionError) as exc:
                        st.error(str(exc))
    with users_tab:
        st.dataframe(pd.DataFrame(repo.list_users()), use_container_width=True, hide_index=True)


def main() -> None:
    _init_state()
    _theme()
    repo = get_repository()
    if st.session_state.get("user") is None:
        _auth_screen(repo)
        return

    user = st.session_state["user"]
    with st.sidebar:
        st.title(tr("title"))
        st.caption(f"{tr('welcome')}, {user['display_name']}")
        if st.button(tr("logout")):
            _clear_upload()
            st.session_state["user"] = None
            st.rerun()
        language = st.radio(tr("language"), ["English", "العربية"], index=0 if st.session_state["language"] == "en" else 1)
        st.session_state["language"] = "ar" if language == "العربية" else "en"
        pages = ["dashboard", "upload", "data_management", "sales", "products", "finance", "inventory", "smart_insights", "reports", "plans"]
        if user["role"] == "admin":
            pages.append("administration")
        page = st.radio(tr("choose_action"), pages, format_func=tr, label_visibility="collapsed")
    _theme()

    if page == "upload":
        _upload_view()
    elif page == "data_management":
        _data_management_view(repo, user)
    elif page == "smart_insights":
        frame = _session_data(user, repo)
        if frame is None:
            st.title(tr("smart_insights"))
            st.info(tr("no_data"))
        else:
            _insights_view(frame, st.session_state.get("mapping", {}))
    elif page in ("dashboard", "sales", "products", "finance", "inventory"):
        frame = _session_data(user, repo)
        if frame is None:
            st.title(tr(page))
            st.info(tr("no_data"))
        else:
            _analysis_view(frame, st.session_state.get("mapping", {}), page)
    elif page == "reports":
        st.title(tr("reports"))
        frame = _session_data(user, repo)
        if frame is None:
            st.info(tr("no_data"))
        else:
            result = analyze(frame, st.session_state.get("mapping", {}))
            st.caption(tr("report_note"))
            st.download_button(tr("report_download"), data=create_pdf_report(result, st.session_state["language"]),
                               file_name="miyar-business-report.pdf", mime="application/pdf")
    elif page == "plans":
        _payments_view(repo, user)
    elif page == "administration" and user["role"] == "admin":
        _admin_view(repo, user)


if __name__ == "__main__":
    _init_state()
    main()
