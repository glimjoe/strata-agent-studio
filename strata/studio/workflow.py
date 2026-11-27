"""Validate and execute low-code DAGs with explicit input dependencies."""

from collections import deque

KINDS = ("retrieve", "plan", "write", "review", "revise", "remember")
DEFAULT = {
    "name": "双源审稿",
    "nodes": [
        {"id": "plan", "op": "plan"},
        {"id": "sources", "op": "retrieve"},
        {"id": "draft", "op": "write"},
        {"id": "critique", "op": "review"},
        {"id": "final", "op": "revise"},
    ],
    "edges": [
        ["plan", "sources"],
        ["sources", "draft"],
        ["draft", "critique"],
        ["draft", "final"],
        ["critique", "final"],
    ],
}


def order(graph):
    if (
        not isinstance(graph, dict)
        or not isinstance(graph.get("nodes"), list)
        or not 1 <= len(graph["nodes"]) <= 16
    ):
        raise ValueError("图需要 1 到 16 个节点")
    nodes = {}
    for node in graph["nodes"]:
        if not isinstance(node, dict):
            raise ValueError("节点格式无效")
        nid = node.get("id")
        if (
            not isinstance(nid, str)
            or not nid.isidentifier()
            or len(nid) > 32
            or nid in nodes
            or node.get("op") not in KINDS
        ):
            raise ValueError("节点 ID 重复或算子无效")
        nodes[nid] = node["op"]
    edges = graph.get("edges")
    if not isinstance(edges, list) or len(edges) > 80:
        raise ValueError("依赖边无效")
    incoming = {n: [] for n in nodes}
    outgoing = {n: [] for n in nodes}
    for edge in edges:
        if (
            not isinstance(edge, list)
            or len(edge) != 2
            or not all(isinstance(n, str) and n in nodes for n in edge)
        ):
            raise ValueError("边引用了未知节点")
        a, b = edge
        if b in outgoing[a]:
            raise ValueError("依赖边重复")
        incoming[b].append(a)
        outgoing[a].append(b)
    pending = {k: len(v) for k, v in incoming.items()}
    queue = deque(k for k, v in pending.items() if not v)
    result = []
    while queue:
        nid = queue.popleft()
        result.append((nid, nodes[nid], incoming[nid]))
        for out in outgoing[nid]:
            pending[out] -= 1
            if not pending[out]:
                queue.append(out)
    if len(result) != len(nodes):
        raise ValueError("依赖包含环，无法执行")
    leaves = [n for n in nodes if not outgoing[n]]
    if len(leaves) != 1 or nodes[leaves[0]] not in ("write", "revise", "remember"):
        raise ValueError("工作流需要唯一的写作、修订或记忆输出节点")
    for nid, op, parents in result:
        types = [nodes[p] for p in parents]
        drafts = sum(t in ("write", "revise") for t in types)
        valid = {
            "plan": not parents,
            "retrieve": all(t == "plan" for t in types),
            "write": bool(types) and all(t == "retrieve" for t in types),
            "review": drafts == len(types) == 1,
            "remember": drafts == len(types) == 1,
            "revise": drafts == 1 and types.count("review") == 1 and len(types) == 2,
        }
        if not valid[op]:
            raise ValueError(
                "节点 " + nid + " 的输入类型与算子不匹配；写作需检索，修订需草稿与审稿"
            )
    return result
