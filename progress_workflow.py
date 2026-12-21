"""Default milestones for the volunteer association's activity workflow."""

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Milestone:
    name: str
    guidance: str
    team: str = "项目部"
    days_from_activity: int | None = None
    optional: bool = False


WORKFLOW = (
    ("活动前期", (
        Milestone("建立项目部内部讨论群", "邀请项目部相关干事和负责人入群。"),
        Milestone("建立志协内部讨论大群", "邀请负责本次活动的各部门成员入群。"),
        Milestone("完成项目前期讨论", "记录初步方案、讨论结论和待确认事项。"),
        Milestone("确认活动方案并对接承办方", "确认主题、时间、地点、形式；校外活动提前踩点并制作路线表。"),
        Milestone("准备策划及申请材料", "完成活动策划和适用的申请表、签名单；无需为不适用的材料单独准备表格。"),
        Milestone("提交下周活动预告", "周五前发院团委组织实践部、周六前发校志协，按实际报送周手动设置截止日期。"),
        Milestone("召开跨部门分工会", "与事务部、宣传部、外联部明确任务并分工到人；至少提前七天。", days_from_activity=-7),
        Milestone("复核、盖章并提交审批", "提交前复核策划和适用申请表，按要求盖章并上交，获批后群邮策划；至少提前六天。", days_from_activity=-6),
        Milestone("完成前期宣传准备", "确定宣传方案；线下物料提前四天、线上文案提前三天发给师姐；海报提前一至两天张贴。", team="宣传部"),
        Milestone("完成志愿汇活动申请", "由三位负责人完成，至少提前三天。", team="事务部", days_from_activity=-3),
        Milestone("完成志愿者招募与建群", "如需招募，按需完成报名、补招、面试、名单和培训，建立志愿者群；名单提前两天发给师姐。", team="事务部 / 外联部", optional=True),
        Milestone("确认排班和物资负责人", "排班表和物资负责人至少提前两天确认；另外跟进物资采购和清点。", team="事务部", days_from_activity=-2),
        Milestone("发出值班和签到提醒", "活动前一天提醒值班时间；有志愿者时公布签到码。", team="事务部 / 外联部", days_from_activity=-1),
    )),
    ("活动中期", (
        Milestone("落实现场分工和签到签退", "按安排执行值班任务，及时记录并协调处理问题；需要签名单时完成现场签字。", team="各部门"),
        Milestone("收集活动影像和反馈并完成收尾", "筛选上传照片和视频，收集活动反馈，整理现场并归还物资。", team="各部门"),
    )),
    ("活动后期", (
        Milestone("移交签名单", "将签名单交给负责该活动的项目师姐；活动没有签名单可标为不适用。", optional=True),
        Milestone("统计活动工时并整理报销凭证", "统计工时，收集物资信息、发票和报账人，整理收据供月末报销。", team="事务部"),
        Milestone("完成新闻稿", "活动结束当天发给师姐，并转发给相关部门。", team="宣传部", days_from_activity=0),
        Milestone("完成后期宣传", "在活动结束后四天内完成空间、微信推文和视频等适用内容。", team="宣传部", days_from_activity=4),
        Milestone("完成活动总结", "活动结束后一周内完成。", team="宣传部", days_from_activity=7),
        Milestone("汇总志愿者反馈与监督记录", "完成后期对接，将有效反馈填入在线表格，填写监督记录并检查黑白名单。", team="外联部"),
    )),
)


def build_nodes(project_owner: str, activity_date: date | None = None) -> list[dict]:
    nodes = []
    for phase, milestones in WORKFLOW:
        for milestone in milestones:
            offset = milestone.days_from_activity
            deadline = (activity_date + timedelta(days=offset)).isoformat() if activity_date is not None and offset is not None else ""
            nodes.append({
                "name": milestone.name,
                "phase": phase,
                "guidance": milestone.guidance,
                "optional": milestone.optional,
                "status": "未开始",
                "owner": project_owner if milestone.team == "项目部" else milestone.team,
                "deadline": deadline,
                "notes": "",
            })
    return nodes


def progress_counts(nodes: list[dict]) -> tuple[int, int]:
    return (
        sum(node.get("status") == "已完成" for node in nodes),
        sum(node.get("status") != "不适用" for node in nodes),
    )
