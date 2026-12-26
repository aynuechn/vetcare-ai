
import streamlit as st
from datetime import datetime
import extra_streamlit_components as stx

from database.db import init_database
from services.auth_service import verify_remember_token

st.set_page_config(
    page_title="VetCare AI",
    page_icon="🐾",
    layout="wide"
)

import os
from database import db as database_db
from database.demo_data import init_demo_data


def get_demo_setting(name, default=""):
    try:
        return st.secrets.get(
            name,
            os.getenv(name, default)
        )
    except FileNotFoundError:
        return os.getenv(name, default)


# Include schema changes in the cache key across Streamlit hot deployments.
DEMO_SCHEMA_VERSION = 2


@st.cache_resource
def prepare_demo_database(password, db_path, schema_version):

    if not password or len(password) < 12:
        raise ValueError("尚未配置有效的演示密码")

    database_db.init_database()
    init_demo_data(password)

    return True

DEMO_MODE = str(
    get_demo_setting("VETCARE_DEMO_MODE", "0")
).strip() == "1"


if DEMO_MODE:

    database_db.DB_PATH = (
        database_db.BASE_DIR / "vetcare_demo.db"
    )

    try:
        prepare_demo_database(
            get_demo_setting("VETCARE_DEMO_PASSWORD"),
            str(database_db.DB_PATH),
            DEMO_SCHEMA_VERSION,
        )
    except Exception as e:
        import traceback
        import sys

        traceback.print_exc(file=sys.stdout)
        sys.stdout.flush()

        st.error(f"演示环境初始化失败：{type(e).__name__}")
        st.stop()

    st.sidebar.info("作品集演示版 · 请仅使用模拟数据，云端 SQLite 数据可能因重启而重置")

else:
    init_database()
# ==============================
# VetCare AI 全局视觉主题
# ==============================

st.markdown("""
<style>

/* 全局背景 */
.stApp {
    background-color: #F5F8F7;
    color: #243C3B;
    font-family: "Microsoft YaHei", sans-serif;
}

/* 主内容区域 */
.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1500px;
}

/* 顶部标题 */
h1 {
    color: #174B48 !important;
    font-weight: 750 !important;
    letter-spacing: -0.5px;
}

h2, h3 {
    color: #205B55 !important;
    font-weight: 650 !important;
}

/* 侧边栏 */
section[data-testid="stSidebar"] {
    background-color: #EAF4F1;
    border-right: 1px solid #D9E9E4;
}

section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2 {
    color: #174B48 !important;
}

/* 侧边栏导航 */
section[data-testid="stSidebar"] [data-testid="stRadio"] label {
    color: #315B55;
    font-weight: 550;
}

/* 指标卡片 */
[data-testid="stMetric"] {
    background: #FFFFFF;
    padding: 20px;
    border-radius: 15px;
    border: 1px solid #E2ECE8;
    box-shadow: 0 3px 12px rgba(30, 80, 70, 0.04);
}

[data-testid="stMetricLabel"] {
    color: #718984 !important;
}

[data-testid="stMetricValue"] {
    color: #167F73 !important;
    font-weight: 750;
}

/* 普通卡片和容器 */
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 15px;
    border-color: #E0EBE7;
}

/* 按钮 */
.stButton > button,
.stFormSubmitButton > button {
    background-color: #168C83;
    color: white;
    border: none;
    border-radius: 10px;
    padding: 9px 20px;
    font-weight: 600;
    transition: all 0.2s ease;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background-color: #116E67;
    color: white;
    border: none;
    box-shadow: 0 4px 12px rgba(22, 140, 131, 0.18);
}

/* 输入框 */
.stTextInput input,
.stNumberInput input,
.stDateInput input {
    border-radius: 9px;
    border-color: #D9E6E1;
    background-color: #FFFFFF;
}

/* 下拉框 */
.stSelectbox [data-baseweb="select"] > div {
    border-radius: 9px;
    border-color: #D9E6E1;
}

/* 数据表格 */
[data-testid="stDataFrame"] {
    border: 1px solid #E0EBE7;
    border-radius: 12px;
    overflow: hidden;
}

/* 分割线 */
hr {
    border-color: #DFEAE6;
}

/* 提示框 */
[data-testid="stAlert"] {
    border-radius: 12px;
}

/* 标签页 */
button[data-baseweb="tab"] {
    color: #54716B;
    font-weight: 600;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: #168C83;
}

/* 隐藏 Streamlit 默认装饰 */
#MainMenu {
    visibility: hidden;
}

footer {
    visibility: hidden;
}

/* 隐藏 Streamlit 自动生成的页面导航 */
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] {
    display: none;
}

</style>
""", unsafe_allow_html=True)

