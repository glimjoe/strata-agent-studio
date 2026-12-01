import { element as E } from "./research-report.js";

const route = "/studio/api/model-services";
const formats = {responses: "OpenAI 风格 · Responses", chat: "OpenAI 风格 · Chat Completions", messages: "Claude 风格 · Messages"};

export function modelTitle(model) {
  return model.name && model.name !== model.id ? model.name + "（" + model.id + "）" : model.id;
}

export function modelSearch(hint) {
  const input = E("input", "block");
  input.type = "search";
  input.placeholder = hint;
  input.setAttribute("aria-label", hint);
  return input;
}

function field(name, control) {
  const label = E("label", "field", name);
  label.append(control);
  return label;
}
function button(name, action, status, available = () => true) {
  const btn = E("button", "", name);
  btn.type = "button";
  btn.onclick = async () => {
    btn.disabled = true;
    try { await action(); }
    catch (err) { status.textContent = err.message; }
    finally { btn.disabled = !available(); }
  };
  return btn;
}

export async function modelSettings(api, dialog, changed) {
  const page = E("div", "provider-settings"), status = E("p", "notice");
  status.setAttribute("role", "status");
  const call = (action, body) => api(route + (action ? "/" + action : ""), body, true);
  dialog("管理模型服务", page, status);
  let presets;
  async function list() {
    const data = await call("");
    presets = data.presets;
    changed(data.connections);
    status.textContent = "";
    page.replaceChildren(button("添加服务", () => edit(null), status));
    for (const c of data.connections) {
      const row = E("section", "provider-row");
      const meta = E("p", "help", formats[c.protocol] + " · 已勾选 " + c.enabled.length + " 项 · 上次获取 " + new Date(c.checked_at).toLocaleString());
      row.append(E("strong", "", c.name), meta);
      if (c.error) row.append(E("p", "notice", c.error));
      row.append(button("编辑服务", () => edit(c), status), button("刷新目录", async () => {
        try { await call("refresh", {id: c.id, version: c.version}); }
        finally { await list(); }
      }, status));
      page.append(row);
    }
  }

  function edit(old) {
    status.textContent = "";
    const preset = E("select"), protocol = E("select"), name = E("input"), base = E("input");
    const directory = E("input"), key = E("input"), preview = E("p", "endpoint-preview"), models = E("div");
    key.type = "password"; key.autocomplete = "new-password";
    key.placeholder = old ? "保留现有 Key，或输入新 Key" : "输入这条连接的 API Key";
    directory.placeholder = "按接口自动选择";
    for (const [id, p] of Object.entries(presets)) preset.add(new Option(p.name, id));
    preset.value = old?.preset || "deepseek";
    const options = () => {
      protocol.replaceChildren(...Object.keys(presets[preset.value].bases).map(id => new Option(formats[id], id)));
    };
    options();
    if (old) protocol.value = old.protocol;
    base.value = old?.base_url || presets[preset.value].bases[protocol.value];
    name.value = old?.name || presets[preset.value].name;
    directory.value = old?.directory_path || "";
    let draft, catalogReady = !!old, addressReady = false, revision = 0, addressRevision = 0;
    const fields = () => ({id: old?.id, version: old?.version, name: name.value.trim(), preset: preset.value,
      protocol: protocol.value, base_url: base.value.trim(), directory_path: directory.value.trim()});
    function checks(rows, enabled) {
      models.replaceChildren(E("strong", "", rows.length ? "在工作台显示的模型" : "当前 Key 未返回任何模型"));
      if (!rows.length) return;
      const filter = modelSearch("按模型名称或 ID 筛选");
      const list = E("div", "model-checks"), empty = E("p", "help", "没有匹配的模型");
      empty.setAttribute("role", "status");
      empty.hidden = true;
      models.append(filter, list, empty);
      for (const m of rows) {
        const input = E("input"); input.type = "checkbox"; input.value = m.id;
        input.checked = enabled.includes(m.id) && !m.unavailable; input.disabled = !!m.unavailable;
        const label = E("label");
        const title = modelTitle(m);
        label.dataset.search = title.toLowerCase();
        label.append(input, " " + title + (m.unavailable ? " · " + m.unavailable : ""));
        list.append(label);
      }
      filter.oninput = () => {
        const query = filter.value.trim().toLowerCase();
        for (const row of list.children) row.hidden = !row.dataset.search.includes(query);
        empty.hidden = !!list.querySelector("label:not([hidden])");
      };
    }
    const fetchModels = button("获取模型", async () => {
      const version = revision;
      const result = await call("discover", {...fields(), key: key.value});
      if (version !== revision) return;
      draft = result.draft; catalogReady = true;
      checks(result.models, old ? result.enabled : [presets[preset.value].default_model]);
      save.disabled = false; status.textContent = "请选择模型后保存。";
    }, status, () => addressReady);
    const save = button("保存", async () => {
      if (!catalogReady) throw Error("请先获取当前连接的模型");
      await call("save", {id: old?.id, version: old?.version, draft,
        enabled: [...models.querySelectorAll("input:checked")].map(i => i.value)});
      key.value = "";
      await list();
    }, status, () => catalogReady);
    function invalidate() {
      revision++;
      catalogReady = false; draft = null; models.replaceChildren(); save.disabled = true;
      status.textContent = "";
    }
    async function addresses(changed) {
      if (changed) invalidate();
      const version = ++addressRevision;
      addressReady = false;
      fetchModels.disabled = true;
      preview.textContent = "";
      try {
        const resolved = await call("endpoints", fields());
        if (version !== addressRevision) return;
        addressReady = true;
        preview.textContent = "获取目录 " + resolved.directory_url + "\n调用模型 " + resolved.url;
        fetchModels.disabled = false;
      } catch (err) {
        if (version === addressRevision) preview.textContent = err.message;
      }
    }
    preset.onchange = () => {
      options(); base.value = presets[preset.value].bases[protocol.value]; directory.value = ""; name.value = presets[preset.value].name;
      key.value = ""; addresses(true);
    };
    protocol.onchange = () => {
      const defaults = Object.values(presets[preset.value].bases);
      if (defaults.includes(base.value)) base.value = presets[preset.value].bases[protocol.value];
      addresses(true);
    };
    base.oninput = () => { key.value = ""; addresses(true); };
    directory.oninput = () => addresses(true);
    name.oninput = key.oninput = invalidate;
    const advanced = E("details");
    advanced.append(E("summary", "", "自定义模型目录路径"), field("同源目录路径", directory));
    page.replaceChildren(field("服务类型", preset), field("显示名称", name), field("接口格式", protocol),
      field("基础地址", base), advanced, preview, field("API Key", key), fetchModels, models, save,
      button("返回服务列表", list, status));
    if (old) checks(old.models, old.enabled);
    save.disabled = !catalogReady;
    addresses(false);
  }
  try { await list(); } catch (err) { status.textContent = err.message; }
}
