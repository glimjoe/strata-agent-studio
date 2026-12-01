"""Choose verbatim passages from the evidence supplied to the local writer."""
import re

from .knowledge import tokens


def asks_recent_commits(question):
    return bool(re.search(r"最近|近期|最新|recent|latest", question, re.I)
                and re.search(r"提交|commit", question, re.I))


def passage(question, terms, doc, original):
    body = doc["body"]
    offset = doc.get("body_start", 0)
    # The history tool supplies JSON, so a commit subject is already an exact quotation.
    if original.get("origin") == "git" and asks_recent_commits(question):
        subjects = list(re.finditer(r'"title":\s*("(?:[^"\\]|\\.)*")', body))
        if subjects and len(subjects[-1][1]) > 2:
            subject = subjects[-1]
            return len(terms) + 2, {"start": offset + subject.start(1) + 1, "text": subject[1][1:-1]}

    quantity = "多少" in question
    subject = re.search(r"多少(?:的)?([\u3400-\u9fff]+)", question)
    best, quote = 0, None
    # Split at sentence endings without breaking decimals or file extensions.
    for match in re.finditer(r".+?(?:[。！？!?]+|\.(?=\s)|(?=\n|$))", body):
        raw = match[0]
        line = raw.strip()
        if not line or len(line) > 420 or line.startswith("#") or line.endswith(("?", "？")):
            continue
        if match.end() == len(body) and offset + len(body) < len(original["body"]) and line[-1] not in "。！？!?.":
            continue
        words = set(tokens(line))
        score = len(terms & words)
        if quantity:
            if subject and not set(tokens(subject[1])) & words:
                continue
            if re.search(r"损失|金额|费用|成本", question) and not re.search(
                    r"(?:[¥￥$]\s*\d|[\d零一二两三四五六七八九十百千万亿.,]+\s*(?:元|美元|人民币|块钱))", line):
                continue
            if not re.search(r"\d|[零一二两三四五六七八九十百千万亿]+[元天时分秒]", line):
                continue
        if "恢复" in terms and "恢复" in words and "任务" in words:
            score += 1
            if re.search(r"(?:沿用|同一|原)(?:任务| ID)", line):
                score += 2
        if score >= min(2, max(1, len(terms))) and score > best:
            best = score
            quote = {"start": offset + match.start() + len(raw) - len(raw.lstrip()), "text": line}
    return best, quote


def local_answer(question, sources, originals):
    stop = {"能否", "是否", "还能", "哪些", "什么", "怎么", "多少", "这次"}
    terms = set(tokens(re.sub(r"[的了吗能]", " ", question))) - stop
    if any(word in question for word in ("接着做", "继续", "中断")):
        terms.add("恢复")
    if "之前" in terms:
        terms.add("历史")
    ranked = []
    for doc in sources:
        score, quote = passage(question, terms, doc, originals[doc["id"]])
        ranked.append((score, doc, quote))
    ranked.sort(key=lambda hit: -hit[0])
    selected = ranked[:4]
    excerpts = {doc["id"]: quote for _, doc, quote in selected if quote}
    paragraphs = []
    related = []
    for _, doc, quote in selected:
        ref = f"{doc['title']} [{doc['id']}]"
        if quote:
            paragraphs.append(ref + "\n" + quote["text"])
        else:
            related.append(ref)
    if related:
        paragraphs.append("仅找到相关资料，缺少直接依据。\n" + "\n".join(related))
    return {"answer": "\n\n".join(paragraphs) or "没有可用的来源。",
            "citations": [doc["id"] for _, doc, _ in selected], "excerpts": excerpts,
            "limitations": ["摘录来自本次保存的资料，可打开编号核对上下文。"]}
