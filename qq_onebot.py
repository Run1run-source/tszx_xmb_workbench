import json
import re
from sqlite3 import Error as SQLiteError
from pathlib import Path
from time import monotonic, sleep
from tomllib import TOMLDecodeError, load
from uuid import uuid4

from websockets.exceptions import InvalidStatus, WebSocketException
from websockets.sync.client import connect

from qq_bindings import activate_group, disable_group, group_generation, set_bot_status


ADDRESS = "ws://127.0.0.1:3001/"
RECENT_MESSAGE_LIMIT = 2048
RHETORICAL_THRESHOLD = 0.50

RULES = (
    "【志协讨论群规】\n"
    "1. 命令式：用商量的语气说明需要做什么、什么时候完成。\n"
    "2. 否定式：说清具体顾虑，并提出可以怎么修改。\n"
    "3. 反问式：直接说明疑问，或复述之前的讨论结论。\n"
    "4. 说教式：先确认自己有没有说清楚，欢迎对方提问。\n"
    "5. 单扣符号：请用文字说明疑问或感受。"
)

# 用整数计分，50 对应 0.50。
RHETORICAL_CUES = (
    (75, re.compile(r"还(?:用|需要)说")),
    (70, re.compile(r"难道")),
    (65, re.compile(
        r"(?:之前|上次|刚才)[^。！？!?]{0,16}不是"
        r"[^。！？!?]{0,24}(?:决定|讨论|说过|定过)[^。！？!?]{0,12}吗"
    )),
    (60, re.compile(r"何必|何尝")),
    (60, re.compile(r"怎么(?:会|能|可能)")),
    (60, re.compile(r"哪(?:里|儿)?有")),
    (60, re.compile(r"不就是")),
)

INFORMATION_CUES = re.compile(
    r"几点|几号|几个人|多少钱|多少人|多少份|什么(?:时候|原因|办法)|"
    r"在(?:哪里|哪儿|哪个)|是谁|叫什么|"
    r"(?:怎么|如何)(?:才能|才|能|可以)?"
    r"(?:联系|联络|找到|报名|提交|下载|打开|到达|查询)"
)


def rhetorical_score(text):
    """给每句话分别打分，返回最高的反问倾向分。"""
    best_score = 0

    for sentence in re.split(r"[。！？!?；;\r\n]+", text):
        points = sum(
            weight
            for weight, pattern in RHETORICAL_CUES
            if pattern.search(sentence)
        )
        if INFORMATION_CUES.search(sentence):
            points -= 40

        best_score = max(best_score, max(0, min(100, points)))

    return best_score / 100


def find_reminder(text):
    """返回群规改写建议。没有命中时返回空字符串。"""
    text = text.strip()

    if re.fullmatch(r"[\s。．.!！?？,，、…~～；;：:]+", text):
        return "可以用一句话说说你的疑问或想法，方便大家理解你的意思。"

    if re.fullmatch(r"(?:你听懂了吗|你能明白我的意思吗)[？?。！!]*", text):
        return "可以试试：「我刚才有没有哪部分没说清楚？我可以再解释一下。」"

    if re.match(
        r"^(?:不是[，,\s]*)?你(?:这样|这[个种](?:方案|办法|想法))"
        r"[^。！？!?]{0,20}根本(?:就)?不行",
        text,
    ):
        return "可以先说清楚你担心哪里会出问题，再提一个修改建议。"

    if rhetorical_score(text) >= RHETORICAL_THRESHOLD:
        return "这句可能会被读成反问。可以直接说出你的疑问，或请大家确认上次的讨论结论。"

    if re.match(
        r"^(?:你(?:们)?(?:马上|立刻)(?:把|给我)|(?:马上|立刻)把)",
        text,
    ) or re.fullmatch(
        r"[^。！？!?，,]{1,12}就(?:在)?今天晚上之前整理出来吧[。！!]*",
        text,
    ):
        return "可以试试：「辛苦啦，今晚之前方便整理出来吗？我们到时一起看看。」"

    return ""


