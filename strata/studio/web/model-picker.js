import { element as E } from "./research-report.js";
import { modelSearch, modelSettings, modelTitle } from "./model-settings.js";

export function modelPicker(home, api, dialog) {
  const root = E("details", "model-picker");
  const summary = E("summary");
  const filter = modelSearch("按服务、模型名称或 ID 筛选");
  const model = E("select"), effort = E("select");
  const modelLabel = E("label", "field", "回答模型");
  const effortLabel = E("label", "field", "思考等级");
  modelLabel.append(model);
  effortLabel.append(effort);
  const manage = E("button", "", "管理模型服务");
  manage.type = "button";
  const panel = E("div", "model-panel");
  panel.append(filter, modelLabel, effortLabel, manage);
  root.append(summary, panel);

  const storageKey = "strata.models." + home.repository_id;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(storageKey)) || {}; } catch {}
  saved.efforts ||= {};
  let connections = home.model_services || [];
  const choices = new Map();
  const current = () => saved.model || (home.configured ? "openai" : "local");
  const savePreference = () => { localStorage.setItem(storageKey, JSON.stringify(saved)); };

  function drawLevels() {
    const choice = choices.get(current());
    const info = choice?.info;
    const levels = info?.levels || [];
    const remembered = saved.efforts[current()];
    const selected = remembered === undefined ? (info?.default || "") : remembered;
    effort.replaceChildren();
    if (!info?.default) effort.add(new Option("服务默认", ""));
    for (const level of levels) effort.add(new Option(level === "none" ? "关闭思考" : level, level));
    const invalid = selected && !levels.includes(selected);
    if (invalid) effort.add(new Option("原等级已不可用，请重新选择", "unavailable"));
    effort.value = invalid ? "unavailable" : selected;
    effortLabel.hidden = !info;
    effort.disabled = !levels.length && !invalid;
    summary.textContent = "模型 · " + (choice?.label || "原模型已不可用，请重新选择") + (info ? " · " + (effort.selectedOptions[0]?.text || "服务默认") : "");
  }
  function draw() {
    const query = filter.value.trim().toLowerCase();
    choices.clear();
    model.replaceChildren();
    function option(parent, value, label, details) {
      choices.set(value, {label, ...details});
      if (label.toLowerCase().includes(query)) parent.append(new Option(label, value));
    }
    option(model, "local", "本地检索");
    if (home.configured) option(model, "openai", "ChatGPT · " + home.model + " · " + home.effort + "（启动配置）");
    for (const c of connections) {
      const group = E("optgroup");
      group.label = c.name;
      for (const info of c.models) {
        const value = JSON.stringify([c.id, info.id]);
        option(group, value, c.name + " · " + modelTitle(info), {connection: c.id, version: c.version, info});
      }
      if (group.childElementCount) model.append(group);
    }
    model.disabled = !model.options.length;
    model.value = current();
    if (!model.value) {
      const prompt = model.disabled ? "没有匹配的模型" : query ? "请选择匹配的模型" : "原模型已不可用，请重新选择";
      const placeholder = new Option(prompt, "");
      placeholder.disabled = true;
      model.prepend(placeholder);
      model.value = "";
    }
    drawLevels();
  }
  filter.oninput = draw;
  root.ontoggle = () => {
    if (!root.open && filter.value) { filter.value = ""; draw(); }
  };
  model.onchange = () => {
    saved.model = model.value;
    savePreference();
    drawLevels();
  };
  effort.onchange = () => {
    saved.efforts[current()] = effort.value;
    savePreference();
    drawLevels();
  };
  manage.onclick = () => modelSettings(api, dialog, rows => {
    connections = rows.map(c => ({...c, models: c.models.filter(m => c.enabled.includes(m.id))}));
    draw();
  });
  draw();
  return {root, request() {
    const choice = choices.get(current());
    if (!choice || effort.value === "unavailable") throw Error("请重新选择可用的模型和思考等级");
    return choice.info ? {backend: "provider", connection_id: choice.connection, connection_version: choice.version, model: choice.info.id, effort: effort.value || null}
      : {backend: current()};
  }};
}
