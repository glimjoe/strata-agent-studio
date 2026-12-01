import { element as E } from "./research-report.js";

export function inventoryPanel({repo, branch, index, documents}) {
  const panel = E("section", "card inventory");
  const summary = repo + " · " + (branch || "未知分支") + " · " + index.sha.slice(0, 8);
  panel.append(E("h2", "", "收录清单"), E("p", "", summary),
    E("p", "help", "仓库已收录 " + index.files + " 个文件，共 " + index.chunks + " 个切片。"));
  if (index.files >= 100) panel.append(E("p", "notice", "已达 100 个文件的收录上限。"));
  const filter = E("input", "block");
  filter.type = "search";
  const label = E("label", "", "按文件路径或资料标题筛选");
  label.append(filter);
  const lists = E("div");
  const notes = new Set(), guides = new Set();
  for (const doc of documents) {
    if (doc.origin.startsWith("note:")) notes.add(doc.title.trim());
    else if (doc.origin === "guide") guides.add(doc.title);
  }
  function render() {
    lists.replaceChildren();
    const query = filter.value.trim().toLowerCase();
    for (const [name, items] of [["仓库文件", index.paths], ["导入资料", notes], ["内置指南", guides]]) {
      const matches = [...items].filter(item => item.toLowerCase().includes(query)).sort();
      lists.append(E("h3", "", name + "（" + matches.length + "）"));
      if (!matches.length) { lists.append(E("p", "help", query ? "没有匹配项。" : "暂无收录。")); continue; }
      const list = E("ul");
      list.append(...matches.map(item => E("li", "", item)));
      lists.append(list);
    }
  }
  filter.oninput = render;
  render();
  panel.append(label, lists, E("p", "help", "只索引已提交的支持格式，跳过隐藏路径、过大文件及疑似含凭据的内容。"));
  return panel;
}
