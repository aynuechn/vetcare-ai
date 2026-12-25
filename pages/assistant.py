
import streamlit as st

from services.assistant_service import answer_question


def render_assistant_page():

    st.title("🤖 PetMed AI 智能助手")

    st.caption(
        "宠物医院智能药品管理系统 · AI 数据查询助手"
    )

    st.divider()

    # 初始化聊天记录
    if "petmed_messages" not in st.session_state:
        st.session_state.petmed_messages = [
            {
                "role": "assistant",
                "content": (
                    "你好！我是 PetMed AI 智能助手。\n\n"
                    "你可以向我询问药品库存、效期和出入库记录。"
                )
            }
        ]

    # 显示历史聊天记录
    for message in st.session_state.petmed_messages:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    # 用户输入问题
    prompt = st.chat_input(
        "请输入你的问题，例如：哪些药品即将过期？"
    )

    if prompt:

        # 显示用户问题
        st.session_state.petmed_messages.append(
            {
                "role": "user",
                "content": prompt
            }
        )

        with st.chat_message("user"):
            st.markdown(prompt)

        # 调用业务服务
        with st.chat_message("assistant"):

            with st.spinner("正在查询药品数据库..."):

                try:
                    response = answer_question(prompt)

                    st.markdown(response)

                except Exception as e:

                    response = (
                        f"查询过程中出现错误：{e}"
                    )

                    st.error(response)

        # 保存 AI 回答
        st.session_state.petmed_messages.append(
            {
                "role": "assistant",
                "content": response
            }
        )

    st.divider()

    # 清空聊天记录
    if st.button(
        "🗑️ 清空聊天记录",
        use_container_width=True
    ):

        st.session_state.petmed_messages = [
            {
                "role": "assistant",
                "content": "聊天记录已清空，请问有什么可以帮你？"
            }
        ]

        st.rerun()
