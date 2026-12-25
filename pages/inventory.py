
import streamlit as st
from datetime import date
from io import BytesIO
import pandas as pd

from services.excel_import_service import (
    create_inventory_import_template,
    import_inventory_excel
)
from services.medicine_service import get_all_medicines
from services.staff_service import get_all_staff

from services.inventory_service import (
    stock_in,
    stock_out,
    stock_out_fefo,
    get_inventory_batches,
    get_stock_summary,
    get_inventory_logs,
    reverse_inventory_log,
    reverse_fefo_operation
)

def render_excel_import_section():

    st.subheader("📥 Excel 批量导入")

    st.caption("批量导入药品信息和批次库存。")

    # 下载模板
    template = create_inventory_import_template()

    st.download_button(
        label="下载 Excel 导入模板",
        data=template,
        file_name="excel_import_template.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    uploaded_file = st.file_uploader(
        "上传填写好的 Excel 文件",
        type=["xlsx"],
        key="inventory_excel_uploader"
    )

    if uploaded_file is None:
        return

    try:
        file_bytes = uploaded_file.getvalue()

        sheets = pd.read_excel(
            BytesIO(file_bytes),
            sheet_name=None,
            dtype=object
        )

        st.success("Excel 文件读取成功！")

        for sheet_name, dataframe in sheets.items():
            st.markdown(f"**{sheet_name}**")
            st.dataframe(dataframe, hide_index=True)

    except Exception as e:
        st.error(f"Excel 文件读取失败：{e}")
        return

    confirm = st.checkbox(
        "我已检查数据，确认批量导入",
        key="confirm_excel_import"
    )

    if st.button(
        "开始批量导入",
        type="primary",
        disabled=not confirm
    ):

        try:
            current_user = st.session_state.get("user", {})
            staff_id = current_user.get("staff_id")

            if staff_id is None:
                st.error("无法获取当前操作人员，请重新登录。")
                return

            result = import_inventory_excel(
                file_bytes,
                staff_id=staff_id
            )

            st.session_state["excel_import_result"] = result
            st.rerun()

        except Exception as e:
            st.error(f"导入失败：{e}")
    result = st.session_state.pop(
        "excel_import_result",
        None
    )

    if result:
        st.success("Excel 批量导入成功！")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "新增药品",
            result["new_medicines"]
        )

        col2.metric(
            "新增批次",
            result["new_batches"]
        )

        col3.metric(
            "入库总数量",
            result["total_quantity"]
        )


