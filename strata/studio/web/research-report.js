// Render only the answer and evidence saved with this run. Later index changes must
// not change what an old report presents as its source.
export function element(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function sourceLocation(source, workspace, scope) {
  const git = /^git:([a-f0-9]{40,64})(?::(.+?)#(L\d+-L\d+))?$/.exec(source);
  if (git) {
    const [, sha, path, lines] = git;
    const label = path ? path + " · " + lines : "Git 提交 " + sha.slice(0, 8);
    if (!workspace.repository_url) return { label };
    const gitlab = workspace.repository_provider === "gitlab";
    const base = workspace.repository_url + (gitlab ? "/-" : "");
    const href = path
      ? base + "/blob/" + sha + "/" + path.split("/").map(encodeURIComponent).join("/") +
        "#" + (gitlab ? lines.replace("-L", "-") : lines)
      : base + "/commit/" + sha;
    return { label, href };
  }
  if (/^run:[a-f0-9]{32}$/.test(source))
    return { label: "Git 调查记录", href: scope + "/git?run=" + source.slice(4) };
  return { label: source, href: /^https?:\/\//.test(source) ? source : null };
}

export function originalLink(href) {
  const link = element("a", "link", "打开原始来源 ↗");
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

function citation(ref) {
  const button = element("button", "citation", ref.number);
  button.type = "button";
  button.setAttribute("aria-label", "查看引用 " + ref.number + " 的原文");
  button.onclick = () => {
    ref.item.open = true;
    ref.summary.focus({ preventScroll: true });
    ref.item.scrollIntoView({ block: "nearest" });
  };
  return button;
}

export function researchReport(row, workspace, scope) {
  const result = row.result, sources = result.sources || [];
  const report = document.createDocumentFragment();
  const answer = element("article", "answer-card");
  const local = row.request.backend === "local";
  answer.append(element("h2", "", local ? "找到的相关资料" : "研究回答"));
  const body = element("div", "result");
  const evidence = element("div", "evidence-list");
  const references = new Map();
  for (const [index, source] of sources.entries()) {
    const number = index + 1;
    const item = element("details", "evidence");
    const summary = element("summary");
    const location = sourceLocation(source.source, workspace, scope);
    const title = element("span", "evidence-name");
    title.append(element("strong", "", source.title), element("small", "", location.label));
    summary.append(element("span", "ref-number", number), title, element("span", "expand-source"));
    const quote = element("div", "original");
    quote.append(element("blockquote", "", source.body));
    if (location.href) quote.append(originalLink(location.href));
    item.append(summary, quote);
    evidence.append(item);
    const ref = { number, item, summary };
    references.set(source.id, ref);
    if (local) {
      const lines = source.body.trimStart().split("\n");
      const heading = /^#{1,6}\s+(.+)$/.exec(lines[0]);
      const excerpt = element("section", "local-excerpt");
      const title = element("h3", "", heading ? heading[1] : source.title);
      title.append(" ", citation(ref));
      excerpt.append(title, element("p", "", (heading ? lines.slice(1) : lines).join("\n").trim()));
      answer.append(excerpt);
    }
  }
  for (const part of (result.answer || "").split(/(\[D[0-9a-f]{15}\])/g)) {
    const ref = part.startsWith("[") && references.get(part.slice(1, -1));
    if (!ref) { body.append(part); continue; }
    body.append(citation(ref));
  }
  if (local && sources.length) {
    const full = element("details", "full-excerpt");
    full.append(element("summary", "", "查看保存的完整摘录"), body);
    answer.append(full);
  } else answer.append(body);
  if (result.limitations?.length)
    answer.append(element("p", "answer-limits", result.limitations.join(" · ")));
  report.append(answer, element("h2", "sources-title", "引用来源"));
  report.append(sources.length ? evidence : element("p", "help", "这份回答没有保存可打开的来源。"));
  return report;
}
