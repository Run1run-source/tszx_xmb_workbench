from hmac import compare_digest
from pathlib import Path

import streamlit as st

from qq_bindings import bot_status, disable_group, groups
from knowledge_storage import (
    KnowledgeStorageNotConfigured, delete_knowledge_file, describe_storage_error, list_knowledge_files, upload_knowledge_file,
)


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

try:
    saved_files = list_knowledge_files()
except KnowledgeStorageNotConfigured as error:
    st.error(str(error))
    st.info("请先在管理员应用和干事应用的 Streamlit Cloud Secrets 中填写相同的共享资料库配置。")
    saved_files = None
except Exception as error:
    st.error("连接共享资料库失败。请检查 Supabase 地址、密钥和存储桶名称。")
    st.caption("诊断信息（密钥已隐藏）：" + describe_storage_error(error))
    saved_files = None

if saved_files is not None:
    admin_files = st.file_uploader(
        "上传或更新协会规范、模板、优秀案例、常见错误清单",
        type=["docx", "pdf", "txt", "md"],
        accept_multiple_files=True,
        key="admin_knowledge_upload",
        help="支持 Word（DOCX）、PDF、TXT 和 Markdown。相同文件名会覆盖云端旧文件。",
    )
    if st.button("保存到共享资料库", type="primary", key="save_admin_knowledge"):
        try:
            uploaded = admin_files or []
            for uploaded_file in uploaded:
                upload_knowledge_file(uploaded_file.name, uploaded_file.getvalue())
            if uploaded:
                st.success(f"已保存/更新 {len(uploaded)} 份资料。干事端会从共享资料库读取。")
            else:
                st.warning("请先选择至少一个文件。")
        except Exception:
            st.error("保存失败。请检查 Supabase 存储桶、密钥权限和文件大小设置。")

    st.subheader("目前已保存的资料")
    if not saved_files:
        st.info("共享资料库目前是空的。")
    for saved_file in saved_files:
        row_left, row_right = st.columns([5, 1])
        row_left.write(saved_file)
        if row_right.button("删除", key=f"delete_knowledge_{saved_file}"):
            try:
                delete_knowledge_file(saved_file)
                st.rerun()
            except Exception:
                st.error("删除失败，请稍后重试或检查存储服务设置。")
