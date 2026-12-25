
import streamlit as st

from services.alert_service import (
    get_expiry_alerts,
    get_low_stock_alerts,
    get_alert_summary
)


def render_alert_page():

    st.title("⚠️ 药品智能预警中心")
    st.caption("PetMed AI · 药品效期与库存风险监控")

    st.divider()

    # 设置临期提醒天数
    alert_days = st.selectbox(
        "临期预警范围",
        [7, 15, 30, 60, 90],
        index=2,
        format_func=lambda x: f"未来{x}天内到期"
    )

    # 获取预警数据
    summary = get_alert_summary(alert_days)

    # 数据统计
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "已过期批次",
        summary["expired_count"]
    )

    col2.metric(
        "即将过期批次",
        summary["expiring_count"]
    )

    col3.metric(
        "库存不足药品",
        summary["low_stock_count"]
    )

    col4.metric(
        "预警总数",
        summary["total_alert_count"]
    )

    st.divider()

    # 过期和临期预警
    st.subheader("📅 药品效期预警")

    expiry_alerts = get_expiry_alerts(alert_days)

    if expiry_alerts:

        for item in expiry_alerts:

            if item["status"] == "已过期":

                st.error(
                    f"已过期：{item['name']} | "
                    f"批次：{item['batch_no']} | "
                    f"有效期：{item['expiry_date']}"
                )

            else:

                st.warning(
                    f"即将过期：{item['name']} | "
                    f"批次：{item['batch_no']} | "
                    f"剩余：{item['remaining_days']}天"
                )

        st.dataframe(
            expiry_alerts,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.success("目前没有过期或临期药品。")

    st.divider()

    # 库存不足预警
    st.subheader("📦 库存不足预警")

    low_stock_alerts = get_low_stock_alerts()

    if low_stock_alerts:

        st.dataframe(
            low_stock_alerts,
            use_container_width=True,
            hide_index=True
        )

        st.warning(
            f"当前有 {len(low_stock_alerts)} 种药品库存不足，"
            "请关注采购和补货。"
        )

    else:

        st.success("目前所有药品库存均达到预警标准。")

    st.divider()

    # 风险处理说明
    st.subheader("🛡️ 风险处理建议")

    st.markdown("""
    - 已过期药品：立即隔离，禁止正常发放和使用。
    - 临期药品：核查剩余库存、使用需求和有效期。
    - 库存不足：结合近期消耗和采购周期安排补货。
    - 预警结果：需要工作人员核实后处理。
    """)
