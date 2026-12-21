"""Shared navigation and branded homepage for the staff workbench."""

from base64 import b64encode
from pathlib import Path

import streamlit as st


ASSETS = Path(__file__).resolve().parent / "assets"
LOGO = ASSETS / "zhixie-logo.jpg"
HOME = "工作台首页"
NAV_KEY = "staff_workbench_page"

FEATURES = (
    ("qq", "QQ 群聊助手", ":material/forum:", "绑定项目群，开启讨论并自动提醒群规。"),
    ("review", "项目书审阅", ":material/description:", "上传 Word 或 PDF，查找协会资料中的审阅依据。"),
    ("progress", "项目进度", ":material/timeline:", "跟进各阶段节点，查看项目进度和截止待办。"),
)

WORKBENCH_BACKGROUND = ASSETS / "welcome-collage-background.jpg"
HOME_PHOTO = ASSETS / "activity-desk-accent.jpg"


def _go_to(page):
    # This callback runs before the sidebar radio is built again.
    st.session_state[NAV_KEY] = page


def render_sidebar():
    with st.sidebar:
        if LOGO.is_file():
            st.image(str(LOGO), width=86, alt="统数志协红色爱心会徽")
        st.markdown("### 统数志协")
        st.caption("项目部 · 干事工作台")
        return st.radio("功能导航", [HOME, *(feature[1] for feature in FEATURES)], key=NAV_KEY)


def render_workbench_background():
    photo_layer = ""
    if WORKBENCH_BACKGROUND.is_file():
        photo = b64encode(WORKBENCH_BACKGROUND.read_bytes()).decode("ascii")
        photo_layer = f', url("data:image/jpeg;base64,{photo}")'

    st.html(f"""
    <style>
    [data-testid="stAppViewContainer"] {{
        background-color: #EAF2FF;
        background-image:
            linear-gradient(135deg, rgba(239, 247, 255, .61), rgba(222, 236, 255, .42)){photo_layer};
        background-position: center;
        background-size: cover;
        background-repeat: no-repeat;
    }}
    [data-testid="stMain"] {{ background-color: transparent; }}
    [data-testid="stHeader"] {{ background-color: rgba(239, 247, 255, .84); }}
    .st-key-staff_home_cards [class*="st-key-staff_home_shortcut_"] {{
        background-color: rgba(247, 250, 255, .96);
        border: 1px solid #C4D5ED;
        border-radius: .75rem;
        padding: 1rem;
        height: 100%;
    }}
    .st-key-staff_home_photo img {{
        border-radius: .75rem;
    }}
    </style>
    """)


def render_home():
    with st.container(key="staff_home", gap="medium"):
        intro, accent = st.columns([3, 2], vertical_alignment="center")
        with intro, st.container(gap="small"):
            st.badge("统数志协 · 项目部", icon=":material/volunteer_activism:", color="primary")
            st.title("项目部干事工作台")
            st.write("从群聊讨论、项目书审阅到进度跟进，把每次志愿活动的准备工作放在一起。")

        with accent, st.container(key="staff_home_photo", horizontal_alignment="right"):
            if HOME_PHOTO.is_file():
                st.image(str(HOME_PHOTO), width=360, alt="志愿者在活动摊位填写表格")

        st.header("常用功能")
        shortcuts = st.grid(3, min_column_width=200, gap="small", key="staff_home_cards")
        for slug, label, icon, description in FEATURES:
            with shortcuts.cell(), st.container(key=f"staff_home_shortcut_{slug}", gap="small"):
                st.markdown(f"### {icon} {label}")
                st.caption(description)
                st.button(
                    f"进入{label}", key=f"home_open_{slug}",
                    type="primary", width="stretch", icon=":material/arrow_forward:",
                    icon_position="right", on_click=_go_to, args=(label,),
                )
