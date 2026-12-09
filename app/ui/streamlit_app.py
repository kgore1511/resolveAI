import os

import streamlit as st

from app.ui.api_client import ResolveAIAPIError, ResolveAIClient


def _initialize_session() -> None:
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("conversation_id", None)
    st.session_state.setdefault("awaiting_input", False)
    st.session_state.setdefault("required_input", None)


def _render_message(message: dict) -> None:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


def _show_api_error(error: ResolveAIAPIError) -> None:
    st.error(str(error))
    st.info(
        "Check that the ResolveAI API is running and that its address is correct "
        "in the sidebar."
    )


def main() -> None:
    st.set_page_config(
        page_title="ResolveAI Support",
        page_icon="💬",
        layout="centered",
    )
    _initialize_session()

    st.title("ResolveAI Support")
    st.caption(
        "Ask about company policies or get help with an order. "
        "Support tickets are created only after you confirm."
    )

    with st.sidebar:
        st.subheader("Connection")
        api_url = st.text_input(
            "Support API URL",
            value=os.environ.get("RESOLVEAI_API_URL", "http://127.0.0.1:8000"),
            help="The base URL of the running ResolveAI API.",
        ).strip()
        st.divider()
        if st.button("Start a new chat", use_container_width=True):
            st.session_state.messages = []
            st.session_state.conversation_id = None
            st.session_state.awaiting_input = False
            st.session_state.required_input = None
            st.rerun()

        if st.session_state.conversation_id:
            st.caption(f"Conversation: {st.session_state.conversation_id}")

    for message in st.session_state.messages:
        _render_message(message)

    if st.session_state.awaiting_input:
        if st.session_state.required_input == "order_number":
            placeholder = "Enter your order number"
        elif st.session_state.required_input == "ticket_approval":
            placeholder = "Reply yes or no"
        else:
            placeholder = "Type your reply"
    else:
        placeholder = "Ask a question about a policy or order..."

    user_message = st.chat_input(placeholder)
    if not user_message:
        return

    user_message = user_message.strip()
    if not user_message:
        st.warning("Please enter a message.")
        return

    st.session_state.messages.append({"role": "user", "content": user_message})
    _render_message(st.session_state.messages[-1])

    try:
        client = ResolveAIClient(api_url)
        if st.session_state.awaiting_input and st.session_state.conversation_id:
            response = client.reply(
                st.session_state.conversation_id,
                user_message,
            )
        else:
            response = client.start_conversation(user_message)
    except ResolveAIAPIError as error:
        _show_api_error(error)
        return

    st.session_state.conversation_id = response["conversation_id"]
    st.session_state.awaiting_input = response["status"] == "awaiting_input"
    st.session_state.required_input = response.get("required_input")
    assistant_message = response["reply"]
    st.session_state.messages.append(
        {"role": "assistant", "content": assistant_message}
    )
    _render_message(st.session_state.messages[-1])


if __name__ == "__main__":
    main()
