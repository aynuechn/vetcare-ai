
import streamlit as st
import pandas as pd
from datetime import date

from services.operation_log_service import (
    get_operation_logs,
    get_operation_log_summary
)

from services.staff_service import get_all_staff


def render_operation_logs_page():

    st.title("📋 操作审计中心")
    st.caption("PetMed AI · 药品库存操作追踪与工作人员审计")

    # =========================
    # 一、统计指标
    # =========================

    summary = get_operation_log_summary()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("操作总次数", summary["total_count"])
    col2.metric("入库次数", summary["stock_in_count"])
    col3.metric("出库次数", summary["stock_out_count"])
    col4.metric("操作人员数", summary["staff_count"])

    st.divider()

    # =========================
    # 二、筛选区域
    # =========================

    st.subheader("🔎 操作记录筛选")

    staff_list = get_all_staff(include_inactive=True)

    staff_options = {
        "全部工作人员": None
    }

    for staff in staff_list:
        staff_options[
            f'{staff["name"]}（{staff["role"] or "未设置职位"}）'
        ] = staff["id"]

    col1, col2, col3 = st.columns(3)

    with col1:
        selected_staff = st.selectbox(
            "工作人员",
            list(staff_options.keys())
        )

    with col2:
        action_label = st.selectbox(
            "操作类型",
            ["全部操作", "入库", "出库"]
        )

    with col3:
        keyword = st.text_input(
            "搜索药品名称、批次或人员",
            placeholder="请输入关键词"
        )

    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "开始日期",
            value=date.today().replace(day=1)
        )

    with col2:
        end_date = st.date_input(
            "结束日期",
            value=date.today()
        )

    if start_date > end_date:
        st.error("开始日期不能晚于结束日期")
        return

    # =========================
    # 三、查询数据
    # =========================

    action_map = {
        "全部操作": None,
        "入库": "IN",
        "出库": "OUT"
    }

    try:
        logs = get_operation_logs(
            staff_id=staff_options[selected_staff],
            action=action_map[action_label],
            keyword=keyword,
            start_date=start_date.isoformat(),
            end_date=end_date.isoformat(),
            limit=500
        )

    except Exception as error:
        st.error(f"查询失败：{error}")
        return

    st.divider()

    st.subheader("📑 操作记录")

    st.caption(f"当前筛选结果：{len(logs)} 条")

    if not logs:
        st.info("当前筛选条件下没有操作记录。")
        return

    # =========================
    # 四、数据展示
    # =========================

    display_data = []

    for log in logs:
        display_data.append({
            "操作时间": log["created_at"],
            "操作人员": log["staff_name_snapshot"],
            "操作类型": (
                "入库" if log["action"] == "IN" else "出库"
            ),
            "药品名称": log["medicine_name_snapshot"],
            "批次编号": log["batch_no_snapshot"] or "",
            "操作数量": log["quantity"],
            "备注": log["note"] or ""
        })

    df = pd.DataFrame(display_data)

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

    # =========================
    # 五、Excel 导出
    # =========================

    st.divider()

    st.subheader("📥 导出审计记录")

    import io

    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:
        df.to_excel(
            writer,
            index=False,
            sheet_name="操作审计记录"
        )

    st.download_button(
        label="下载 Excel 审计报表",
        data=output.getvalue(),
        file_name=f"PetMed_AI_操作审计_{date.today()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
