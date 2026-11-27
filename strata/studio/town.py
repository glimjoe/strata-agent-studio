"""Persistent interacting residents with position, episodic recall and affinity."""

import threading
from uuid import uuid4

from .model import obj, STRING

RESIDENTS = {
    "lin": ("林岚", "档案员", "档案馆", 1, 1),
    "he": ("何舟", "园艺师", "温室", 5, 2),
    "su": ("苏遥", "制图师", "码头", 3, 4),
}
SPOTS = [
    ("档案馆", 1, 1),
    ("温室", 5, 2),
    ("码头", 3, 4),
    ("集市", 4, 1),
    ("钟楼", 2, 3),
]


class Town:
    def __init__(self, db, model):
        self.db, self.model = db, model
        self.lock = threading.RLock()
        if not db.get("world", "town"):
            db.put(
                "world",
                "town",
                {
                    "tick": 0,
                    "residents": {
                        i: {
                            "name": a,
                            "role": b,
                            "place": c,
                            "x": x,
                            "y": y,
                            "affinity": 0,
                            "visits": 0,
                        }
                        for i, (a, b, c, x, y) in RESIDENTS.items()
                    },
                    "relations": {},
                    "log": [],
                },
            )

    def read(self):
        return self.db.get("world", "town")

    def tick(self):
        with self.lock:
            world = self.read()
            world["tick"] += 1
            t = world["tick"]
            for i, (rid, npc) in enumerate(world["residents"].items()):
                destination = SPOTS[(t // 3 + i if t % 6 < 3 else t // 3) % len(SPOTS)]
                dx, dy = destination[1] - npc["x"], destination[2] - npc["y"]
                if dx:
                    npc["x"] += 1 if dx > 0 else -1
                elif dy:
                    npc["y"] += 1 if dy > 0 else -1
                npc["place"] = next(
                    (s[0] for s in SPOTS if (s[1], s[2]) == (npc["x"], npc["y"])),
                    "街道",
                )
            for i, (a, left) in enumerate(world["residents"].items()):
                for b, right in list(world["residents"].items())[i + 1 :]:
                    if (left["x"], left["y"]) == (right["x"], right["y"]):
                        key = a + "-" + b
                        world["relations"][key] = world["relations"].get(key, 0) + 1
                        world["log"].append(
                            {
                                "tick": t,
                                "action": "meet",
                                "text": left["name"]
                                + " 在"
                                + left["place"]
                                + "遇到了"
                                + right["name"],
                            }
                        )
            world["log"] = world["log"][-80:]
            return self.db.put("world", "town", world)

    def speak(self, rid, message, backend):
        if (
            rid not in RESIDENTS
            or not isinstance(message, str)
            or not 1 <= len(message.strip()) <= 800
        ):
            raise ValueError("居民或对话无效")
        if backend not in ("local", "openai"):
            raise ValueError("未知对话后端")
        with self.lock:
            world = self.read()
            npc = world["residents"][rid]
            scope = "town:" + rid
            memories = self.db.memories(scope)[:8]
            prior = memories[0]["body"] if memories else ""
            delta = (
                2
                if any(w in message for w in ("谢谢", "帮助", "喜欢", "送", "感谢"))
                else -2
                if any(w in message for w in ("讨厌", "滚", "坏"))
                else 1
            )
            if backend == "openai":
                out, _, usage = self.model.request(
                    "扮演给定小镇居民。记得过去交谈，用中文对本次话题直接作答。",
                    {
                        "resident": npc,
                        "message": message,
                        "memories": [m["body"] for m in memories],
                    },
                    schema=obj(reply=STRING),
                )
                reply = out["reply"]
            else:
                reply = (
                    f"我是{npc['name']}，现在在{npc['place']}。"
                    + (
                        f"我记得你上次说过「{prior[:90]}」。"
                        if prior
                        else "这是我们第一次见面。"
                    )
                    + f"我会记下「{message[:100]}」。"
                )
                usage = None
            npc["visits"] += 1
            npc["affinity"] = max(-100, min(100, npc["affinity"] + delta))
            eid = uuid4().hex
            exchange = {
                "id": eid,
                "tick": world["tick"],
                "action": "dialogue",
                "resident": rid,
                "user": message,
                "text": reply,
                "delta": delta,
                "affinity": npc["affinity"],
                "recalled": [m["id"] for m in memories],
                "usage": usage,
            }
            world["log"] = (world["log"] + [exchange])[-80:]
            # Persist the player's episode and the corresponding world change together.
            from ..store import pack
            from .db import stamp

            with self.db.connect() as db:
                db.execute(
                    "INSERT INTO memories VALUES(?,?,?,?,?,?)",
                    ("M" + eid[:12], scope, "episodic", message, stamp(), eid),
                )
                db.execute(
                    "UPDATE studio_objects SET value=?, updated=? WHERE kind='world' AND id='town'",
                    (pack(world), stamp()),
                )
            return exchange
