
import streamlit as st
from datetime import datetime, timedelta

from database.db import get_connection
from services.auth_service import (
    create_account,
    authenticate_user,
    create_remember_token
)
from services.staff_service import get_all_staff


def get_account_count():
    """查询已创建的登录账号数量"""

    conn = get_connection()

    try:
        result = conn.execute(
            "SELECT COUNT(*) FROM staff_accounts"
        ).fetchone()

        return result[0]

    finally:
        conn.close()


def render_login_page(cookie_manager):
    """登录和首次账号初始化页面"""

    st.title("VetCare AI")
    st.caption("宠物医院智能管理系统")
    st.divider()

    account_count = get_account_count()

    # =================================
    # 首次使用：创建初始账号
    # =================================

    if account_count == 0:

        st.subheader("首次使用：创建第一个登录账号")

        st.info(
            "当前系统尚无登录账号，"
            "请先选择一名在职工作人员创建账号。"
        )

        staff_list = get_all_staff()

        if not staff_list:
            st.warning("目前没有在职工作人员。")
            return

        staff_options = {
            f"{s['name']}（{s['role']}）": s["id"]
            for s in staff_list
        }

        with st.form("initial_account_form"):

            selected_staff = st.selectbox(
                "选择工作人员",
                list(staff_options.keys())
            )

            username = st.text_input("设置登录账号")

            password = st.text_input(
                "设置登录密码",
                type="password"
            )

            confirm_password = st.text_input(
                "确认登录密码",
                type="password"
            )

            submitted = st.form_submit_button(
                "创建初始账号",
                use_container_width=True
            )

            if submitted:

                if password != confirm_password:
                    st.error("两次输入的密码不一致。")

                else:

                    try:
                        create_account(
                            staff_options[selected_staff],
                            username,
                            password
                        )

                        user = authenticate_user(
                            username,
                            password
                        )

                        if user:
                            st.session_state["user"] = user
                            st.success("账号创建成功！")
                            st.rerun()

                    except Exception as e:
                        st.error(f"创建账号失败：{e}")

    # =================================
    # 正常登录页面
    # =================================

    else:

        st.subheader("工作人员登录")

        with st.form("login_form"):

            username = st.text_input(
                "登录账号",
                placeholder="请输入工作人员账号"
            )

            password = st.text_input(
                "登录密码",
                type="password",
                placeholder="请输入密码"
            )

            remember_me = st.checkbox(
                "记住我（30天内自动登录）",
                value=False
            )

            submitted = st.form_submit_button(
                "登录 VetCare AI",
                use_container_width=True
            )


            if submitted:

                try:
                    user = authenticate_user(
                        username,
                        password
                    )

                    if user:

                        if remember_me:
                            token = create_remember_token(
                                user["staff_id"],
                                days=30
                            )

                            cookie_manager.set(
                                "vetcare_remember_token",
                                token,
                                path="/",
                                expires_at=datetime.now() + timedelta(days=30),
                                secure=False,
                                same_site="lax",
                                key="set_vetcare_remember_token"
                            )

                        else:
                            if cookie_manager.get("vetcare_remember_token"):
                                try:
                                    cookie_manager.delete(
                                        "vetcare_remember_token",
                                        key="clear_old_remember_token"
                                    )
                                except KeyError:
                                    pass

                        st.session_state["user"] = user
                        st.success("登录成功，正在保存登录状态...")

                    else:
                        st.error(
                            "账号或密码错误，或者账号已停用。"
                        )

                except Exception as e:
                    st.error(f"登录失败：{e}")
