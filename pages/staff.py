
import streamlit as st

from services.staff_service import (
    add_staff,
    get_all_staff,
    update_staff,
    deactivate_staff
)


def render_staff_page():

    st.title("👥 工作人员管理中心")
    st.caption("PetMed AI · 工作人员信息与权限状态管理")

    st.divider()

    # 获取全部工作人员
    staff_list = get_all_staff(include_inactive=True)

    active_staff = [
        s for s in staff_list
        if s["is_active"] == 1
    ]

    inactive_staff = [
        s for s in staff_list
        if s["is_active"] == 0
    ]

    # 统计数据
    col1, col2, col3 = st.columns(3)

    col1.metric("工作人员总数", len(staff_list))
    col2.metric("在职人员", len(active_staff))
    col3.metric("已停用人员", len(inactive_staff))

    st.divider()

    # 新增工作人员
    st.subheader("➕ 新增工作人员")

    with st.form("add_staff_form"):

        name = st.text_input("工作人员姓名")

        role = st.selectbox(
            "工作人员职位",
            ["医生", "护士", "店长", "仓管", "前台", "其他"]
        )

        submit = st.form_submit_button(
            "添加工作人员",
            use_container_width=True
        )

        if submit:

            try:
                staff_id = add_staff(name, role)

                st.success(
                    f"添加成功！工作人员编号：{staff_id}"
                )

                st.rerun()

            except Exception as e:
                st.error(f"添加失败：{e}")

    st.divider()

    # 修改工作人员
    st.subheader("✏️ 修改工作人员资料")

    if staff_list:

        staff_options = {
            f'{s["name"]}（ID:{s["id"]}）': s["id"]
            for s in staff_list
        }

        selected_name = st.selectbox(
            "选择工作人员",
            list(staff_options.keys()),
            key="edit_staff"
        )

        selected_id = staff_options[selected_name]

        selected_staff = next(
            s for s in staff_list
            if s["id"] == selected_id
        )

        with st.form("update_staff_form"):

            new_name = st.text_input(
                "修改姓名",
                value=selected_staff["name"]
            )

            new_role = st.text_input(
                "修改职位",
                value=selected_staff["role"] or ""
            )

            update_submit = st.form_submit_button(
                "保存修改",
                use_container_width=True
            )

            if update_submit:

                try:
                    update_staff(
                        selected_id,
                        new_name,
                        new_role
                    )

                    st.success("工作人员资料修改成功！")
                    st.rerun()

                except Exception as e:
                    st.error(f"修改失败：{e}")

        # 停用工作人员
        st.subheader("⛔ 停用工作人员")

        if selected_staff["is_active"] == 1:

            if st.button(
                "停用当前工作人员",
                type="secondary"
            ):

                try:
                    deactivate_staff(selected_id)

                    st.success("工作人员已停用")
                    st.rerun()

                except Exception as e:
                    st.error(f"停用失败：{e}")

        else:
            st.info("该工作人员已经停用。")

    else:
        st.info("目前还没有工作人员，请先添加。")

    st.divider()

    # 工作人员列表
    st.subheader("📋 工作人员名单")

    if staff_list:

        display_data = []

        for s in staff_list:

            display_data.append({
                "编号": s["id"],
                "姓名": s["name"],
                "职位": s["role"],
                "状态": (
                    "在职"
                    if s["is_active"] == 1
                    else "已停用"
                ),
                "创建时间": s.get("created_at", "")
            })

        st.dataframe(
            display_data,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("暂无工作人员资料。")
