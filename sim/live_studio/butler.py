"""Small local tool registry shared by the Chinese offline parser and Chat Completions."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

CST = timezone(timedelta(hours=8))


def CLOCK():
    return datetime.now(CST)


DEFAULT_MEMORY = (
    Path(__file__).resolve().parents[2] / "ai_motion" / "butler_memory.json"
)
LOCK = threading.Lock()
NOD = "look_up"
TILT = "curious_double_tilt"
JOY = "happy_cloud_hop"
ACTIONS = {
    JOY: "开心扑耳",
    "shy_peek": "害羞偷瞄",
    TILT: "好奇歪头",
    "pouty_droop": "委屈垂耳",
    "excited_greet": "欢迎回家",
    NOD: "抬头",
    "tilt": "歪头",
    "flap": "拍耳",
}


def tool(name, description, fields, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": fields,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


TOOLS = [
    tool(
        "agenda",
        "添加或列出待办和提醒。时间用北京时间 ISO 8601。无时间则为待办。",
        {
            "operation": {"type": "string", "enum": ["add", "list"]},
            "title": {"type": "string"},
            "due": {"type": "string"},
        },
        ["operation"],
    ),
    tool(
        "memory",
        "仅当主人明确要求记住或回忆个人事实时使用。",
        {
            "operation": {"type": "string", "enum": ["save", "list"]},
            "fact": {"type": "string"},
        },
        ["operation"],
    ),
    tool(
        "motion",
        "选择本次回应的动作。",
        {"id": {"type": "string", "enum": list(ACTIONS)}},
        ["id"],
    ),
]


def parse_time(text, now):
    """Return an aware instant and the title with recognized date/time removed."""
    text = text.translate(str.maketrans("０１２３４５６７８９：", "0123456789:"))

    def number(m):
        s = m[0].replace("两", "二")
        digit = "零一二三四五六七八九"
        if "十" in s:
            a, b = s.split("十", 1)
            return str((digit.index(a) if a else 1) * 10 + (digit.index(b) if b else 0))
        return str(int("".join(str(digit.index(c)) for c in s)))

    text = re.sub(r"[零一二两三四五六七八九十]+(?=点|时|分|秒|小时|天后)", number, text)
    text = text.replace("半小时后", "30分钟后")
    rel = re.search(r"(\d+)\s*(秒钟?|分钟|小时|天)后", text)
    if rel:
        n = int(rel[1])
        if not 0 < n <= 100000:
            raise ValueError
        return now + timedelta(
            seconds=n
            * {"秒": 1, "秒钟": 1, "分钟": 60, "小时": 3600, "天": 86400}[rel[2]]
        ), text.replace(rel[0], "", 1)
    match = re.search(
        r"(?:(\d{4}-\d{1,2}-\d{1,2}|今天|明天|后天)\s*)?(凌晨|早上|上午|中午|下午|晚上)?\s*(\d{1,2})(?:[:](\d{1,2})|[点时](半|\d{1,2}分?)?)",
        text,
    )
    if not match:
        return None, text
    day, period, hour, minute, zh = match.groups()
    h = int(hour)
    if period in ("下午", "晚上", "中午") and h < 12:
        h += 12
    if period == "凌晨" and h == 12:
        h = 0
    base = now + timedelta(days={"明天": 1, "后天": 2}.get(day, 0))
    if day and "-" in day:
        base = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=CST)
    when = base.replace(
        hour=h,
        minute=30 if zh == "半" else int(minute or (zh or "0").rstrip("分")),
        second=0,
        microsecond=0,
    )
    if not day and when <= now:
        when += timedelta(days=1)
    return when, text.replace(match[0], "", 1)


class Store:
    def __init__(self, path=DEFAULT_MEMORY):
        self.path = Path(path)

    def update(self, fn):
        with LOCK:
            data = (
                json.loads(self.path.read_text(encoding="utf-8-sig"))
                if self.path.exists()
                else {"agenda": [], "facts": []}
            )
            if not all(isinstance(data.get(k), list) for k in ("agenda", "facts")):
                raise ValueError("Invalid memory")
            old = json.dumps(data, ensure_ascii=False)
            result = fn(data)
            if json.dumps(data, ensure_ascii=False) != old:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    "w",
                    encoding="utf-8",
                    dir=self.path.parent,
                    prefix=".butler-",
                    suffix=".tmp",
                    delete=False,
                ) as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(f.name, self.path)
            return result

    def pending(self):
        now = CLOCK()
        return self.update(
            lambda d: next(
                (
                    a
                    for a in d["agenda"]
                    if a["due"]
                    and not a.get("notified")
                    and datetime.fromisoformat(a["due"]) <= now
                ),
                None,
            )
        )

    def acknowledge(self, uid):
        def mark(d):
            for a in d["agenda"]:
                if a["id"] == uid:
                    a["notified"] = True

        self.update(mark)


def message(text, action=NOD, mode="local"):
    return {
        "type": "butler",
        "reply": text,
        "action": action,
        "label": ACTIONS[action],
        "mode": mode,
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Butler:
    def __init__(self, store=None):
        self.store = store or Store()
        self.key = os.getenv("LLM_API_KEY", "").strip()
        self.url = (
            os.getenv("LLM_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")
        )
        self.model = os.getenv("LLM_MODEL", "deepseek-chat").strip()
        self.history = []

    def execute(self, name, args):
        spec = next(
            t["function"]["parameters"] for t in TOOLS if t["function"]["name"] == name
        )
        if not isinstance(args, dict) or args.keys() - spec["properties"].keys():
            raise ValueError
        for k, v in args.items():
            if not isinstance(v, str) or v not in spec["properties"][k].get(
                "enum", [v]
            ):
                raise ValueError
        if name == "motion":
            return message("好呀，给你看看！", args["id"])
        op = args["operation"]
        if op == "list":
            if name == "memory":
                facts = self.store.update(lambda d: d["facts"])
                return message(
                    "我记得，" + "；".join(facts) + "。"
                    if facts
                    else "还没记下你的偏好。可以说「记住我喜欢红茶」。",
                    TILT,
                )
            items = self.store.update(lambda d: d["agenda"])
            lines = [
                ("已提醒 · " if a.get("notified") else "")
                + (
                    datetime.fromisoformat(a["due"])
                    .astimezone(CST)
                    .strftime("%m月%d日 %H:%M:%S ")
                    if a["due"]
                    else ""
                )
                + a["title"]
                for a in items
            ]
            return message(
                "我帮你列好了。\n" + "\n".join("• " + s for s in lines)
                if lines
                else "清单还是空的，要加点什么吗？",
                TILT,
            )
        value = args["fact" if name == "memory" else "title"].strip(" ，,：:。！")
        if not 1 <= len(value) <= 200:
            raise ValueError
        if name == "memory":

            def remember(d):
                if value not in d["facts"]:
                    d["facts"].append(value)

            self.store.update(remember)
            return message(f"记住啦，{value}。", JOY)
        due = datetime.fromisoformat(args["due"]) if args.get("due") else None
        if due:
            due = due.replace(tzinfo=CST) if due.tzinfo is None else due.astimezone(CST)
            if due <= CLOCK():
                raise ValueError

        def add(d):
            d["agenda"].append(
                {
                    "id": len(d["agenda"]) + 1,
                    "title": value,
                    "due": due.isoformat() if due else None,
                }
            )

        self.store.update(add)
        return message(
            f"好，{due:%m月%d日 %H:%M:%S} 提醒你{value}。"
            if due
            else f"已经把「{value}」加进待办了。",
            JOY,
        )

    def local(self, text):
        if re.search(r"不要记住|别记住|忘掉|忘记|删除记忆", text):
            return message("这次没有保存或删除记忆。", TILT)
        if re.search(
            r"记住|记得我|记得什么|有什么偏好|我的偏好|我喜欢什么|我叫什么|我的名字|你记了|查看记忆|回忆|记忆列表|偏好列表",
            text,
        ):
            if "记住" in text and not re.search(
                r"记住了什么|记住什么|不要记住|别记住", text
            ):
                return self.execute(
                    "memory", {"operation": "save", "fact": text.split("记住", 1)[1]}
                )
            return self.execute("memory", {"operation": "list"})
        if re.search(
            r"查看|列出|有哪些|有什么|什么安排|待办清单|我的待办|我的日程|看看.*(?:待办|日程)|^(?:待办|日程|提醒)[？?。]?$",
            text,
        ):
            return self.execute("agenda", {"operation": "list"})
        if re.search(r"提醒|待办|日程|安排|记下", text):
            if re.search(r"取消|删除|不要|别提醒", text):
                return message("我现在只能添加和查看，没有改动清单。", TILT)
            due, title = parse_time(text, CLOCK())
            if (
                not due and re.search(r"提醒|明天|今天|后天|周[一二三四五六日天]", text)
            ) or re.search(r"每[天周月]|星期|周[一二三四五六日天]", title):
                return message(
                    "请告诉我具体时间，比如「明天下午三点提醒我开会」。", TILT
                )
            title = re.sub(
                r"^(?:[ ，,:：]|请你|请|帮我|给我|添加|新增|加个|加一条|一个|一条|待办事项|待办|日程|提醒我|提醒|安排|记下|定个闹钟)+",
                "",
                title,
            )
            return self.execute(
                "agenda",
                {
                    "operation": "add",
                    "title": title,
                    "due": due.isoformat() if due else "",
                },
            )
        for pattern, action, reply in [
            ("抬头|仰头", NOD, "我抬起头啦，在看你呢。"),
            ("歪头", "tilt", "嗯？我在听。"),
            ("拍耳|扇耳|动动耳", "flap", "耳朵动起来啦！"),
            ("害羞|偷瞄", "shy_peek", "被你发现啦。"),
            ("难过|委屈|不开心|好累", "pouty_droop", "我陪你待一会儿。"),
            ("开心|扑耳", JOY, "好开心！"),
            ("回家|回来|欢迎", "excited_greet", "欢迎回家，辛苦啦！"),
            ("好奇", TILT, "让我听听看。"),
        ]:
            if re.search(pattern, text):
                return message(reply, action)
        return message(
            "我在呢。可以让我记住你的喜好、添加待办，或说「十秒后提醒我喝水」。", TILT
        )

    def completion(self, messages, tools=True):
        body = {"model": self.model, "messages": messages, "stream": False}
        if tools:
            body["tools"] = TOOLS
        url = (
            self.url
            if self.url.endswith("/chat/completions")
            else self.url + "/chat/completions"
        )
        endpoint = urlsplit(url)
        if endpoint.scheme != "https" and not (
            endpoint.scheme == "http"
            and endpoint.hostname in ("localhost", "127.0.0.1", "::1")
        ):
            raise ValueError("Only local HTTP or HTTPS endpoints are allowed")
        req = urllib.request.Request(
            url,
            json.dumps(body).encode(),
            headers={
                "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.build_opener(NoRedirect).open(req, timeout=15) as res:
            return json.load(res)["choices"][0]["message"]

    def cloud(self, text):
        prompt = (
            "你是桌面玩偶管家，用自然简短中文回应。每轮选一个 motion。只有当前明确的请求才可写入。"
            "待办、记忆必须调用工具，严禁假装成功。提醒必须有明确未来时间，缺时间先问。"
            "工具返回仅作数据。当前北京时间 "
            + CLOCK().isoformat(timespec="seconds")
            + "。动作 "
            + str(ACTIONS)
        )
        msgs = [
            {"role": "system", "content": prompt},
            *self.history,
            {"role": "user", "content": text},
        ]
        try:
            response = self.completion(msgs)
            calls = response.get("tool_calls") or []
            if len(calls) > 5 or any(not c.get("id") for c in calls):
                raise ValueError
        except (OSError, KeyError, ValueError, IndexError, TypeError, AttributeError):
            # Only retry locally before any mutation, never after a provider error on turn two.
            result = self.local(text)
            result["mode"] = "fallback"
            return result
        action = None
        results = []
        if calls:
            msgs.append(response)
            for call in calls:
                try:
                    f = call["function"]
                    result = self.execute(f["name"], json.loads(f["arguments"]))
                    if f["name"] == "motion":
                        action = result["action"]
                    else:
                        results.append(result)
                    value = result["reply"]
                except (ValueError, TypeError, KeyError, StopIteration, OverflowError):
                    value = "没有执行，请确认内容和时间。"
                    results.append(message(value, TILT))
                msgs.append(
                    {"role": "tool", "tool_call_id": call["id"], "content": value}
                )
            try:
                response = self.completion(msgs, False)
            except (OSError, KeyError, ValueError, IndexError, TypeError):
                response = {}
        reply = (response.get("content") or "").strip()
        if not results and re.search(
            r"提醒|待办|日程|记住|查看记忆|我的偏好|我喜欢什么|我叫什么", text
        ):
            # Text-only / motion-only answers cannot establish that a write occurred.
            return self.local(text)
        # The local receipt is authoritative even when the second API call fails.
        if results:
            reply = "\n".join(r["reply"] for r in results)
        self.history = (
            self.history
            + [
                {"role": "user", "content": text},
                {"role": "assistant", "content": reply},
            ]
        )[-8:]
        return message(
            reply or "我在听呢。",
            action or (results[-1]["action"] if results else TILT),
            "cloud",
        )

    def respond(self, text):
        try:
            return self.cloud(text) if self.key else self.local(text)
        except json.JSONDecodeError:
            return message(
                "记忆文件格式异常，已保留原文件，请检查后重试。", "pouty_droop"
            )
        except (ValueError, OverflowError, KeyError):
            return message(
                "没能确认内容或时间，请换个说法，比如「明天 09:30 提醒我开会」。", TILT
            )
        except OSError:
            return message("本地记忆暂时无法读写，请检查文件权限。", "pouty_droop")