# ==============================
# 全局视觉主题结束
# ==============================

from pages.login import render_login_page
# ==============================
# Cookie 登录状态管理
# ==============================

cookie_manager = stx.CookieManager(
    key="vetcare_cookie_manager"
)

remember_token = cookie_manager.get(
    "vetcare_remember_token"
)

# 当前没有登录时，尝试自动登录
if "user" not in st.session_state and remember_token:

    remembered_user = verify_remember_token(
        remember_token
    )

    if remembered_user:
        st.session_state["user"] = remembered_user
# 检查当前登录状态
if "user" not in st.session_state:

    render_login_page(cookie_manager)

    st.stop()

# 获取当前登录工作人员
current_user = st.session_state["user"]

# 显示当前工作人员
st.sidebar.success(
    f"当前登录：{current_user['name']}"
)

st.sidebar.caption(
    f"账号：{current_user['username']}"
)

# 退出登录
if st.sidebar.button("退出登录"):

    token = cookie_manager.get(
        "vetcare_remember_token"
    )

    if token:
        from services.auth_service import delete_remember_token

        delete_remember_token(token)

        cookie_manager.delete(
            "vetcare_remember_token",
            key="logout_remember_token"
        )

    for key in list(st.session_state):
        if key.startswith("dw_"):
            del st.session_state[key]
    del st.session_state["user"]

    st.rerun()


st.title("🐾 VetCare AI")
st.caption("宠物医院智能管理系统")
st.divider()

st.sidebar.title("系统导航")

menu = st.sidebar.radio(
    "请选择功能",
    [
        "系统首页",
        "药品管理",
        "库存管理",
        "驱虫套餐管理",
        "效期预警",
        "数据分析",
        "AI 智能助手",
        "报表中心",
        "操作审计中心",
        "工作人员管理"
    ]
)

