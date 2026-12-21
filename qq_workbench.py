"""Streamlit UI for project staff to enable the QQ bot in their groups."""

from uuid import uuid4

import streamlit as st

from qq_bindings import bot_status, cancel_code, disable_group, groups, issue_code, pending_code



def render_qq_user_page():
    st.header("QQ 群聊助手")
    st.caption("首次使用时绑定项目群。以后讨论开始、结束都在 QQ 群里操作，不用再打开工作台。")
    online, _, _ = bot_status()
    if online:
        st.success("机器人在线")
    else:
        st.info("机器人暂未在线，请联系工作台管理员。")
    if "qq_browser_owner" not in st.session_state:
        st.session_state.qq_browser_owner = uuid4().hex
    owner = st.session_state.qq_browser_owner

    st.subheader("开通项目群")
    st.caption("先在工作台生成指令，再把机器人拉进项目群，请群主或群管理员发指令确认。")
    pending = pending_code(owner)
    if pending:
        st.info("等待绑定：请在目标群里直接发送下方指令，不用 @ 机器人。指令 10 分钟内有效，只能成功使用一次。")
        st.code(f"绑定助手 {pending['code']}", language="text")
        st.button("刷新绑定状态", key="qq_refresh_pending")
        if st.button("取消此次绑定", key="qq_cancel_pending"):
            cancel_code(owner)
            st.rerun()
    else:
        with st.form("qq_activate_group"):
            label = st.text_input("项目名称", placeholder="例如：社区助老活动", max_chars=50)
            submitted = st.form_submit_button("启用群聊助手", type="primary", disabled=not online)
        if submitted:
            if not label.strip():
                st.warning("请先填项目名称，方便以后认出这个群。")
            elif not bot_status()[0]:
                st.warning("机器人暂未在线，请稍后重试。")
            else:
                issue_code(owner, label.strip())
                st.rerun()
        st.button("刷新机器人状态", key="qq_refresh_online")

    st.subheader("本次打开工作台后绑定的群")
    active = groups(owner)
    if not active:
        st.caption("此页面暂未绑定项目群。关闭或重载网页不影响已开通的群；需要停用时，群主或群管理员也可以在 QQ 群里发送「停用助手」。")
    for row in active:
        st.text(row["label"] + ("｜已启用" if online else "｜已绑定，机器人暂未在线"))
        if st.button("停用这个群", key=f"qq_disable_{row['generation']}"):
            disable_group(row["group_id"], owner=owner, generation=row["generation"])
            st.rerun()

    st.subheader("群里怎么用")
    st.write("任何群成员都可以 @机器人，并在同一条消息里写「开始」和「讨论」，例如「我们开始今天的讨论吧」。发起人 @机器人，并在同一条消息里写「结束」和「讨论」，例如「今天的讨论就结束吧」，助手就会停止检查。")
    st.caption("如果机器人断开或重启，群绑定会保留；正在进行的讨论需要重新 @机器人 并发「开始讨论」。")
