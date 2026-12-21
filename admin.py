from hmac import compare_digest
from pathlib import Path

import streamlit as st

from qq_bindings import bot_status, disable_group, groups


st.set_page_config(page_title="志协工作台 · 管理员后台", page_icon="⚙️", layout="wide")


def admin_password():
    try:
        value = st.secrets["workspace_admin"]["password"]
    except (FileNotFoundError, KeyError):
        return ""
    return value if isinstance(value, str) else ""



def require_workspace_admin():
    expected = admin_password()
    if not expected:
        st.error("还未设置后台密码。请在 .streamlit/secrets.toml 的 [workspace_admin] 下设置 password 后重启管理员后台。")
        st.stop()
    if st.session_state.get("workspace_admin_ok"):
        if st.button("退出后台", key="workspace_admin_logout"):
            st.session_state.pop("workspace_admin_ok", None)
            st.rerun()
        return
    with st.form("workspace_admin_login", clear_on_submit=True):
        password = st.text_input("后台密码", type="password")
        submitted = st.form_submit_button("登录后台", type="primary")
    if submitted:
        if compare_digest(password.encode("utf-8"), expected.encode("utf-8")):
            st.session_state.workspace_admin_ok = True
            st.rerun()
        st.error("密码不对，请重试。")
    st.stop()


st.title("志协工作台 · 管理员后台")
require_workspace_admin()

st.header("QQ 机器人服务")
online, status, send_error = bot_status()
if online:
    st.success(status)
else:
    st.info(status)
if send_error:
    st.warning(send_error)
st.caption("机器人由启动脚本单独运行。退出后台、关掉网页或管理资料时，群聊助手会继续工作。")
st.button("刷新服务状态", key="qq_admin_refresh")

with st.expander("已绑定的项目群"):
    active = groups()
    if not active:
        st.caption("目前没有已绑定的项目群。")
    for row in active:
        st.text(f"{row['label']}｜QQ群号 {row['group_id']}")
        if st.button("停用这个群", key=f"qq_admin_disable_{row['generation']}"):
            disable_group(row["group_id"], generation=row["generation"])
            st.rerun()

st.divider()
st.header("后台资料管理")
st.caption("此处维护的资料会在干事工作台的项目书审阅页面自动读取。")

knowledge_dir = Path(__file__).resolve().parent / "knowledge_base"
knowledge_dir.mkdir(exist_ok=True)
admin_files = st.file_uploader(
    "上传或更新协会规范、模板、优秀案例、常见错误清单",
    type=["docx", "pdf", "txt", "md"],
    accept_multiple_files=True,
    key="admin_knowledge_upload",
    help="支持 Word（DOCX）、PDF、TXT 和 Markdown。相同文件名会覆盖旧文件。",
)
if st.button("保存到后台资料库", type="primary", key="save_admin_knowledge"):
    saved = 0
    for uploaded_file in admin_files or []:
        safe_name = Path(uploaded_file.name).name
        destination = knowledge_dir / safe_name
        destination.write_bytes(uploaded_file.getvalue())
        saved += 1
    if saved:
        st.success(f"已保存/更新 {saved} 份资料。以后审阅项目书时会自动使用。")
    else:
        st.warning("请先选择至少一个文件。")

st.subheader("目前已保存的资料")
saved_files = sorted(
    path for path in knowledge_dir.iterdir()
    if path.is_file() and path.suffix.lower() in {".docx", ".pdf", ".txt", ".md"}
)
if not saved_files:
    st.info("资料库目前是空的。")
for saved_file in saved_files:
    row_left, row_right = st.columns([5, 1])
    row_left.write(saved_file.name)
    if row_right.button("删除", key=f"delete_knowledge_{saved_file.name}"):
        saved_file.unlink()
        st.rerun()
