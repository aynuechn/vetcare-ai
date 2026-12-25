
import streamlit as st
from datetime import date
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

from io import BytesIO
import pandas as pd

from services.excel_import_service import (
    create_inventory_import_template,
    import_inventory_excel
)


def render_excel_import_section():

    st.divider()
    st.subheader("馃摜 Excel 鎵归噺瀵煎叆")

    st.caption(
        "鏀寔涓€娆℃€у鍏ヨ嵂鍝佸熀鏈俊鎭拰鎵规搴撳瓨銆?
    )

    # 涓嬭浇 Excel 妯℃澘
    template = create_inventory_import_template()

    st.download_button(
        label="馃摜 涓嬭浇 Excel 瀵煎叆妯℃澘",
        data=template,
        file_name="excel_import_template.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    )

    st.divider()

    # 涓婁紶 Excel 鏂囦欢
    uploaded_file = st.file_uploader(
        "涓婁紶濉啓濂界殑 Excel 鏂囦欢",
        type=["xlsx"],
        key="inventory_excel_uploader"
    )

    if uploaded_file is None:
        st.info("璇峰厛涓嬭浇妯℃澘锛屽～鍐欒嵂鍝佸拰鎵规淇℃伅鍚庝笂浼犮€?)
        return

    try:
        file_bytes = uploaded_file.getvalue()

        # 璇诲彇 Excel 鏁版嵁杩涜棰勮
        sheets = pd.read_excel(
            BytesIO(file_bytes),
            sheet_name=None,
            dtype=object
        )

        st.success("鏂囦欢璇诲彇鎴愬姛锛屽彲浠ラ瑙堟暟鎹€?)

        for sheet_name, dataframe in sheets.items():

            st.markdown(f"**{sheet_name}**")

            st.dataframe(
                dataframe,
                use_container_width=True,
                hide_index=True
            )

    except Exception as e:
        st.error(f"Excel 鏂囦欢璇诲彇澶辫触锛歿e}")
        return

    st.warning(
        "璇蜂粩缁嗘牳瀵规暟鎹€傜‘璁ゅ悗灏嗘寮忓啓鍏ユ暟鎹簱锛?
        "瀵煎叆澶辫触鏃朵細鏁翠綋鍥炴粴銆?
    )

    confirm = st.checkbox(
        "鎴戝凡妫€鏌?Excel 鏁版嵁锛岀‘璁ゅ鍏?,
        key="confirm_excel_import"
    )

    if st.button(
        "寮€濮嬫壒閲忓鍏?,
        type="primary",
        disabled=not confirm,
        use_container_width=True
    ):

        try:
            current_user = st.session_state.get("user", {})
            staff_id = current_user.get("staff_id")

            if staff_id is None:
                st.error("鏃犳硶鑾峰彇褰撳墠鎿嶄綔浜哄憳锛岃閲嶆柊鐧诲綍銆?)
                return

            result = import_inventory_excel(
                file_bytes,
                staff_id=staff_id
            )

            st.session_state["excel_import_result"] = result

            st.rerun()

        except Exception as e:
            st.error(f"瀵煎叆澶辫触锛歿e}")

    # 鏄剧ず瀵煎叆缁撴灉
    result = st.session_state.pop(
        "excel_import_result",
        None
    )

    if result:
        st.success("Excel 鎵归噺瀵煎叆鎴愬姛锛?)

        col1, col2, col3 = st.columns(3)

        col1.metric("鏂板鑽搧", result["new_medicines"])
        col2.metric("鏂板鎵规", result["new_batches"])
        col3.metric("鍏ュ簱鎬绘暟閲?, result["total_quantity"])

def render_inventory_page():

    st.title("馃摝 搴撳瓨绠＄悊")
    st.caption("PetMed AI 路 鑽搧搴撳瓨绠＄悊涓績")

    st.divider()

    # 搴撳瓨姒傝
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

    col1.metric("鑽搧绉嶇被", total_medicines)
    col2.metric("搴撳瓨鎬婚噺", total_stock)
    col3.metric("搴撳瓨涓嶈冻鑽搧", low_stock)

    st.divider()



    medicines = get_all_medicines()

    if not medicines:
        st.warning(
        "褰撳墠杩樻病鏈夎嵂鍝侊紝鍙互浣跨敤涓嬮潰鐨?Excel 鍔熻兘鎵归噺瀵煎叆銆?
    )

        render_excel_import_section()

        return


    # 鑾峰彇鎵€鏈夊湪鑱屽伐浣滀汉鍛?
    active_staff = get_all_staff()

    # 寤虹珛宸ヤ綔浜哄憳濮撳悕涓嶪D鐨勫搴斿叧绯?
    staff_options = {
        f"{s['name']}锛圛D:{s['id']}锛?: s["id"]
        for s in active_staff
    }

    # 妫€鏌ュ伐浣滀汉鍛?
    if not active_staff:
        st.warning(
            "鐩墠娌℃湁鍦ㄨ亴宸ヤ綔浜哄憳锛岃鍏堣繘鍏ュ伐浣滀汉鍛樼鐞嗛〉闈㈡坊鍔犲伐浣滀汉鍛樸€?
        )

    # 鍒涘缓涓嬫媺鑿滃崟閫夐」
    staff_names = (
        list(staff_options.keys())
        if staff_options
        else ["鏆傛棤鍦ㄨ亴宸ヤ綔浜哄憳"]
    )

    # 鍒涘缓鑽搧閫夐」
    medicine_options = {
        f"{m['name']}锛圛D:{m['id']}锛?: m["id"]
        for m in medicines
    }


    # 鑽搧鍏ュ簱
    st.subheader("鉃?鑽搧鍏ュ簱")

    with st.form("stock_in_form"):

        selected_name = st.selectbox(
            "閫夋嫨鑽搧",
            list(medicine_options.keys()),
            key="stock_in_medicine"
        )

        batch_no = st.text_input("鎵规鍙?)

        production_date = st.text_input(
            "鐢熶骇鏃ユ湡",
            placeholder="2026-06-01"
        )

        expiry_date = st.text_input(
            "鏈夋晥鏈?,
            placeholder="2027-06-01"
        )

        quantity = st.number_input(
            "鍏ュ簱鏁伴噺",
            min_value=1,
            value=1,
            step=1
        )

        note = st.text_input("澶囨敞")

        selected_in_staff = st.selectbox(
            "鍏ュ簱鎿嶄綔浜哄憳",
            staff_names,
            key="stock_in_staff"
        )

        submit_in = st.form_submit_button(
            "纭鍏ュ簱",
            use_container_width=True
        )

    if submit_in:

        if not active_staff:
            st.error("璇峰厛娣诲姞鍦ㄨ亴宸ヤ綔浜哄憳锛?)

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

                st.success("鍏ュ簱鎴愬姛锛?)
                st.rerun()

            except Exception as e:
                st.error(f"鍏ュ簱澶辫触锛歿e}")

    st.divider()
    # 鑽搧鍑哄簱
    st.subheader("鉃?鑽搧鍑哄簱")

    batches = get_inventory_batches()

    available_batches = [
        b for b in batches
        if b["quantity"] > 0
    ]

    if available_batches:

        batch_options = {
            (
                f"{b['name']} | {b['batch_no']} | "
                f"鍓╀綑{b['quantity']}{b['unit']} | "
                f"鏁堟湡{b['expiry_date']}"
            ): b
            for b in available_batches
        }

        with st.form("stock_out_form"):

            selected_batch_name = st.selectbox(
                "閫夋嫨鍑哄簱鎵规",
                list(batch_options.keys())
            )

            selected_batch = batch_options[
                selected_batch_name
            ]

            out_quantity = st.number_input(
                "鍑哄簱鏁伴噺",
                min_value=1,
                max_value=int(selected_batch["quantity"]),
                value=1,
                step=1
            )


            out_note = st.text_input(
                "鍑哄簱澶囨敞",
                placeholder="渚嬪锛氶棬璇婁娇鐢?
            )

            selected_out_staff = st.selectbox(
                "鍑哄簱鎿嶄綔浜哄憳",
                staff_names,
                key="stock_out_staff"
            )

            submit_out = st.form_submit_button(
                "纭鍑哄簱",
                use_container_width=True
            )

        if submit_out:

            if not active_staff:
                st.error("璇峰厛娣诲姞鍦ㄨ亴宸ヤ綔浜哄憳锛?)

            else:
                try:
                    stock_out(
                        selected_batch["medicine_id"],
                        selected_batch["batch_id"],
                        int(out_quantity),
                        out_note,
                        staff_id=staff_options[selected_out_staff]
                    )

                    st.success("鍑哄簱鎴愬姛锛?)
                    st.rerun()

                except Exception as e:
                    st.error(f"鍑哄簱澶辫触锛歿e}")

    else:
        st.info("褰撳墠娌℃湁鍙嚭搴撶殑搴撳瓨鎵规銆?)

    st.divider()

    # FEFO 鏅鸿兘鑷姩鍑哄簱
    st.divider()

    st.subheader("馃 FEFO 鏅鸿兘鎵规鍑哄簱")

    st.caption(
        "绯荤粺鎸夌収鑽搧鏈夋晥鏈熸帓搴忥紝浼樺厛浠庢渶鏃╁埌鏈熺殑鍚堟牸鎵规鍑哄簱銆?
    )

    fefo_medicine_options = {
        f"{m['name']}锛圛D:{m['id']}锛?: m["id"]
        for m in medicines
    }

    fefo_selected_name = st.selectbox(
        "閫夋嫨闇€瑕佸嚭搴撶殑鑽搧",
        list(fefo_medicine_options.keys()),
        key="fefo_medicine"
    )

    fefo_medicine_id = fefo_medicine_options[
        fefo_selected_name
    ]

    # 鍙粺璁℃湁搴撳瓨涓斿皻鏈繃鏈熺殑鎵规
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
        "褰撳墠鍙敤搴撳瓨",
        available_stock
    )

    if fefo_batches:

        with st.form("fefo_stock_out_form"):

            fefo_quantity = st.number_input(
                "鏈鍑哄簱鏁伴噺",
                min_value=1,
                max_value=int(available_stock),
                value=1,
                step=1
            )


            fefo_note = st.text_input(
                "鍑哄簱澶囨敞",
                value="FEFO鏅鸿兘鑷姩鍑哄簱"
            )

            selected_fefo_staff = st.selectbox(
                "FEFO鎿嶄綔浜哄憳",
                staff_names,
                key="fefo_staff"
            )

            fefo_submit = st.form_submit_button(
                "鏅鸿兘鍒嗛厤鎵规骞跺嚭搴?,
                use_container_width=True
            )

        if fefo_submit:

            if not active_staff:
                st.error("璇峰厛娣诲姞鍦ㄨ亴宸ヤ綔浜哄憳锛?)

            else:
                try:
                    results = stock_out_fefo(
                        fefo_medicine_id,
                        int(fefo_quantity),
                        fefo_note,
                        staff_id=staff_options[selected_fefo_staff]
                    )


                    st.success("FEFO 鑷姩鍑哄簱鎴愬姛锛?)

                    st.write("鏈鎵规鍒嗛厤缁撴灉锛?)

                    st.write(
                        "FEFO 鎿嶄綔缂栧彿锛?,
                        results["group_id"]
                    )

                    for item in results["batches"]:
                        st.write(
                            f"鎵规 ID锛歿item['batch_id']}锛?
                            f"鍑哄簱鏁伴噺锛歿item['quantity']}"
                        )

                    st.rerun()

                except Exception as e:
                    st.error(f"鑷姩鍑哄簱澶辫触锛歿e}")


    else:
        st.warning("褰撳墠鑽搧娌℃湁鍙敤鐨勬湭杩囨湡搴撳瓨銆?)

    # 鎵规搴撳瓨鏌ヨ
    st.subheader("馃搵 鎵规搴撳瓨鏄庣粏")

    keyword = st.text_input(
        "鎼滅储鑽搧鍚嶇О",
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
        st.info("娌℃湁鎵惧埌鎵规搴撳瓨璁板綍銆?)

    st.divider()


    # 鍑哄叆搴撹褰曞強鎾ら攢绠＄悊
    st.subheader("馃摑 鍑哄叆搴撹褰?)

    logs = get_inventory_logs()

    if logs:

        handled_fefo_groups = set()

        for log in logs:

            with st.expander(
                f"娴佹按ID锛歿log['id']} | "
                f"{log['name']} | "
                f"{'鍏ュ簱' if log['action'] == 'IN' else '鍑哄簱'} | "
                f"鏁伴噺锛歿log['quantity']} | "
                f"{log['reversal_status']}"
            ):

                st.write("鎵规缂栧彿锛?, log["batch_no"])
                st.write("鎿嶄綔鏃堕棿锛?, log["created_at"])
                st.write("澶囨敞锛?, log["note"])

                group_id = log["operation_group_id"]

                if log["reversal_status"] == "姝ｅ父":

                    if group_id:

                        if group_id not in handled_fefo_groups:

                            handled_fefo_groups.add(group_id)

                            st.info("杩欐槸涓€绗?FEFO 澶氭壒娆″嚭搴撲笟鍔°€?)

                            with st.form(
                                f"reverse_fefo_{group_id}"
                            ):

                                reason = st.text_input(
                                    "FEFO 鏁寸瑪鎾ら攢鍘熷洜",
                                    key=f"fefo_reason_{group_id}"
                                )

                                confirm = st.checkbox(
                                    "鎴戠‘璁ゆ挙閿€鏁寸瑪 FEFO 鍑哄簱",
                                    key=f"fefo_confirm_{group_id}"
                                )

                                submitted = st.form_submit_button(
                                    "鏁寸瑪鎾ら攢 FEFO",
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
                                            f"FEFO 鏁寸瑪鎾ら攢鎴愬姛锛屽叡鎭㈠ {count} 涓壒娆°€?
                                        )

                                        st.rerun()

                                    except Exception as e:
                                        st.error(f"鎾ら攢澶辫触锛歿e}")

                    else:

                        with st.form(
                            f"reverse_form_{log['id']}"
                        ):

                            reason = st.text_input(
                                "鎾ら攢鍘熷洜",
                                key=f"reverse_reason_{log['id']}"
                            )

                            confirm = st.checkbox(
                                "鎴戠‘璁ゆ挙閿€杩欐潯搴撳瓨璁板綍",
                                key=f"reverse_confirm_{log['id']}"
                            )

                            submitted = st.form_submit_button(
                                "纭鎾ら攢",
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

                                    st.success("搴撳瓨娴佹按鎾ら攢鎴愬姛锛?)
                                    st.rerun()

                                except Exception as e:
                                    st.error(f"鎾ら攢澶辫触锛歿e}")

                elif log["reversal_status"] == "宸叉挙閿€":

                    st.warning("杩欐潯娴佹按宸茬粡鎾ら攢锛屼笉鑳介噸澶嶆搷浣溿€?)

                else:

                    st.caption("杩欐槸鎾ら攢浜х敓鐨勫弽鍚戞祦姘淬€?)

    else:
        st.info("鏆傛棤鍑哄叆搴撹褰曘€?)
    # ==============================
    # Excel 鎵归噺瀵煎叆
    # ==============================

    render_excel_import_section()
