import hashlib
import json
import uuid
from datetime import date, timedelta
from itertools import groupby
import io
from pathlib import Path
import streamlit as st

from progress_reminders import PROGRESS_FILE, beijing_today, find_notices
from progress_workflow import build_nodes, progress_counts
from docx_format_checker import check_docx_format
from qq_workbench import render_qq_user_page
from workbench_brand import HOME, LOGO, render_home, render_sidebar, render_workbench_background
from knowledge_storage import KnowledgeStorageNotConfigured, describe_storage_error, download_knowledge_file, list_knowledge_files


def extract_document(filename: str, raw: bytes) -> str:
    """读取 TXT、Markdown、Word(docx) 或 PDF 文件里的文字。"""
    suffix = filename.lower().rsplit(".", 1)[-1]

    if suffix in {"txt", "md"}:
        for encoding in ("utf-8-sig", "gb18030"):
            try:
                return raw.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise ValueError("无法识别文本文件编码，请另存为 UTF-8 后重试。")

    if suffix == "docx":
        try:
            from docx import Document
        except ImportError as error:
            raise RuntimeError("读取 Word 文件需要先安装 python-docx。请在 VS Code 终端运行：python -m pip install python-docx") from error
        document = Document(io.BytesIO(raw))
        parts = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts)

    if suffix == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError as error:
            raise RuntimeError("读取 PDF 文件需要先安装 pypdf。请在 VS Code 终端运行：python -m pip install pypdf") from error
        reader = PdfReader(io.BytesIO(raw))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()

    raise ValueError("暂不支持此文件类型。请使用 TXT、MD、DOCX 或 PDF。")


def read_document(uploaded_file) -> str:
    return extract_document(uploaded_file.name, uploaded_file.getvalue())


def load_saved_knowledge() -> tuple[list[dict[str, str]], list[str]]:
    """Read review reference files from the shared private cloud bucket."""
    documents = []
    errors = []
    try:
        filenames = list_knowledge_files()
    except KnowledgeStorageNotConfigured as error:
        return [], [str(error)]
    except Exception as error:
        return [], ["连接共享资料库失败：" + describe_storage_error(error)]

    for filename in filenames:
        try:
            text = extract_document(filename, download_knowledge_file(filename))
            documents.extend(knowledge_chunks(text, filename))
        except Exception:
            errors.append(f"{filename}：读取失败，请检查文件是否有效。")
    return documents, errors

def knowledge_chunks(text: str, source: str) -> list[dict[str, str]]:
    """按空行拆分资料，保留来源，供简单检索使用。"""
    paragraphs = [part.strip() for part in text.split("\n") if part.strip()]
    return [
        {"source": source, "text": paragraph}
        for paragraph in paragraphs
    ]


def retrieve_knowledge(project_text: str, documents: list[dict[str, str]], limit: int = 8) -> list[dict[str, str]]:
    """用中文双字词重合度找相关资料；结果只作参考，不代替 AI/人工审阅。"""
    import re

    def terms(text: str) -> set[str]:
        compact = re.sub(r"\s+", "", text)
        return {
            compact[index:index + 2]
            for index in range(max(0, len(compact) - 1))
            if compact[index:index + 2].strip()
        }

    query_terms = terms(project_text)
    scored = []
    for item in documents:
        overlap = query_terms & terms(item["text"])
        if overlap:
            scored.append((len(overlap), item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:limit]]


