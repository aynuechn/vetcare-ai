
import streamlit as st
import pandas as pd

from services.dashboard_service import (
    get_dashboard_metrics,
    get_category_stock,
    get_stock_trend
)

from services.alert_service import get_alert_summary


def render_dashboard_page():

    st.title("🐾 PetMed AI")
    st.caption("宠物医院智能药品管理系统 · 数据总览")

    st.divider()

    # 获取真实数据
    metrics = get_dashboard_metrics()
    alerts = get_alert_summary(30)

    # 核心数据卡片
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "药品种类",
        metrics["medicine_count"]
    )

    col2.metric(
        "库存总量",
        metrics["total_stock"]
    )

    col3.metric(
        "临期批次",
        alerts["expiring_count"]
    )

    col4.metric(
        "过期批次",
        alerts["expired_count"]
    )

    st.divider()

    # 药品分类统计
    st.subheader("📊 药品分类库存统计")

    category_data = get_category_stock()

    if category_data:

        df_category = pd.DataFrame(category_data)

        df_category = df_category.rename(
            columns={
                "category": "药品分类",
                "total_stock": "库存数量"
            }
        )

        st.bar_chart(
            df_category,
            x="药品分类",
            y="库存数量"
        )

    else:

        st.info("暂无药品分类数据。")

    st.divider()

    # 最近7天出入库趋势
    st.subheader("📈 最近7天出入库趋势")

    trend_data = get_stock_trend(7)

    if trend_data:

        df_trend = pd.DataFrame(trend_data)

        df_trend = df_trend.rename(
            columns={
                "record_date": "日期",
                "stock_in": "入库数量",
                "stock_out": "出库数量"
            }
        )

        df_trend = df_trend.set_index("日期")

        st.line_chart(
            df_trend[
                ["入库数量", "出库数量"]
            ]
        )

    else:

        st.info("最近7天暂无出入库记录。")

    st.divider()

    # 库存不足提醒
    st.subheader("⚠️ 库存风险提示")

    if alerts["total_alert_count"] > 0:

        st.warning(
            f"""
            当前系统检测到：

            - 已过期批次：{alerts['expired_count']} 个
            - 即将过期批次：{alerts['expiring_count']} 个
            - 库存不足药品：{alerts['low_stock_count']} 种

            请前往效期预警页面查看详情。
            """
        )

    else:

        st.success("当前没有检测到库存和效期预警。")