def render_inventory_page():

    st.title("📦 库存管理")
    st.caption("PetMed AI · 药品库存管理中心")

    st.divider()
    render_excel_import_section()

    st.divider()
    # 库存概览
    summary = get_stock_summary()

    total_medicines = len(summary)

    total_stock = sum(
        item["total_stock"] for item in summary
    )

    low_stock = sum(
        1 for item in summary
        if item["total_stock"] <= item["min_stock"]
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("药品种类", total_medicines)
    col2.metric("库存总量", total_stock)
    col3.metric("库存不足药品", low_stock)

    st.divider()


    medicines = get_all_medicines()

    if not medicines:
        st.warning("请先在药品管理页面添加药品。")
        return

    # 获取所有在职工作人员
    active_staff = get_all_staff()

    # 建立工作人员姓名与ID的对应关系
    staff_options = {
        f"{s['name']}（ID:{s['id']}）": s["id"]
        for s in active_staff
    }

    # 检查工作人员
    if not active_staff:
        st.warning(
            "目前没有在职工作人员，请先进入工作人员管理页面添加工作人员。"
        )

    # 创建下拉菜单选项
    staff_names = (
        list(staff_options.keys())
        if staff_options
        else ["暂无在职工作人员"]
    )

    # 创建药品选项
    medicine_options = {
        f"{m['name']}（ID:{m['id']}）": m["id"]
        for m in medicines
    }


    # 药品入库
    st.subheader("➕ 药品入库")

    with st.form("stock_in_form"):

        selected_name = st.selectbox(
            "选择药品",
            list(medicine_options.keys()),
            key="stock_in_medicine"
        )

        batch_no = st.text_input("批次号")

        production_date = st.text_input(
            "生产日期",
            placeholder="2026-06-01"
        )

        expiry_date = st.text_input(
            "有效期",
            placeholder="2027-06-01"
        )

        quantity = st.number_input(
            "入库数量",
            min_value=1,
            value=1,
            step=1
        )

        note = st.text_input("备注")

        selected_in_staff = st.selectbox(
            "入库操作人员",
            staff_names,
            key="stock_in_staff"
        )

        submit_in = st.form_submit_button(
            "确认入库",
            use_container_width=True
        )

    if submit_in:

        if not active_staff:
            st.error("请先添加在职工作人员！")

        else:
            try:
                stock_in(
                    medicine_options[selected_name],
                    batch_no,
                    production_date,
                    expiry_date,
                    int(quantity),
                    note,
                    staff_id=staff_options[selected_in_staff]
                )

                st.success("入库成功！")
                st.rerun()

            except Exception as e:
                st.error(f"入库失败：{e}")

    st.divider()
    # 药品出库
    st.subheader("➖ 药品出库")

    batches = get_inventory_batches()

    available_batches = [
        b for b in batches
        if b["quantity"] > 0
    ]

    if available_batches:

        batch_options = {
            (
                f"{b['name']} | {b['batch_no']} | "
                f"剩余{b['quantity']}{b['unit']} | "
                f"效期{b['expiry_date']}"
            ): b
            for b in available_batches
        }

        with st.form("stock_out_form"):

            selected_batch_name = st.selectbox(
                "选择出库批次",
                list(batch_options.keys())
            )

            selected_batch = batch_options[
                selected_batch_name
            ]

            out_quantity = st.number_input(
                "出库数量",
                min_value=1,
                max_value=int(selected_batch["quantity"]),
                value=1,
                step=1
            )


            out_note = st.text_input(
                "出库备注",
                placeholder="例如：门诊使用"
            )

            selected_out_staff = st.selectbox(
                "出库操作人员",
                staff_names,
                key="stock_out_staff"
            )

            submit_out = st.form_submit_button(
                "确认出库",
                use_container_width=True
            )

        if submit_out:

            if not active_staff:
                st.error("请先添加在职工作人员！")

            else:
                try:
                    stock_out(
                        selected_batch["medicine_id"],
                        selected_batch["batch_id"],
                        int(out_quantity),
                        out_note,
                        staff_id=staff_options[selected_out_staff]
                    )

                    st.success("出库成功！")
                    st.rerun()

                except Exception as e:
                    st.error(f"出库失败：{e}")

    else:
        st.info("当前没有可出库的库存批次。")

    st.divider()

    # FEFO 智能自动出库
    st.divider()

    st.subheader("🤖 FEFO 智能批次出库")

    st.caption(
        "系统按照药品有效期排序，优先从最早到期的合格批次出库。"
    )

    fefo_medicine_options = {
        f"{m['name']}（ID:{m['id']}）": m["id"]
        for m in medicines
    }

    fefo_selected_name = st.selectbox(
        "选择需要出库的药品",
        list(fefo_medicine_options.keys()),
        key="fefo_medicine"
    )

    fefo_medicine_id = fefo_medicine_options[
        fefo_selected_name
    ]

    # 只统计有库存且尚未过期的批次
    today = date.today().isoformat()

    fefo_batches = [
        b for b in get_inventory_batches()
        if b["medicine_id"] == fefo_medicine_id
        and b["quantity"] > 0
        and b["expiry_date"] >= today
    ]

    available_stock = sum(
        b["quantity"] for b in fefo_batches
    )

    st.metric(
        "当前可用库存",
        available_stock
    )

    if fefo_batches:

        with st.form("fefo_stock_out_form"):

            fefo_quantity = st.number_input(
                "本次出库数量",
                min_value=1,
                max_value=int(available_stock),
                value=1,
                step=1
            )


            fefo_note = st.text_input(
                "出库备注",
                value="FEFO智能自动出库"
            )

            selected_fefo_staff = st.selectbox(
                "FEFO操作人员",
                staff_names,
                key="fefo_staff"
            )

            fefo_submit = st.form_submit_button(
                "智能分配批次并出库",
                use_container_width=True
            )

        if fefo_submit:

            if not active_staff:
                st.error("请先添加在职工作人员！")

            else:
                try:
                    results = stock_out_fefo(
                        fefo_medicine_id,
                        int(fefo_quantity),
                        fefo_note,
                        staff_id=staff_options[selected_fefo_staff]
                    )


                    st.success("FEFO 自动出库成功！")

                    st.write("本次批次分配结果：")

                    st.write(
                        "FEFO 操作编号：",
                        results["group_id"]
                    )

                    for item in results["batches"]:
                        st.write(
                            f"批次 ID：{item['batch_id']}，"
                            f"出库数量：{item['quantity']}"
                        )

                    st.rerun()

                except Exception as e:
                    st.error(f"自动出库失败：{e}")


    else:
        st.warning("当前药品没有可用的未过期库存。")

    # 批次库存查询
    st.subheader("📋 批次库存明细")

    keyword = st.text_input(
        "搜索药品名称",
        key="inventory_search"
    )

    filtered_batches = get_inventory_batches(keyword)

    if filtered_batches:

        st.dataframe(
            filtered_batches,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("没有找到批次库存记录。")

    st.divider()


    # 出入库记录及撤销管理
    st.subheader("📝 出入库记录")

    logs = get_inventory_logs()

    if logs:

        handled_fefo_groups = set()

        for log in logs:

            with st.expander(
                f"流水ID：{log['id']} | "
                f"{log['name']} | "
                f"{'入库' if log['action'] == 'IN' else '出库'} | "
                f"数量：{log['quantity']} | "
                f"{log['reversal_status']}"
            ):

                st.write("批次编号：", log["batch_no"])
                st.write("操作时间：", log["created_at"])
                st.write("备注：", log["note"])

                group_id = log["operation_group_id"]

                if log["reversal_status"] == "正常":

                    if group_id:

                        if group_id not in handled_fefo_groups:

                            handled_fefo_groups.add(group_id)

                            st.info("这是一笔 FEFO 多批次出库业务。")

                            with st.form(
                                f"reverse_fefo_{group_id}"
                            ):

                                reason = st.text_input(
                                    "FEFO 整笔撤销原因",
                                    key=f"fefo_reason_{group_id}"
                                )

                                confirm = st.checkbox(
                                    "我确认撤销整笔 FEFO 出库",
                                    key=f"fefo_confirm_{group_id}"
                                )

                                submitted = st.form_submit_button(
                                    "整笔撤销 FEFO",
                                    disabled=not confirm
                                )

                                if submitted:

                                    try:
                                        current_user = st.session_state["user"]

                                        count = reverse_fefo_operation(
                                            group_id,
                                            reason,
                                            staff_id=current_user["staff_id"]
                                        )

                                        st.success(
                                            f"FEFO 整笔撤销成功，共恢复 {count} 个批次。"
                                        )

                                        st.rerun()

                                    except Exception as e:
                                        st.error(f"撤销失败：{e}")

                    else:

                        with st.form(
                            f"reverse_form_{log['id']}"
                        ):

                            reason = st.text_input(
                                "撤销原因",
                                key=f"reverse_reason_{log['id']}"
                            )

                            confirm = st.checkbox(
                                "我确认撤销这条库存记录",
                                key=f"reverse_confirm_{log['id']}"
                            )

                            submitted = st.form_submit_button(
                                "确认撤销",
                                disabled=not confirm
                            )

                            if submitted:

                                try:
                                    current_user = st.session_state["user"]

                                    reverse_inventory_log(
                                        log["id"],
                                        reason,
                                        staff_id=current_user["staff_id"]
                                    )

                                    st.success("库存流水撤销成功！")
                                    st.rerun()

                                except Exception as e:
                                    st.error(f"撤销失败：{e}")

                elif log["reversal_status"] == "已撤销":

                    st.warning("这条流水已经撤销，不能重复操作。")

                else:

                    st.caption("这是撤销产生的反向流水。")

    else:
        st.info("暂无出入库记录。")
