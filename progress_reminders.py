"""Deadline reminders displayed inside the staff workbench only."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


PROGRESS_FILE = Path(__file__).resolve().with_name("progress_data.json")
BEIJING = timezone(timedelta(hours=8))


@dataclass(frozen=True)
class DeadlineNotice:
    key: tuple[str, int, date]
    deadline: date
    project: str
    task: str
    owner: str


def beijing_today() -> date:
    return datetime.now(BEIJING).date()


def find_notices(projects: list[dict], today: date) -> list[DeadlineNotice]:
    tomorrow = today + timedelta(days=1)
    notices = []
    for project in projects:
        if not isinstance(project, dict) or not isinstance(project.get("id"), str):
            continue
        nodes = project.get("nodes")
        if not isinstance(nodes, list):
            continue
        for index, node in enumerate(nodes):
            if not isinstance(node, dict) or node.get("status") in ("已完成", "不适用"):
                continue
            try:
                due = date.fromisoformat(node.get("deadline", ""))
            except (ValueError, TypeError):
                continue
            if due <= tomorrow:
                notices.append(DeadlineNotice(
                    (project["id"], index, due), due,
                    project.get("name") or "未命名项目",
                    node.get("name") or "未命名节点",
                    node.get("owner") or project.get("owner") or "待指定",
                ))
    return sorted(notices, key=lambda notice: notice.deadline)
