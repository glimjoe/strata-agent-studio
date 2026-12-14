"use strict";

{
  const form = $("impactForm"), result = $("impactResult"), message = $("impactMessage");
  const base = $("impactBase"), head = $("impactHead");
  const status = {A: "新增", M: "修改", D: "删除", T: "类型变化"};
  const scopeNote = "按路径比较两端，改名计为删除和新增。关联提交只表示该侧独有提交触及此路径，每个文件每侧最多列 5 条。";
  const inference = "模块按前两级目录归组。分类与建议由本地规则推断，未执行测试。每个文件最多列出 5 处 B 端同名调用线索，无法确认动态调用、外部依赖和线上行为。";
  let revision = 0;
  const choices = new Map();

  function clear() {
    revision++;
    result.replaceChildren();
    message.textContent = "";
    form.querySelector("button").disabled = false;
  }
  form.oninput = clear;
  base.onfocus = head.onfocus = event => event.target.select();
  $("openImpact").onclick = async () => {
    dialog("impact");
    clear();
    const version = revision;
    choices.clear();
    $("impactChoices").replaceChildren();
    message.textContent = "正在读取本地版本…";
    try {
      const [refs, commits] = await Promise.all([api("/api/impact/refs"), api("/api/compare/commits")]);
      if (version !== revision) return;
      const options = refs.map(ref => {
        const label = ref.name.replace(/^refs\/heads\//, "分支 · ").replace(/^refs\/tags\//, "标签 · ")
          .replace(/^refs\/remotes\//, "远程 · ");
        choices.set(label, ref.sha);
        return new Option(ref.sha.slice(0, 10), label);
      });
      $("impactChoices").replaceChildren(...options, ...commits.map(c => new Option(c.title, c.sha)));
      if (!base.value && commits.length) base.value = (commits[1] || commits[0]).sha;
      if (!head.value && commits.length) head.value = commits[0].sha;
      message.textContent = "";
    } catch (error) {
      if (version === revision) message.textContent = error.message;
    }
  };

  function inspect(data, path) {
    $("compareBase").value = data.base;
    $("compareHead").value = data.head;
    $("comparePath").value = path;
    $("comparePointer").value = "";
    $("compareForm").dispatchEvent(new Event("input"));
    dialog("compare");
    $("compareForm").requestSubmit();
  }

  function evidence(file) {
    return [
      ...file.lines.map(l => l.side + " L" + l.line + "  " + l.text),
      ...file.commits.map(c => c.side + " 侧提交 " + c.sha + "  " + c.title),
      ...(!file.commits.length ? ["未取得路径关联提交。"] : []),
      ...(file.more_commits ? ["还有关联提交未列出。"] : []),
      ...file.limits
    ];
  }

  function hints(file) {
    const lines = [file.module + " · " + file.kind];
    if (file.advice) lines.push(file.advice);
    for (const c of file.callers) lines.push("可能调用 " + c.symbol + " · B " + c.path + ":" + c.line + "  " + c.text);
    if (file.symbols?.length && !file.callers.length) lines.push("未定位到可核对的同名调用，影响范围待确认。");
    return lines;
  }

  function coverage(data) {
    const modules = new Set(data.files.map(file => file.module));
    const reviewed = data.files.filter(file => file.advice);
    const calls = new Set(reviewed.flatMap(file => file.callers.map(hit => hit.path)));
    return "已列出 " + data.files.length + " 个路径，按目录归为 " + modules.size +
      " 组。其中 " + reviewed.length + " 个有回归建议，" + (data.files.length - reviewed.length) +
      " 个需人工核对。B 端同名调用线索涉及 " + calls.size + " 个文件。";
  }

  function download(data, summary) {
    // Indent repository-controlled lines as literal Markdown, including commit subjects.
    const block = rows => rows.map(row => "    " + row.replace(/[\r\n]/g, " ")).join("\n");
    const sections = ["# 版本影响分析", block([workspace?.name || "", "A " + data.base, "B " + data.head]),
      summary, coverage(data),
      scopeNote, inference, ...data.warnings];
    for (const file of data.files) {
      sections.push("## " + status[file.status], block([file.path, ...evidence(file)]),
        "本地推断与回归建议", block(hints(file)));
    }
    const link = node("a");
    link.href = URL.createObjectURL(new Blob([sections.join("\n\n") + "\n"], {type:"text/markdown"}));
    link.download = "impact-" + data.base.slice(0, 8) + "-" + data.head.slice(0, 8) + ".md";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  function fileRow(data, file) {
    const details = node("details", "impact-file");
    const title = node("summary");
    title.append(node("span", "chip", status[file.status]), node("b", "", file.path),
      node("small", "", file.advice ? file.kind : "待核对"));
    const grid = node("div", "compare-grid");
    const facts = node("section"), review = node("section", "compare-side");
    facts.append(node("h3", "", "Git 证据"), node("pre", "", evidence(file).join("\n")));
    if (file.comparable) facts.append(button("outline", "对比两端原文", () => inspect(data, file.path)));
    review.append(node("h3", "", "本地推断与回归建议"), ...hints(file).map(line => node("p", "", line)));
    for (const path of new Set(file.callers.map(hit => hit.path))) {
      if (path !== file.path) review.append(button("outline", "查看调用原文 · " + path, () => inspect(data, path)));
    }
    grid.append(facts, review);
    details.append(title, grid);
    return details;
  }

  function render(data) {
    const summary = Object.entries(status).map(([key, label]) => label + " " + (data.counts[key] || 0)).join(" · ");
    const bar = node("div", "section-head");
    bar.append(node("h3", "", summary), button("outline", "导出报告 ↓", () => download(data, summary)));
    result.append(bar, node("code", "", "A " + data.base + " → B " + data.head),
      node("p", "hint", scopeNote), ...data.warnings.map(w => node("p", "impact-limit", w)));
    if (!data.files.length) {
      result.append(node("p", "", "两端文件一致，期间仍可能发生过修改和回滚。"));
      return;
    }
    result.append(node("p", "impact-coverage", coverage(data)));
    const group = node("select"), search = node("input"), list = node("div");
    group.setAttribute("aria-label", "按模块筛选");
    group.add(new Option("全部模块", ""));
    const counts = new Map();
    for (const file of data.files) counts.set(file.module, (counts.get(file.module) || 0) + 1);
    for (const [name, count] of counts) group.add(new Option(name + " · " + count, name));
    search.type = "search";
    search.placeholder = "筛选路径、类型、提交或关键词";
    search.setAttribute("aria-label", search.placeholder);
    function filter() {
      const term = search.value.trim().toLowerCase();
      const files = data.files.filter(f => (!group.value || group.value === f.module) &&
        [f.path, status[f.status], ...hints(f), ...evidence(f)].join(" ").toLowerCase().includes(term));
      list.replaceChildren(...files.map(f => fileRow(data, f)));
      if (!files.length) list.textContent = "没有符合筛选条件的文件。";
      else list.firstChild.open = true;
    }
    group.onchange = search.oninput = filter;
    const filters = node("div", "compare-grid impact-filters");
    filters.append(group, search);
    result.append(node("p", "hint", inference), filters, list);
    filter();
  }

  form.onsubmit = async event => {
    event.preventDefault();
    clear();
    const version = revision;
    form.querySelector("button").disabled = true;
    message.textContent = "正在比较快照、关联提交和调用线索…";
    const resolve = input => choices.get(input.value.trim()) || input.value.trim();
    try {
      const data = await api("/api/impact", {base: resolve(base), head: resolve(head)});
      if (revision !== version) return;
      message.textContent = "";
      render(data);
    } catch (error) {
      if (revision === version) message.textContent = error.message;
    } finally {
      if (revision === version) form.querySelector("button").disabled = false;
    }
  };
  if (location.hash === "#impact") $("openImpact").click();
}
