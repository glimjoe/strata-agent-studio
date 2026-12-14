"use strict";

{
  const form = $("compareForm"), message = $("compareMessage"), result = $("compareResult");
  let revision = 0;

  function clearResult() {
    revision++;
    result.replaceChildren();
    message.textContent = "";
  }
  form.oninput = clearResult;
  $("openCompare").onclick = async () => {
    dialog("compare");
    const version = revision;
    try {
      const commits = await api("/api/compare/commits");
      $("commitChoices").replaceChildren(...commits.map(c => new Option(c.sha.slice(0, 8) + " · " + c.title, c.sha)));
      if (version !== revision || !commits.length) return;
      if (!$("compareBase").value) $("compareBase").value = (commits[1] || commits[0]).sha;
      if (!$("compareHead").value) $("compareHead").value = commits[0].sha;
    } catch (error) {
      if (version === revision) message.textContent = error.message;
    }
  };

  function snapshot(title, side, path, pointer) {
    const card = node("section", "compare-side");
    const types = {number: "数值", string: "字符串", boolean: "布尔值", null: "null"};
    const type = types[side.type];
    card.append(node("h3", "", title), node("code", "hash", side.sha),
      node("p", "hint", path + (pointer ? "#" + pointer : "")),
      node("strong", "", side.display + (type ? "（" + type + "）" : "")));
    if (side.content !== undefined) {
      const details = node("details");
      details.append(node("summary", "", "查看此版本的文件"), node("pre", "", side.content || "（空文件）"));
      card.append(details);
    }
    return card;
  }

  form.onsubmit = async event => {
    event.preventDefault();
    clearResult();
    const version = revision;
    const request = {base: $("compareBase").value.trim(), head: $("compareHead").value.trim(),
      path: $("comparePath").value, pointer: $("comparePointer").value};
    message.textContent = "正在读取两个提交…";
    try {
      const data = await api("/api/compare", request);
      if (version !== revision) return;
      const labels = {same: "两端相同", changed: "两端不同", unknown: "证据不足，无法比较"};
      message.textContent = labels[data.status];
      const grid = node("div", "compare-grid");
      grid.append(snapshot("基准版本 A", data.base, data.path, data.pointer),
        snapshot("对照版本 B", data.head, data.path, data.pointer));
      result.append(grid);
      if (data.diff) result.append(node("h3", "", "行差异（A → B）"), node("pre", "", data.diff));
      if (data.truncated) result.append(node("p", "hint", "仅展示差异的前 16 KiB，可展开两端文件继续核对。"));
      const trace = button("outline", "调查当前分支的变更历史", () => {
        $("compare").close();
        $("impact").close();
        compose();
        $("prompt").value = data.path + (data.pointer || "") + " 在哪些提交中发生过变化？";
        $("spec").value = data.pointer ? data.path + "#" + data.pointer : data.path + "::";
        $("spec").closest("details").open = true;
        if (!data.pointer) $("spec").focus();
      });
      result.append(trace);
    } catch (error) {
      if (version === revision) message.textContent = error.message;
    }
  };
}
