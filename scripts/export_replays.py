"""Export only selected public-demo fields. Run IDs are local inputs, never published."""

import argparse
import json
import re
import sqlite3
from pathlib import Path


def extract(db, rid, kind):
    if not re.fullmatch("[a-f0-9]{32}", rid):
        raise ValueError("无效的本地运行 ID")
    row = db.execute(
        "SELECT status,kind,result FROM studio_runs WHERE id=?", (rid,)
    ).fetchone()
    if not row or row[0] != "completed" or row[1] != kind:
        raise ValueError("请选择已经完成且类型对应的演示")
    events = [
        (role, op, json.loads(raw))
        for role, op, raw in db.execute(
            "SELECT role,action,data FROM studio_events WHERE run_id=? ORDER BY seq",
            (rid,),
        )
    ]
    return json.loads(row[2]), events


def export(db, args):
    result, log = extract(db, args.research, "research")
    commit_match = re.search(r"\b[0-9a-f]{40}\b", result["answer"])
    if not commit_match:
        raise ValueError("请选择引用了公开提交的自仓库调查")
    sha = commit_match[0]
    research = []
    for role, op, d in log:
        if op == "run.started":
            detail = "固定 Git HEAD " + d["head"][:12]
        elif op == "model.result":
            detail = f"{d['model']} · {d['effort']} · 输入 {d['input']} / 输出 {d['output']} tokens"
        elif op == "tool.call":
            detail = (
                d["name"]
                + "("
                + ", ".join(str(v) for v in d["arguments"].values())
                + ")"
            )
        elif op == "tool.result":
            detail = f"{d['name']} 返回 {len(d['sources'])} 条来源"
        elif op == "context.packed":
            detail = f"纳入 {len(d['sources'])} 条证据，使用 {d['used']} / {d['budget']} 字符"
        elif op == "draft.created":
            detail = f"报告引用 {len(d['citations'])} 条来源"
        else:
            continue
        research.append([role, op, detail])
    trained, history = extract(db, args.training, "training")
    travel, travel_events = extract(db, args.travel, "travel")
    if travel["source_mode"] != "live" or travel["city"] != "Chengdu":
        raise ValueError("请选择成都实时样例")
    trace = []
    for role, op, d in travel_events:
        if op == "mcp.initialize":
            text = (
                "stdio · "
                + d["protocol"]
                + " · 发现 "
                + str(len(d["tools"]))
                + " 个工具"
            )
        elif op == "tool.call":
            text = d["name"] + " · Chengdu"
        elif op == "tool.result":
            v = d["result"]
            if d["name"] == "travel_places":
                text = "读取 " + str(len(v["places"])) + " 个带坐标的地点"
            elif d["name"] == "travel_lodging":
                text = "取得 " + str(len(v.get("options", []))) + " 个住宿候选"
            else:
                text = "天气预报来源 " + str(v.get("source", "不可用"))
        elif op == "itinerary.created":
            text = str(d["days"]) + " 天 · 已知费用小计 ¥" + str(d["known_estimate"])
        else:
            continue
        trace.append([role, op, text])

    def score(stage):
        return round(trained[stage]["success"] * trained["test_size"])

    return [
        {
            "id": "git",
            "title": "查出版本变更的原始提交",
            "kind": "ReAct · Git",
            "summary": f"提交 {sha[:9]} 首次将版本号设为 2.0.0。",
            "question": "哪个提交首次把本仓库的版本号设为 2.0.0？",
            "events": research,
            "outcome": re.sub(r"run:[a-f0-9]{32}", "原始 Git 调查", result["answer"]),
            "facts": [
                ["模型", "gpt-6.1-terra / high"],
                ["报告引用", str(len(result["citations"]))],
                ["提交", sha[:9]],
            ],
            "links": [
                [
                    "核对版本字段",
                    "https://github.com/glimjoe/strata-agent-studio/blob/"
                    + sha
                    + "/strata/__init__.py#L3",
                ],
                [
                    "查看该提交",
                    "https://github.com/glimjoe/strata-agent-studio/commit/" + sha,
                ],
            ],
        },
        {
            "id": "policy",
            "title": "训练一个两步工具策略",
            "kind": "SFT → GRPO",
            "summary": f"在 {trained['test_size']} 道留出题上，训练前答对 {score('initial')} 道，监督微调后答对 {score('sft')} 道，GRPO 后答对 {score('grpo')} 道。",
            "question": "在同一组未参与训练的措辞组合上，策略能否正确选工具并执行核验？",
            "success": [d["success"] for _, op, d in history if op == "train.metric"],
            "events": [
                [
                    role,
                    op,
                    f"{d['stage']} · 第 {d['step']} 轮 · loss {d['loss']} · 留出集成功率 {d['success']:.1%}",
                ]
                for role, op, d in history
                if op == "train.metric"
            ],
            "outcome": f"同一留出集共 {trained['test_size']} 题。初始化命中 {score('initial')} 题，监督微调后 {score('sft')} 题，GRPO 更新后 {score('grpo')} 题。测量对象为本地小型 Transformer 对两步工具动作的预测。",
            "facts": [
                ["模型参数", str(trained["parameters"])],
                ["训练 / 留出", f"{trained['train_size']} / {trained['test_size']}"],
                ["随机种子", str(trained["seed"])],
            ],
            "links": [
                [
                    "查看训练实现",
                    "https://github.com/glimjoe/strata-agent-studio/blob/main/strata/studio/training.py",
                ]
            ],
        },
        {
            "id": "trip",
            "title": "为成都编排一日行程",
            "kind": "MCP · 多角色",
            "summary": f"这份成都行程安排了 {len(travel['days'][0]['stops'])} 个地点，并找到了 {len(travel['hotel'].get('options', []))} 个住宿候选。费用只计入有价格的项目。",
            "question": "景点、天气、住宿研究员如何共用一次 MCP 连接并形成行程？",
            "events": trace,
            "outcome": "该次查询安排的地点为 "
            + " → ".join(x["name"] for x in travel["days"][0]["stops"])
            + "。当时返回 "
            + str(len(travel["hotel"].get("options", [])))
            + " 个住宿候选。费用小计仅覆盖已知项目。",
            "facts": [
                ["来源模式", "实时数据快照"],
                ["住宿候选", str(len(travel["hotel"].get("options", [])))],
                ["当日直线里程", str(travel["days"][0]["straight_km"]) + " km"],
            ],
            "links": [
                ["景点 · Wikipedia", "https://en.wikipedia.org/wiki/Chengdu"],
                ["天气 · Open-Meteo", "https://open-meteo.com/"],
                [
                    "地图 · © OpenStreetMap contributors",
                    "https://www.openstreetmap.org/copyright",
                ],
            ],
        },
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("db", "research", "training", "travel", "output"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    with sqlite3.connect(Path(args.db).resolve().as_uri() + "?mode=ro", uri=True) as db:
        data = export(db, args)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if re.search(
        r"/Users/|/private/|/home/|resp_[a-zA-Z0-9]|sk-[a-zA-Z0-9_-]{20}|run:[a-f0-9]{32}",
        text,
    ):
        raise ValueError("样例含有本机信息，未写入")
    Path(args.output).write_text(text)
