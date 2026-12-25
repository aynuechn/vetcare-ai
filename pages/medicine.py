
import streamlit as st

from services.medicine_service import (
    add_medicine,
    get_all_medicines,
    get_medicine_by_id,
    update_medicine,
    delete_medicine
)


def render_medicine_page():

    st.title("💊 药品管理")
    st.caption("PetMed AI · 药品信息管理中心")

    st.divider()

    # 新增药品
    st.subheader("➕ 新增药品")

    with st.form("add_medicine_form"):

        name = st.text_input("药品名称")

        category = st.selectbox(
            "药品分类",
            ["驱虫药", "疫苗", "消炎药", "抗生素", "其他"]
        )

        specification = st.text_input("药品规格")

        unit = st.selectbox(
            "计量单位",
            ["盒", "瓶", "支", "片", "袋"]
        )

        min_stock = st.number_input(
            "库存预警值",
            min_value=0,
            value=5,
            step=1
        )

        submitted = st.form_submit_button(
            "保存药品",
            use_container_width=True
        )

        if submitted:

            try:
                medicine_id = add_medicine(
                    name,
                    category,
                    specification,
                    unit,
                    int(min_stock)
                )

                st.success(
                    f"药品添加成功！编号：{medicine_id}"
                )

            except Exception as e:
                st.error(f"添加失败：{e}")

    st.divider()

    # 药品查询
    st.subheader("🔍 药品查询")

    keyword = st.text_input(
        "输入药品名称或分类",
        placeholder="例如：大宠爱"
    )

    medicines = get_all_medicines(keyword)

    if medicines:

        st.dataframe(
            medicines,
            use_container_width=True,
            hide_index=True
        )

        st.caption(f"共找到 {len(medicines)} 条药品记录")

    else:
        st.info("暂时没有找到药品记录")

    st.divider()

    # 修改药品
    st.subheader("✏️ 修改药品")

    if medicines:

        medicine_options = {
            f"{m['name']}（ID:{m['id']}）": m["id"]
            for m in medicines
        }

        selected_name = st.selectbox(
            "选择需要修改的药品",
            list(medicine_options.keys()),
            key="edit_medicine_select"
        )

        selected_id = medicine_options[selected_name]
        medicine = get_medicine_by_id(selected_id)

        if medicine:

            with st.form("edit_medicine_form"):

                edit_name = st.text_input(
                    "药品名称",
                    value=medicine["name"]
                )

                categories = [
                    "驱虫药", "疫苗", "消炎药",
                    "抗生素", "其他"
                ]

                edit_category = st.selectbox(
                    "药品分类",
                    categories,
                    index=(
                        categories.index(medicine["category"])
                        if medicine["category"] in categories
                        else 4
                    )
                )

                edit_specification = st.text_input(
                    "药品规格",
                    value=medicine["specification"] or ""
                )

                units = ["盒", "瓶", "支", "片", "袋"]

                edit_unit = st.selectbox(
                    "计量单位",
                    units,
                    index=(
                        units.index(medicine["unit"])
                        if medicine["unit"] in units
                        else 0
                    )
                )

                edit_min_stock = st.number_input(
                    "库存预警值",
                    min_value=0,
                    value=int(medicine["min_stock"]),
                    step=1
                )

                update_button = st.form_submit_button(
                    "保存修改",
                    use_container_width=True
                )

                if update_button:

                    try:
                        update_medicine(
                            selected_id,
                            edit_name,
                            edit_category,
                            edit_specification,
                            edit_unit,
                            int(edit_min_stock)
                        )

                        st.success("药品信息修改成功！")
                        st.rerun()

                    except Exception as e:
                        st.error(f"修改失败：{e}")

    st.divider()

   
    # 删除药品
    st.subheader("🗑️ 删除错误药品")

    all_medicines = get_all_medicines()

    if all_medicines:

        delete_options = {
            f"{m['name']} (ID:{m['id']})": m["id"]
            for m in all_medicines
        }

        delete_name = st.selectbox(
            "选择需要删除的药品",
            list(delete_options.keys()),
            key="delete_medicine_select"
        )

        delete_id = delete_options[delete_name]

        st.warning(
            "注意：有库存批次或历史记录的药品不能直接删除。"
        )

        confirm_delete = st.checkbox(
            "我确认删除这条药品档案",
            key="confirm_delete"
        )

        if st.button(
            "确认删除药品",
            type="primary",
            disabled=not confirm_delete
        ):

            try:
                delete_medicine(delete_id)

                st.success("药品删除成功！")

                st.rerun()

            except Exception as e:

                st.error(f"删除失败：{e}")

    else:

        st.info("目前没有药品档案")