def text_segment(text):
    return {"type": "text", "data": {"text": text}}


def send_group_reply(socket, group_id, message):
    socket.send(json.dumps({
        "action": "send_group_msg",
        "params": {"group_id": int(group_id), "message": message},
        "echo": uuid4().hex,
    }, ensure_ascii=False))


def qq_id(value):
    value = str(value)
    return value if re.fullmatch(r"[1-9][0-9]{0,19}", value) else None


class QQBot:
    """Shared bot running independently of the two web workbenches."""

    def __init__(self):
        self._recent_messages = {}

    def run(self, token):
        set_bot_status("正在连接 NapCat")
        while True:
            try:
                with connect(
                    ADDRESS,
                    additional_headers={"Authorization": f"Bearer {token}"},
                    proxy=None,
                    open_timeout=5,
                    close_timeout=2,
                ) as socket:
                    self._listen(socket)
            except InvalidStatus as error:
                if error.response.status_code in (401, 403):
                    break
            except PermissionError:
                break
            except (OSError, TimeoutError, WebSocketException):
                pass
            set_bot_status("NapCat 未连接，5 秒后重试")
            sleep(5)
        set_bot_status("鉴权失败，请核对 WebSocket Token 后重启机器人", running=False)
        print("鉴权失败，请核对 WebSocket Token。")

    def _listen(self, socket):
        discussions = {}
        status_echo = None
        deadline = 0.0
        next_probe = 0.0
        online = False
        status = "正在确认 QQ 是否在线"
        send_error = ""
        set_bot_status(status)
        while True:
            now = monotonic()
            if status_echo is not None and now >= deadline:
                raise TimeoutError("No response to get_status")
            if status_echo is None and now >= next_probe:
                status_echo = uuid4().hex
                socket.send(json.dumps({"action": "get_status", "params": {}, "echo": status_echo}))
                deadline = now + 8
            try:
                raw = socket.recv(timeout=1)
            except TimeoutError:
                continue
            try:
                event = json.loads(raw)
            except (ValueError, UnicodeError):
                continue
            if not isinstance(event, dict):
                continue
            if event.get("retcode") == 1403:
                raise PermissionError("NapCat rejected authorization")
            if status_echo is not None and event.get("echo") == status_echo:
                status_echo = None
                next_probe = monotonic() + 15
                data = event.get("data")
                online = event.get("retcode") == 0 and isinstance(data, dict) and data.get("online") is True
                if not online:
                    discussions.clear()
                status = "QQ 在线" if online else "NapCat 已连接，QQ 未确认在线"
                set_bot_status(status, online=online, send_error=send_error)
                continue
            if isinstance(event.get("echo"), str):
                failure = "" if event.get("retcode") == 0 else "群消息发送失败，请检查机器人是否仍在群中、能否发言。"
                if failure != send_error:
                    send_error = failure
                    set_bot_status(status, online=online, send_error=send_error)
                continue
            if online:
                self._handle_event(socket, event, discussions)

    def _is_duplicate(self, group_id, message_id):
        if not isinstance(message_id, (int, str)):
            return False
        key = (group_id, str(message_id))
        if key in self._recent_messages:
            return True
        self._recent_messages[key] = None
        if len(self._recent_messages) > RECENT_MESSAGE_LIMIT:
            self._recent_messages.pop(next(iter(self._recent_messages)))
        return False


    def _handle_event(self, socket, event, discussions):
        group_id = qq_id(event.get("group_id"))
        sender_id = qq_id(event.get("user_id"))
        self_id = qq_id(event.get("self_id"))
        if not group_id or not sender_id or not self_id:
            return
        if event.get("post_type") == "notice" and event.get("notice_type") == "group_decrease":
            if sender_id == self_id:
                disable_group(group_id)
                discussions.pop(group_id, None)
            return
        if event.get("post_type") != "message" or event.get("message_type") != "group" or sender_id == self_id:
            return
        segments = event.get("message")
        if not isinstance(segments, list):
            return
        parts = []
        mentions_bot = False
        for seg in segments:
            if not isinstance(seg, dict) or not isinstance(seg.get("data"), dict):
                continue
            data = seg["data"]
            if seg.get("type") == "text" and isinstance(data.get("text"), str):
                parts.append(data["text"])
            elif seg.get("type") == "at" and str(data.get("qq")) == self_id:
                mentions_bot = True
        text = "".join(parts).strip()
        if not text or self._is_duplicate(group_id, event.get("message_id")):
            return

        sender = event.get("sender")
        admin = isinstance(sender, dict) and sender.get("role") in ("owner", "admin")
        plain_text = len(parts) == len(segments)
        binding = re.fullmatch(r"绑定助手 +([0-9]{8})", text) if plain_text else None
        if binding:
            if admin:
                result = activate_group(group_id, binding[1])
                if result == "enabled":
                    send_group_reply(socket, group_id, [text_segment("本群的讨论助手已启用。任意群成员 @我，并在同一条消息里写「开始」和「讨论」，我就会提醒群规。")])
                elif result == "already_enabled":
                    send_group_reply(socket, group_id, [text_segment("本群已经启用讨论助手，不需要重复绑定。")])
            return

        generation = group_generation(group_id)
        if generation is None:
            discussions.pop(group_id, None)
            return
        if plain_text and text == "停用助手":
            if admin and disable_group(group_id, generation=generation):
                discussions.pop(group_id, None)
                send_group_reply(socket, group_id, [text_segment("本群的讨论助手已停用。")])
            return

        discussion = discussions.get(group_id)
        if discussion is not None and discussion[0] != generation:
            discussions.pop(group_id, None)
            discussion = None

        addressed_to_bot = mentions_bot and "讨论" in text
        wants_start = addressed_to_bot and "开始" in text
        wants_end = addressed_to_bot and "结束" in text
        if wants_start or wants_end:
            if discussion is not None and wants_end and sender_id == discussion[1]:
                discussions.pop(group_id, None)
                reply = [text_segment("讨论已结束，群规检查已停止。")]
            elif discussion is None and wants_start:
                discussions[group_id] = (generation, sender_id)
                reply = [text_segment(f"讨论已开始。发起人可 @我，并在同一条消息里写「结束」和「讨论」。\n\n{RULES}")]
            else:
                return
        elif discussion is not None and (reminder := find_reminder(text)):
            reply = [
                {"type": "at", "data": {"qq": sender_id}},
                text_segment(f" 群规小提醒：{reminder}"),
            ]
        else:
            return

        if group_generation(group_id) == generation:
            send_group_reply(socket, group_id, reply)


def main():
    import msvcrt

    folder = Path(__file__).resolve().parent
    with (folder / "qq_bot.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print("无法取得机器人服务锁。如果机器人已经运行，只保留原来的窗口即可。")
            return

        try:
            with (folder / ".streamlit" / "secrets.toml").open("rb") as config:
                token = load(config)["qq_bot"]["websocket_token"]
            if not isinstance(token, str) or not token.strip():
                raise ValueError
        except (FileNotFoundError, KeyError, TOMLDecodeError, ValueError):
            message = "请检查 .streamlit/secrets.toml 中的 [qq_bot] 和 websocket_token。"
            set_bot_status(message, running=False)
            print(message)
            return

        print("机器人服务已启动。查看管理员后台可确认 QQ 是否在线。")
        try:
            QQBot().run(token.strip())
        except KeyboardInterrupt:
            set_bot_status("机器人已停止", running=False)
            print("机器人已停止。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, SQLiteError):
        print("无法读取配置或写入机器人状态，请检查项目目录权限。")
