
import streamlit as st
from datetime import date

from services.export_service import export_petmed_report


def render_reports_page():

    st.title("📊 PetMed AI 报表中心")

    st.caption(
        "宠物医院智能药品管理系统 · 数据导出中心"
    )

    st.divider()

    st.subheader("📁 药品管理 Excel 报表")

    st.write(
        "系统将自动读取 SQLite 数据库，"
        "生成包含五张工作表的完整 Excel 报表。"
    )

    # 报表内容说明
    report_items = [
        "药品基础信息",
        "批次库存明细",
        "药品效期预警",
        "出入库流水",
        "库存不足清单"
    ]

    for index, item in enumerate(report_items, 1):
        st.write(f"{index}. {item}")

    st.divider()

    st.subheader("⬇️ 下载报表")

    st.info(
        "点击生成按钮后，系统会读取当前数据库中的最新数据。"
    )

    if st.button(
        "生成 Excel 报表",
        use_container_width=True
    ):

        try:

            with st.spinner("正在生成 Excel 报表..."):

                excel_data = export_petmed_report()

                st.session_state["petmed_excel_data"] = excel_data

                st.session_state["petmed_excel_date"] = (
                    date.today().isoformat()
                )

            st.success("Excel 报表生成成功！")

        except Exception as e:

            st.error(f"报表生成失败：{e}")

    # 下载按钮
    excel_data = st.session_state.get(
        "petmed_excel_data"
    )

    report_date = st.session_state.get(
        "petmed_excel_date",
        date.today().isoformat()
    )

    if excel_data:

        st.download_button(
            label="📥 下载 PetMed AI Excel 报表",
            data=excel_data,
            file_name=f"PetMed_AI_药品管理报表_{report_date}.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            use_container_width=True
        )

    st.divider()

    st.caption(
        "提示：报表包含药品基础信息、批次库存、效期预警、"
        "出入库记录和库存不足清单。"
    )
