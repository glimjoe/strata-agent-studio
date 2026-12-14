"""Choose verbatim passages from the evidence supplied to the local writer."""
import re

from .knowledge import tokens


def asks_recent_commits(question):
    return bool(re.search(r"最近|近期|最新|recent|latest", question, re.I)
                and re.search(r"提交|commit", question, re.I))


def passage(question, terms, doc, original, parent_terms):
    body = doc["body"]
    offset = doc.get("body_start", 0)
    if original.get("origin") == "git-documents":
        if len(body) < len(original["body"]):
            body = body.rpartition("\n")[0]
        return len(terms) + 3, {"start": 0, "text": body} if body else None
    if original.get("origin") == "git" and asks_recent_commits(question):
        subjects = list(re.finditer(r'"title":\s*("(?:[^"\\]|\\.)*")', body))
        if subjects:
            subject = subjects[-1]
            if len(subject[1]) > 2:
                return len(terms) + 2, {"start": offset + subject.start(1) + 1, "text": subject[1][1:-1]}
            return 0, None

    quantity = "多少" in question
    subject = re.search(r"多少(?:的)?([\u3400-\u9fff]+)", question)
    best, overlap, quote = 0, 0, None
    # Split at sentence endings without breaking decimals or file extensions.
    for match in re.finditer(r".+?(?:[。！？!?]+|\.(?=\s)|(?=\n|$))", body):
        raw = match[0]
        line = raw.strip()
        if not match.start() and offset and original["body"][offset - 1] not in "\n。！？!?.":
            continue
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
        previous = len(parent_terms & words)
        if score >= min(2, max(1, len(terms))) and (score, previous) > (best, overlap):
            best = score
            overlap = previous
            quote = {"start": offset + match.start() + len(raw) - len(raw.lstrip()), "text": line}
    return best, quote


def local_answer(question, sources, originals, parent_context=""):
    stop = {"能否", "是否", "还能", "哪些", "什么", "怎么", "多少", "这次"}
    terms = set(tokens(re.sub(r"[的了吗能]", " ", question))) - stop
    if any(word in question for word in ("接着做", "继续", "中断")):
        terms.add("恢复")
    if "之前" in terms:
        terms.add("历史")
    parent_terms = set(tokens(parent_context))
    ranked = []
    for doc in sources:
        score, quote = passage(question, terms, doc, originals[doc["id"]], parent_terms)
        overlap = 0
        if parent_terms and quote:
            overlap = len(parent_terms.intersection(tokens(doc["title"] + " " + quote["text"])))
        ranked.append(((score, overlap), doc, quote))
    ranked.sort(key=lambda hit: hit[0], reverse=True)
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
    limitations = ["摘录来自本次保存的资料，可打开编号核对上下文。"]
    if any(originals[doc["id"]]["origin"] == "git-documents" and
           (not quote or len(quote["text"]) < len(originals[doc["id"]]["body"]))
           for _, doc, quote in selected):
        limitations.append("变更清单仅展示部分路径，请展开来源查看全文。")
    return {"answer": "\n\n".join(paragraphs) or "没有可用的来源。",
            "citations": [doc["id"] for _, doc, _ in selected], "excerpts": excerpts,
            "limitations": limitations}