if menu == "系统首页":

    # 导入现有数据服务
    from services.dashboard_service import (
        get_dashboard_metrics,
        get_category_stock,
        get_stock_trend
    )

    from services.alert_service import (
        get_expiry_alerts,
        get_low_stock_alerts,
        get_alert_summary
    )

    # 获取真实数据库数据
    metrics = get_dashboard_metrics()

    alert_summary = get_alert_summary(30)

    expiry_alerts = get_expiry_alerts(30)

    low_stock_alerts = get_low_stock_alerts()

    # ==========================
    # 1. 品牌欢迎区域
    # ==========================

    st.markdown("""
    <div style="
        background: linear-gradient(120deg, #E4F3ED, #F3F9F6);
        padding: 30px;
        border-radius: 18px;
        border: 1px solid #D9EAE2;
        margin-bottom: 25px;
    ">
        <div style="font-size: 42px;">
            🐾 🐱 🐶
        </div>
        <h1 style="
            color: #175B51;
            font-size: 32px;
            margin-bottom: 8px;
        ">
            欢迎来到 VetCare AI
        </h1>
        <p style="
            color: #52766E;
            font-size: 16px;
            margin-bottom: 0;
        ">
            让宠物医疗管理更智能、更高效。
        </p>
        <p style="
            color: #78938B;
            font-size: 13px;
        ">
            药品管理 · 库存监控 · 效期预警 · 智能运营
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("📊 核心运营数据")

    # ==========================
    # 2. 核心指标卡片
    # ==========================

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "💊 药品总数",
        metrics["medicine_count"],
        help="系统已登记的药品种类数量"
    )

    col2.metric(
        "📦 库存总量",
        metrics["total_stock"],
        help="所有药品批次的库存数量之和"
    )

    col3.metric(
        "🟠 临期药品批次",
        alert_summary["expiring_count"],
        help="未来30天内到期的药品批次"
    )

    col4.metric(
        "🔴 过期药品批次",
        alert_summary["expired_count"],
        help="已经超过有效期的药品批次"
    )

    st.divider()

    # ==========================
    # 3. 库存风险预警
    # ==========================

    st.subheader("⚠️ 库存风险预警")

    alert_col1, alert_col2 = st.columns(2)

    with alert_col1:

        st.markdown("#### 🔴 效期风险")

        st.metric(
            "效期风险批次数",
            alert_summary["expired_count"]
            + alert_summary["expiring_count"]
        )

        if expiry_alerts:

            st.dataframe(
                expiry_alerts[:5],
                use_container_width=True,
                hide_index=True
            )

            st.caption("仅展示前5条记录，完整记录请进入效期预警页面。")

        else:

            st.success("目前没有临期或过期药品。")

    with alert_col2:

        st.markdown("#### 📦 库存不足")

        st.metric(
            "库存不足药品种类",
            len(low_stock_alerts)
        )

        if low_stock_alerts:

            st.dataframe(
                low_stock_alerts[:5],
                use_container_width=True,
                hide_index=True
            )

            st.caption("仅展示前5条记录，完整记录请进入效期预警页面。")

        else:

            st.success("目前没有库存不足的药品。")

    st.divider()

    # ==========================
    # 4. 快捷功能入口
    # ==========================

    st.subheader("🚀 系统功能")

    quick_col1, quick_col2, quick_col3 = st.columns(3)

    with quick_col1:
        st.markdown("""
        <div style="
            background:#FFFFFF;
            padding:20px;
            border-radius:14px;
            border:1px solid #DDEAE5;
        ">
            <div style="font-size:30px;">💊</div>
            <h4 style="color:#205B55;">药品管理</h4>
            <p style="color:#78938B;font-size:13px;">
                药品档案、规格及分类管理
            </p>
        </div>
        """, unsafe_allow_html=True)

    with quick_col2:
        st.markdown("""
        <div style="
            background:#FFFFFF;
            padding:20px;
            border-radius:14px;
            border:1px solid #DDEAE5;
        ">
            <div style="font-size:30px;">📦</div>
            <h4 style="color:#205B55;">库存管理</h4>
            <p style="color:#78938B;font-size:13px;">
                药品入库、出库及批次管理
            </p>
        </div>
        """, unsafe_allow_html=True)

    with quick_col3:
        st.markdown("""
        <div style="
            background:#FFFFFF;
            padding:20px;
            border-radius:14px;
            border:1px solid #DDEAE5;
        ">
            <div style="font-size:30px;">📊</div>
            <h4 style="color:#205B55;">数据分析</h4>
            <p style="color:#78938B;font-size:13px;">
                库存统计及运营数据分析
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.divider()


    # ==========================
    # 5. 系统信息
    # ==========================

    info_col1, info_col2 = st.columns(2)

    with info_col1:

        st.caption(
            f"👤 当前操作人员：{current_user['name']}"
        )

    with info_col2:

        st.caption(
            f"🕒 系统时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    # ==========================
    # 6. 库存分类与出入库趋势
    # ==========================

    import pandas as pd

    st.subheader("📊 药品库存数据分析")

    chart_col1, chart_col2 = st.columns(2)

    # 左侧：药品分类库存分布
    with chart_col1:

        st.markdown("#### 📦 分类库存分布")

        category_data = get_category_stock()

        if category_data:

            category_df = pd.DataFrame(category_data)

            category_df = category_df[
                category_df["category"].notna()
            ]

            category_df = category_df[
                category_df["total_stock"] > 0
            ]

            if not category_df.empty:

                category_df = category_df.set_index("category")

                st.bar_chart(
                    category_df["total_stock"],
                    height=300,
                    color="#168C83"
                )

            else:
                st.info("目前暂无有效分类库存数据。")

        else:
            st.info("目前暂无药品分类数据。")

    # 右侧：近7天出入库趋势
    with chart_col2:

        st.markdown("#### 📈 近7天出入库趋势")

        trend_data = get_stock_trend(7)

        if trend_data:

            trend_df = pd.DataFrame(trend_data)

            trend_df = trend_df.set_index("record_date")

            trend_df = trend_df[
                ["stock_in", "stock_out"]
            ]

            trend_df.columns = ["入库数量", "出库数量"]

            st.line_chart(
                trend_df,
                height=300
            )

        else:
            st.info("近7天暂无出入库记录。")

    st.caption(
        "数据来源：VetCare AI 药品库存数据库。"
        "图表随库存操作记录自动更新。"
    )

elif menu == "药品管理":
    from pages.medicine import render_medicine_page
    
    render_medicine_page()
elif menu == "库存管理":
    from pages.inventory import render_inventory_page
    
    render_inventory_page()
elif menu == "驱虫套餐管理":
    from pages.deworming import render_deworming_page

    render_deworming_page()
elif menu == "效期预警":
    st.subheader("效期预警")
    from pages.alerts import render_alert_page

    render_alert_page()
elif menu == "数据分析":
    from pages.dashboard import render_dashboard_page

    render_dashboard_page()
elif menu == "AI 智能助手":
    from pages.assistant import render_assistant_page
    
    render_assistant_page()
elif menu == "报表中心":
    from pages.reports import render_reports_page

    render_reports_page()
elif menu == "操作审计中心":
    from pages.operation_logs import render_operation_logs_page

    render_operation_logs_page()
elif menu == "工作人员管理":
    from pages.staff import render_staff_page

    render_staff_page()