def load_projects() -> list[dict]:
    if not PROGRESS_FILE.exists():
        return []
    try:
        projects = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        return projects if isinstance(projects, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_projects(projects: list[dict]) -> None:
    PROGRESS_FILE.write_text(
        json.dumps(projects, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def delete_project(projects: list[dict], project_id: str) -> list[dict]:
    """返回删除指定项目后的列表，不修改原列表。"""
    return [project for project in projects if project.get("id") != project_id]


@st.fragment(run_every="60s")
def show_deadline_notices():
    today = beijing_today()
    notices = find_notices(load_projects(), today)
    notice_day, seen = st.session_state.get("deadline_notices_seen", (None, set()))
    if notice_day != today:
        seen = set()
    new_notices = {notice.key for notice in notices} - seen
    if new_notices:
        st.toast(
            f"有 {len(new_notices)} 项截止提醒。请在页面顶部查看待办。",
            icon=":material/notifications:", duration="long",
        )
    st.session_state.deadline_notices_seen = (today, seen | new_notices)
    if not notices:
        return

    overdue = sum(notice.deadline < today for notice in notices)
    due_today = sum(notice.deadline == today for notice in notices)
    due_tomorrow = len(notices) - overdue - due_today
    st.warning(f"截止提醒：已逾期 {overdue} 项 · 今天截止 {due_today} 项 · 明天截止 {due_tomorrow} 项")
    with st.expander("查看截止待办"):
        for notice in notices:
            st.text(f"{notice.deadline.isoformat()}｜{notice.project} · {notice.task}｜负责人：{notice.owner}")


st.set_page_config(
    page_title="统数志协 · 项目部干事工作台",
    page_icon=str(LOGO) if LOGO.is_file() else ":material/volunteer_activism:",
    layout="wide",
)

render_workbench_background()
page = render_sidebar()
if page != HOME:
    st.caption("统数志协 · 项目部干事工作台")
show_deadline_notices()

if page == HOME:
    render_home()

elif page == "QQ 群聊助手":
    render_qq_user_page()

elif page == "项目书审阅":
    st.header("项目书审阅")
    st.caption("上传 DOCX 后可先做格式检查；文字审阅指令仍需复制给 AI，当前工作台暂未直接连接 AI 服务。")

    knowledge, knowledge_errors = load_saved_knowledge()
    knowledge_sources = sorted({item["source"] for item in knowledge})
    if knowledge_sources:
        st.success(f"已自动加载管理员维护的 {len(knowledge_sources)} 份审阅资料：" + "、".join(knowledge_sources))
    elif knowledge_errors and "共享资料库" in knowledge_errors[0]:
        st.error(knowledge_errors[0])
    else:
        st.warning("共享资料库中还没有审阅规范。请联系管理员上传资料。")
    for message in knowledge_errors:
        if not (knowledge_errors and "共享资料库" in knowledge_errors[0] and message == knowledge_errors[0]):
            st.error(f"后台资料读取失败：{message}")

    st.subheader("上传需要审阅的项目书")
    project_file = st.file_uploader(
        "上传项目书（Word DOCX、PDF、TXT 或 Markdown）",
        type=["txt", "md", "docx", "pdf"],
        key="review_project_upload",
    )
    project_text = ""
    if project_file is not None:
        try:
            project_text = read_document(project_file)
            if project_text.strip():
                st.success(f"已读取项目书：{project_file.name}（{len(project_text)} 个字符）")
            else:
                st.warning("没有提取到文字。如果这是扫描版 PDF，请先用 OCR 识别，或把 PDF 中的文字复制到输入框。")
        except Exception as error:
            st.error(f"读取项目书失败：{error}")

        if project_file.name.lower().endswith(".docx"):
            st.subheader("DOCX 格式检查")
            st.caption("检查字体、行距、标题格式、编号、模板残留、疑似多余空格和全角/半角标点。不自动修改原文件。")
            docx_fingerprint = hashlib.sha256(project_file.getvalue()).hexdigest()
            if st.button("检查 DOCX 格式", type="primary", key="check_docx_format"):
                try:
                    st.session_state.docx_format_result = check_docx_format(
                        project_file.name,
                        project_file.getvalue(),
                    )
                    st.session_state.docx_format_fingerprint = docx_fingerprint
                except Exception as error:
                    st.session_state.docx_format_result = None
                    st.session_state.docx_format_fingerprint = docx_fingerprint
                    st.error(f"DOCX 格式检查失败：{error}")

            if (
                st.session_state.get("docx_format_result")
                and st.session_state.get("docx_format_fingerprint") == docx_fingerprint
            ):
                result = st.session_state.docx_format_result
                stats = result["stats"]
                st.markdown("#### 检查结果")
                metric_col1, metric_col2, metric_col3 = st.columns(3)
                metric_col1.metric("检查段落", stats["paragraphs"])
                metric_col2.metric("需要修改", stats["errors"])
                metric_col3.metric("需要确认", stats["warnings"])
                if result["passed"] and not result["warnings"]:
                    st.success("没有发现当前规则中的格式问题。")
                elif result["passed"]:
                    st.success("没有发现必须修改的格式问题，但有一些项目需要人工确认。")
                else:
                    st.error("发现需要修改的格式问题，请按下面的建议检查原 Word 文件。")

                for issue in result["errors"]:
                    with st.expander(f"需要修改｜{issue['location']}｜{issue['rule']}"):
                        st.write(issue["message"])
                        st.caption(f"建议：{issue['suggestion']}")
                for issue in result["warnings"]:
                    with st.expander(f"需要确认｜{issue['location']}｜{issue['rule']}"):
                        st.write(issue["message"])
                        st.caption(f"建议：{issue['suggestion']}")
        else:
            st.info("格式检查目前只支持 DOCX；PDF、TXT 和 Markdown 仍可用于文字内容审阅。")

    st.session_state.setdefault("review_project_text", "")
    if project_file is not None and project_text:
        upload_fingerprint = hashlib.sha256(project_file.getvalue()).hexdigest()
        if st.session_state.get("review_project_fingerprint") != upload_fingerprint:
            st.session_state.review_project_text = project_text
            st.session_state.review_project_fingerprint = upload_fingerprint

    project_text = st.text_area(
        "也可以直接把项目书文字粘贴到这里",
        height=280,
        key="review_project_text",
        help="上传 Word/PDF 后，系统会提取其中的文字并填入此框；也可以在此直接粘贴或修改。扫描图片版 PDF 需要先用 OCR 识别文字。",
    )

    if st.button("生成审阅指令", type="primary", key="make_review_prompt"):
        if not project_text.strip():
            st.error("请先上传或粘贴项目书内容。")
        else:
            selected = retrieve_knowledge(
                project_text,
                knowledge,
            )
            if selected:
                evidence = "\n\n".join(
                    f"【来源：{item['source']}】\n{item['text']}"
                    for item in selected
                )
            else:
                evidence = "没有从已添加资料中找到明显相关的段落。请勿编造规范依据。"

            prompt = f"""你是志愿者协会项目书审阅助手。请审阅下方项目书，只依据提供的协会资料提出意见，不要编造规定。

请用表格输出：问题位置｜发现的问题｜修改建议｜修改示例｜依据来源。
没有明确依据的意见，请标注“建议性意见，知识库暂无明确依据”。不要直接改写整篇项目书。

【检索到的协会资料】
{evidence}

【项目书】
{project_text}
"""
            st.session_state.review_generated_prompt = prompt
            st.session_state.review_retrieved_sources = sorted(
                {item["source"] for item in selected}
            )

    if st.session_state.get("review_generated_prompt"):
        st.subheader("审阅指令已生成")
        st.write("这是给 AI 使用的指令文本。当前版本还没有连接 AI 服务，因此不会自动产生审阅意见。复制下面内容，粘贴到你使用的 AI 工具中即可；含内部资料时请遵守协会的数据管理要求。")
        if st.session_state.review_retrieved_sources:
            st.write("找到的资料来源：" + "、".join(st.session_state.review_retrieved_sources))
        else:
            st.warning("没有找到明显相关的知识库段落，生成的指令会提示 AI 不要编造依据。")
        st.code(st.session_state.review_generated_prompt, language="text")
elif page == "项目进度":
    st.header("项目进度与提醒")
    st.caption("为节点保存截止日期后，工作台会提醒今天、明天截止或已经逾期的待办。进度公告仍可手动复制到 QQ 群。")

    projects = load_projects()
    with st.expander("新建项目", expanded=not projects):
        with st.form("create_progress_project"):
            new_name = st.text_input("项目名称")
            new_owner = st.text_input("项目负责人")
            activity_date = st.date_input(
                "活动日期（选填）", value=None,
                help="单日活动可以用这个日期预填部分截止日期；多日活动请在各节点核对和调整日期。",
            )
            create_submitted = st.form_submit_button("创建项目", type="primary")
        if create_submitted:
            if not new_name.strip():
                st.error("请填写项目名称。")
            else:
                projects.append({
                    "id": str(uuid.uuid4()),
                    "name": new_name.strip(),
                    "owner": new_owner.strip() or "待指定",
                    "notes": "",
                    "activity_date": activity_date.isoformat() if activity_date else "",
                    "nodes": build_nodes(new_owner.strip() or "待指定", activity_date),
                })
                save_projects(projects)
                st.rerun()

    if not projects:
        st.info("先展开“新建项目”，创建一个项目后就能记录进度。")
    else:
        project_ids = [project["id"] for project in projects]
        selected_id = st.selectbox(
            "选择项目",
            project_ids,
            key="progress_project_selector",
            format_func=lambda project_id: next(
                project["name"] for project in projects if project["id"] == project_id
            ),
        )
        project = next(item for item in projects if item["id"] == selected_id)
        nodes = project.get("nodes", [])
        completed, applicable = progress_counts(nodes)
        ratio = completed / applicable if applicable else 0.0
        progress_summary = (
            f"整体进度：{completed}/{applicable} 个适用节点已完成（{round(ratio * 100)}%）"
            if applicable else "整体进度：暂无适用节点"
        )
        st.subheader(project["name"])
        st.write(f"负责人：{project.get('owner', '待指定')}")

        delete_confirm_key = f"confirm_delete_project_{selected_id}"
        with st.expander("项目管理", expanded=st.session_state.get(delete_confirm_key, False)):
            st.caption("删除后会同时删除这个项目的全部节点、截止日期和备注，且无法恢复。")
            if not st.session_state.get(delete_confirm_key):
                if st.button("删除当前项目", key=f"delete_project_{selected_id}"):
                    st.session_state[delete_confirm_key] = True
                    st.rerun()
            else:
                st.warning(f"确定要永久删除项目“{project['name']}”吗？")
                confirm_col, cancel_col = st.columns(2)
                with confirm_col:
                    if st.button(
                        "确认永久删除",
                        type="primary",
                        key=f"confirm_delete_{selected_id}",
                    ):
                        projects = delete_project(projects, selected_id)
                        save_projects(projects)
                        st.session_state.pop(delete_confirm_key, None)
                        st.session_state.pop("progress_project_selector", None)
                        st.rerun()
                with cancel_col:
                    if st.button("取消", key=f"cancel_delete_{selected_id}"):
                        st.session_state.pop(delete_confirm_key, None)
                        st.rerun()
        if project.get("activity_date"):
            st.write(f"活动日期：{project['activity_date']}")
        st.progress(ratio, text=progress_summary)
        st.caption("各节点等权计算，标为「不适用」的节点不计入进度。")

        today = beijing_today()
        upcoming = []
        overdue = []
        for node in nodes:
            if node.get("deadline") and node.get("status") not in {"已完成", "不适用"}:
                due = date.fromisoformat(node["deadline"])
                if due < today:
                    overdue.append((node, due))
                elif due <= today + timedelta(days=3):
                    upcoming.append((node, due))
        for node, due in overdue:
            st.error(f"已逾期：{node['name']}（截止 {due.isoformat()}，负责人：{node.get('owner', project.get('owner', '待指定'))}）")
        for node, due in upcoming:
            st.warning(f"即将到期：{node['name']}（截止 {due.isoformat()}，负责人：{node.get('owner', project.get('owner', '待指定'))}）")

        st.subheader("更新项目节点")
        current_phase = None
        for index, node in enumerate(nodes):
            phase = node.get("phase") or "项目节点"
            if phase != current_phase:
                st.markdown(f"#### {phase}")
                current_phase = phase
            with st.expander(f"{index + 1}. {node['name']} · {node.get('status', '未开始')}"):
                if node.get("guidance"):
                    st.caption(node["guidance"])
                form_key = f"node_form_{project['id']}_{index}"
                deadline_enabled = st.checkbox(
                    "设置截止日期",
                    value=bool(node.get("deadline")),
                    key=f"has_deadline_{project['id']}_{index}",
                )
                deadline = None
                if deadline_enabled:
                    default_deadline = date.fromisoformat(node["deadline"]) if node.get("deadline") else today + timedelta(days=7)
                    deadline = st.date_input(
                        "截止日期",
                        value=default_deadline,
                        key=f"deadline_{project['id']}_{index}",
                    )
                with st.form(form_key):
                    statuses = ["未开始", "进行中", "已完成", "延期"]
                    current_status = node.get("status", "未开始")
                    if node.get("optional") or current_status == "不适用":
                        statuses.append("不适用")
                    status = st.selectbox(
                        "状态", statuses,
                        index=statuses.index(current_status) if current_status in statuses else 0,
                        key=f"status_{project['id']}_{index}",
                    )
                    owner = st.text_input(
                        "负责人", value=node.get("owner", project.get("owner", "")),
                        key=f"owner_{project['id']}_{index}",
                    )
                    note = st.text_area(
                        "节点备注或讨论结果", value=node.get("notes", ""),
                        key=f"node_note_{project['id']}_{index}",
                    )
                    submitted = st.form_submit_button("保存这个节点")
                if submitted:
                    node["status"] = status
                    node["owner"] = owner.strip() or "待指定"
                    node["deadline"] = deadline.isoformat() if deadline else ""
                    node["notes"] = note.strip()
                    st.session_state.pop(f"progress_announcement_{project['id']}", None)
                    save_projects(projects)
                    st.rerun()

        st.subheader("项目讨论结果/总体备注")
        with st.form(f"project_notes_form_{project['id']}"):
            overall_notes = st.text_area(
                "记录讨论结论、待办或其他重要信息",
                value=project.get("notes", ""),
                key=f"overall_notes_{project['id']}",
                height=120,
            )
            save_notes = st.form_submit_button("保存项目备注")
        if save_notes:
            project["notes"] = overall_notes.strip()
            st.session_state.pop(f"progress_announcement_{project['id']}", None)
            save_projects(projects)
            st.rerun()

        if st.button("生成 QQ 群进度公告", type="primary", key=f"make_announcement_{project['id']}"):
            lines = [
                f"【{project['name']}｜项目进度】",
                f"负责人：{project.get('owner', '待指定')}",
                progress_summary,
                "",
                "节点情况：",
            ]
            for phase, phase_nodes in groupby(nodes, key=lambda node: node.get("phase")):
                if phase:
                    lines.append(f"【{phase}】")
                for node in phase_nodes:
                    status_text = node.get("status", "未开始")
                    if status_text == "不适用":
                        lines.append(f"- {node['name']}：不适用")
                        continue
                    deadline_text = f"；截止：{node['deadline']}" if node.get("deadline") else ""
                    lines.append(f"- {node['name']}：{status_text}；负责人：{node.get('owner', '待指定')}{deadline_text}")
            if project.get("notes"):
                lines.extend(["", "讨论结果/备注：", project["notes"]])
            lines.extend(["", "请相关负责人核对进度，并在提交材料前完成最终审查。"])
            st.session_state[f"progress_announcement_{project['id']}"] = "\n".join(lines)
        announcement_key = f"progress_announcement_{project['id']}"
        if st.session_state.get(announcement_key):
            st.write("复制以下公告，手动粘贴到 QQ 群：")
            st.code(st.session_state[announcement_key], language="text")
