"use strict";
const NAV = {
  research: ["◈", "研究台"],
  repositories: ["▱", "仓库管理"],
  workflow: ["⌘", "工作流"],
  knowledge: ["▤", "知识与记忆"],
  travel: ["⌖", "旅行规划"],
  town: ["▦", "赛博小镇"],
  labs: ["∿", "训练与评测"],
  protocol: ["⇄", "协议中心"],
};
const MODES = {
  react: "ReAct",
  simple: "直接回答",
  plan: "Plan-and-Solve",
  reflection: "Reflection",
  team: "多角色研究",
  workflow: "工作流",
  langgraph: "LangGraph 状态图",
  agentscope: "AgentScope 消息中心",
  camel: "CAMEL 角色扮演",
  autogen: "AutoGen 圆桌",
};
const STATUS = {
  queued: "已排队",
  running: "运行中",
  completed: "已完成",
  failed: "失败",
  cancelling: "正在取消",
  cancelled: "已取消",
  interrupted: "已中断",
};
const KIND = {
  research: "研究",
  travel: "行程",
  training: "训练",
  eval: "评测",
};
const TRAINING_STAGES = [
  ["initial", "训练前"],
  ["sft", "监督微调"],
  ["grpo", "GRPO"],
];
const OP = {
  plan: "任务规划",
  retrieve: "检索证据",
  write: "撰写报告",
  review: "核验证据",
  revise: "修订草稿",
  remember: "保存记忆",
};
const ACT = {
  "run.started": "启动调查",
  "run.resumed": "恢复尝试开始",
  "plan.created": "制定计划",
  "message.sent": "交接任务",
  "tool.call": "调用工具",
  "tool.result": "收到工具结果",
  "tool.error": "工具异常",
  "context.packed": "组装上下文",
  "model.request": "请求模型",
  "model.result": "收到模型回复",
  "draft.created": "形成草稿",
  "draft.revised": "完成修订",
  "review.completed": "完成审稿",
  "run.completed": "任务完成",
  "run.failed": "任务失败",
  "run.cancelled": "任务取消",
  "checkpoint.replay": "复用检查点",
  "mcp.initialize": "协商 MCP 协议",
  "train.metric": "记录训练指标",
  "eval.case": "运行测试样例",
  "node.started": "启动节点",
  "node.completed": "节点完成",
  "itinerary.created": "生成行程",
};
const REPLAY = {
  matching_checkpoints: "检查匹配的检查点",
  from_start: "从任务入口重新执行",
};
const $ = (id) => document.getElementById(id),
  view = $("view");
const scope = location.pathname.match(/^(\/w\/[0-9a-f]{32})\//)?.[1] || "";
const catalog = "/studio/api/repositories";
$("gitWorkbench").href = scope + "/git";
if (scope) $("studioHome").href = scope + "/studio";
let home,
  stream = null,
  epoch = 0,
  graph,
  selectedNPC = "lin",
  preferred = "openai",
  parentRun = null;
const E = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
};
const box = (cls, ...children) => {
  const e = E("div", cls);
  e.append(...children.filter((x) => x != null));
  return e;
};
const btn = (txt, fn, cls = "") => {
  const e = E("button", cls, txt);
  e.type = "button";
  e.onclick = async () => {
    e.disabled = true;
    try {
      await fn(e);
    } catch (err) {
      fail(err);
    } finally {
      e.disabled = false;
    }
  };
  return e;
};
const P = (txt) => E("p", "help", txt);
const badge = (s, cls = "") => E("span", "tag " + cls, s);
const heading = (title, sub, tail) =>
  box("pagehead", box("", E("h1", "", title), P(sub)), tail);
const card = (title, ...children) =>
  box("card", E("h2", "", title), ...children);
const select = (map, val) => {
  const e = E("select");
  for (const [k, v] of Object.entries(map)) e.add(new Option(v, k));
  e.value = val;
  return e;
};
const input = (value = "", type = "text") => {
  const e = E("input", "block");
  e.type = type;
  e.value = value;
  return e;
};
const area = (txt = "") => {
  const e = E("textarea");
  e.rows = 3;
  e.value = txt;
  return e;
};
const field = (title, ctrl) => {
  const el = E("label", "field");
  el.append(title, ctrl);
  return el;
};
const label = (title, ctrl) => {
  const el = E("label");
  el.append(title, ctrl);
  return el;
};
const backend = () => {
  const e = select(
    { openai: "OpenAI · Terra high", local: "本地策略" },
    preferred,
  );
  e.onchange = () => {
    preferred = e.value;
  };
  return e;
};
const jsonBox = (obj) => E("pre", "pre", JSON.stringify(obj, null, 2));
const fmt = (t) =>
  new Date(t).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
const truncate = (x, n = 120) =>
  String(x).length > n ? String(x).slice(0, n - 1) + "…" : String(x);
function fail(err) {
  $("error").hidden = false;
  $("error").textContent = err.message || String(err);
}
async function api(route, data, raw = false) {
  const path = raw ? route : scope + "/studio/api/" + route;
  const res = await fetch(
    path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        },
  );
  let body;
  try {
    body = await res.json();
  } catch {
    throw Error("服务响应无效 · " + res.status);
  }
  if (!res.ok) throw Error(body.error || "请求失败");
  $("error").hidden = true;
  return body;
}
function dialog(title, ...items) {
  $("detailTitle").textContent = title;
  $("detailBody").replaceChildren(...items);
  if (!$("details").open) $("details").showModal();
}
$("close").onclick = () => $("details").close();
const go = (route) => {
  if (location.hash.slice(1) === route) render();
  else location.hash = route;
};
async function submit(data) {
  const row = await api("runs", data);
  go("run/" + row.id);
}
function recentTable(rows) {
  const t = box("table");
  if (!rows.length)
    t.append(
      E(
        "div",
        "empty",
        "还没有运行记录。提交一个问题后，结果和过程会保存在这里。",
      ),
    );
  for (const r of rows)
    t.append(
      btnRow(
        r.request.question || KIND[r.kind],
        KIND[r.kind] + " · " + fmt(r.created),
        () => go("run/" + r.id),
        badge(STATUS[r.status], r.status === "failed" ? "warm" : ""),
      ),
    );
  return t;
}
function btnRow(title, sub, fn, tag) {
  const e = btn("", fn, "item");
  e.append(
    box("copy", E("b", "", title), E("small", "", sub)),
    tag || "",
    E("span", "arrow", "↗"),
  );
  return e;
}
function sourceRow(s) {
  return btnRow(s.title, s.source, () => {
    const footer = box("chips", P(s.source));
    let href = null;
    if (/^https?:\/\//.test(s.source)) href = s.source;
    const git = /^git:([a-f0-9]{40,64})(?::(.+?)#(L\d+-L\d+))?$/.exec(s.source);
    if (git && home.repository_url) {
      const prefix = home.repository_url + (home.repository_provider === "gitlab" ? "/-" : "");
      const lines = home.repository_provider === "gitlab" ? git[3]?.replace("-L", "-") : git[3];
      href = git[2]
        ? prefix + "/blob/" + git[1] + "/" +
          git[2].split("/").map(encodeURIComponent).join("/") + "#" + lines
        : prefix + "/commit/" + git[1];
    }
    if (/^run:[a-f0-9]{32}$/.test(s.source))
      href = scope + "/git?run=" + s.source.slice(4);
    if (href) {
      const a = E("a", "link", "打开原始来源 ↗");
      a.href = href;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      footer.append(a);
    }
    dialog(s.title, E("div", "chip", s.id), E("p", "result", s.body), footer);
  });
}
async function repositories(token) {
  const provider = select({ github: "GitHub 公开仓库", gitlab: "GitLab" }, "github");
  const url = input("", "url");
  url.placeholder = "https://github.com/org/project";
  const pat = input("", "password");
  pat.autocomplete = "new-password";
  const confirm = input("", "checkbox");
  const patField = field("GitLab PAT（read_repository）", pat);
  const httpField = label("确认向 HTTP GitLab 以明文传输 PAT", confirm);
  const list = box("repo-list");
  const branchChoices = new Map();

  function updateFields() {
    const gitlab = provider.value === "gitlab";
    patField.hidden = !gitlab;
    httpField.hidden = !gitlab || !/^http:\/\//i.test(url.value.trim());
    url.placeholder = gitlab
      ? "https://gitlab.example/group/project"
      : "https://github.com/org/project";
    if (httpField.hidden) confirm.checked = false;
  }
  provider.onchange = updateFields;
  url.oninput = updateFields;
  updateFields();

  const add = btn("添加仓库", async () => {
    const data = { provider: provider.value, url: url.value.trim() };
    if (provider.value === "gitlab") {
      data.pat = pat.value;
      data.allow_http = confirm.checked;
    }
    pat.value = "";
    await api(catalog, data, true);
    url.value = "";
    updateFields();
    await refresh();
  }, "primary");

  function entryCard(entry) {
    const radio = input("", "radio");
    radio.name = "active-repository";
    radio.checked = entry.id === home.repository_id;
    radio.disabled = !entry.active;
    radio.onchange = () => location.assign("/w/" + entry.id + "/studio");
    const name = E("label", "repo-name");
    name.append(radio, E("h2", "", entry.name));
    const result = box("card repo-entry", name);
    if (entry.url) result.append(P(entry.url));
    const active = entry.active;
    if (active) {
      result.append(
        E("p", "repo-ref", "分支 " + (active.branch ?? "未知") + " · " + active.head),
        E("p", "repo-path", active.checkout_path),
      );
    }
    if (entry.provider === "local") {
      result.append(P("启动仓库"));
      return result;
    }
    if (entry.has_pat) result.append(P("已保存 GitLab PAT"));
    const job = entry.operation;
    const running = job?.status === "running";
    const status = E("p", "repo-status", job
      ? (running ? "正在拉取" : job.status === "completed" ? "拉取完成" : "拉取失败") +
        " · " + job.branch + (job.error ? " · " + job.error : "")
      : "尚未拉取");
    status.setAttribute("role", "status");
    result.append(status);
    const endpoint = catalog + "/" + entry.id;
    const browse = btn("读取分支", async () => {
      const { branches } = await api(endpoint + "/branches", undefined, true);
      branchChoices.set(entry.id, {
        branches,
        selected: branches.includes(active?.branch) ? active.branch : branches[0],
      });
      result.replaceWith(entryCard(entry));
    });
    browse.disabled = running;
    const actions = box("actions", browse);
    if (entry.provider === "gitlab") {
      const replace = btn("替换 PAT", () => {
        const next = input("", "password");
        next.autocomplete = "new-password";
        dialog("替换 " + entry.name + " 的 PAT", field("新 GitLab PAT", next),
          btn("保存 PAT", async () => {
            const data = { pat: next.value };
            next.value = "";
            await api(endpoint + "/pat", data, true);
            $("details").close();
            await refresh();
          }, "primary"));
      });
      replace.disabled = running;
      actions.append(replace);
    }
    result.append(actions);
    const choices = branchChoices.get(entry.id);
    if (choices?.branches.length) {
      const branch = select(Object.fromEntries(choices.branches.map(name => [name, name])), choices.selected);
      branch.onchange = () => choices.selected = branch.value;
      const pull = btn(active ? "拉取并更新" : "拉取代码", async () => {
        await api(endpoint + "/checkout", { branch: branch.value }, true);
        await refresh();
      }, "primary");
      branch.disabled = pull.disabled = running;
      result.append(box("actions", field("Git 分支", branch), pull));
    } else if (choices) result.append(P("远端没有可选分支。"));
    return result;
  }
  let timer;
  async function refresh() {
    clearTimeout(timer);
    const entries = await api(catalog, undefined, true);
    if (epoch !== token) return;
    list.replaceChildren(...entries.map(entryCard));
    if (entries.some(e => e.operation?.status === "running"))
      timer = setTimeout(() => {
        if (epoch === token) refresh().catch(fail);
      }, 750);
  }
  view.append(
    heading("仓库管理", "选择仓库进入工作区，选择分支后拉取代码。"),
    box("grid two repo-layout", list,
      card("添加远程仓库",
        field("托管平台", provider), field("仓库地址", url),
        patField, httpField, box("actions", add))),
  );
  await refresh();
}
function section(t, tail) {
  return box("sectionhead", E("h2", "", t), tail);
}
function stat(labelText, num, desc) {
  return box(
    "card stat",
    E("span", "typeword", labelText),
    E("strong", "", num),
    E("span", "muted small", desc),
  );
}
function topology(c, mode) {
  const rect = c.getBoundingClientRect(),
    w = rect.width,
    h = rect.height;
  if (!w) return;
  const ratio = devicePixelRatio || 1;
  c.width = w * ratio;
  c.height = h * ratio;
  const g = c.getContext("2d");
  g.scale(ratio, ratio);
  const sequences = {
    simple: ["问题", "检索", "写作"],
    plan: ["规划", "子任务", "汇总"],
    reflection: ["草稿", "审稿", "修订"],
    langgraph: ["检索", "草稿", "条件边", "报告"],
    autogen: ["Scout", "Writer", "Reviewer", "Editor"],
    agentscope: ["规划", "消息中心", "审稿", "修订"],
    camel: ["导演", "作者", "反馈", "修订"],
    workflow: ["输入", "检索", "审稿", "输出"],
  };
  let spots, edges;
  if (mode === "team") {
    spots = [
      [0.08, 0.5, "规划"],
      [0.37, 0.23, "研究 A"],
      [0.37, 0.75, "研究 B"],
      [0.67, 0.5, "审稿"],
      [0.92, 0.5, "报告"],
    ];
    edges = [
      [0, 1],
      [0, 2],
      [1, 3],
      [2, 3],
      [3, 4],
    ];
  } else if (mode === "react") {
    spots = [
      [0.08, 0.5, "问题"],
      [0.37, 0.31, "决策"],
      [0.58, 0.73, "工具"],
      [0.92, 0.48, "报告"],
    ];
    edges = [
      [0, 1],
      [1, 2],
      [2, 1],
      [1, 3],
    ];
  } else {
    const names = sequences[mode] || sequences.simple;
    spots = names.map((name, i) => [
      0.09 + (0.82 * i) / (names.length - 1),
      i % 2 ? 0.59 : 0.38,
      name,
    ]);
    edges = names.slice(1).map((_, i) => [i, i + 1]);
  }
  g.strokeStyle = "#526d5c";
  g.lineWidth = 0.7;
  for (let x = 0; x < w; x += 14)
    for (let y = 0; y < h; y += 14) {
      g.beginPath();
      g.arc(x, y, 0.6, 0, 6.3);
      g.stroke();
    }
  for (const [a, b] of edges) {
    const [x, y] = spots[a],
      [xx, yy] = spots[b];
    g.beginPath();
    g.moveTo(x * w, y * h);
    g.bezierCurveTo(
      (x + 0.13) * w,
      y * h,
      (xx - 0.13) * w,
      yy * h,
      xx * w,
      yy * h,
    );
    g.strokeStyle = "#9bbb8c";
    g.lineWidth = 1.4;
    g.stroke();
  }
  for (const [i, [x, y, s]] of spots.entries()) {
    g.fillStyle = i === 0 || i === spots.length - 1 ? "#d1edab" : "#d9ccef";
    g.beginPath();
    g.arc(x * w, y * h, 6.5, 0, 6.3);
    g.fill();
    g.strokeStyle = "#728a76";
    g.beginPath();
    g.arc(x * w, y * h, 10.3, 0, 6.3);
    g.stroke();
    g.fillStyle = "#dfecda";
    g.font = "11px sans-serif";
    g.textAlign = "center";
    g.fillText(s, x * w, y * h + 25);
  }
}
function research() {
  const q = area(),
    mode = select(
      Object.fromEntries(home.modes.map((k) => [k, MODES[k]])),
      "react",
    ),
    provider = backend(),
    web = input("", "checkbox");
  q.id = "question";
  q.placeholder = "输入想调查的问题，例如：这个仓库如何保证调查可恢复？";
  mode.id = "mode";
  const c = E("canvas");
  const schematic = box(
    "card topo",
    E("div", "small", "运行拓扑"),
    E("h2", "", "ReAct"),
    c,
    box(
      "row",
      E("span", "", "决策 → 观察 → 复核"),
      E("span", "", "工具可追溯"),
    ),
  );
  mode.onchange = () => {
    schematic.querySelector("h2").textContent = MODES[mode.value];
    topology(c, mode.value);
  };
  const samples = box(
    "samples",
    ...[
      "这个仓库如何做断点恢复？",
      "比较 ReAct、计划执行与反思",
      "用提交历史核对项目的演进",
    ].map((s) =>
      btn(s, () => {
        q.value = s;
        q.focus();
      }),
    ),
  );
  const start = btn(
    "开始研究 →",
    () => {
      if (!q.value.trim()) throw Error("请输入问题");
      return submit({
        question: q.value,
        mode: mode.value,
        backend: provider.value,
        web: web.checked,
        parent: parentRun || undefined,
        graph:
          mode.value === "workflow" ? graph || home.default_graph : undefined,
      });
    },
    "primary",
  );
  start.id = "startResearch";
  const composer = box(
    "hero",
    E("h2", "", parentRun ? "基于上次结论继续提问" : "发起一项研究"),
    q,
    box(
      "options",
      label("策略 ", mode),
      label("引擎 ", provider),
      label("检索学术来源 ", web),
    ),
    box("row", E("span", "mist", "每次运行独立保存"), start),
    samples,
  );
  view.append(
    heading("研究台", "提交问题，查看智能体如何选择工具、交换证据和形成结论。"),
    box("grid two", composer, schematic),
    section("工作区概况"),
    box(
      "grid three",
      stat(
        "已索引资料",
        home.index.chunks,
        "来自 " + home.index.files + " 个已提交文件",
      ),
      stat(
        "运行记录",
        home.runs.length,
        home.runs.filter((x) => x.status === "completed").length + " 项已完成",
      ),
      stat("长期记忆", home.memory_count, "情景、语义与程序记忆"),
    ),
    section("最近运行", E("span", "mist", home.repo)),
    recentTable(home.runs.slice(0, 10)),
  );
  requestAnimationFrame(() => topology(c, mode.value));
}
function renderTrace(root, events) {
  root.replaceChildren();
  for (const e of [...events].reverse()) {
    const d = E("details"),
      s = E("summary");
    s.append(E("b", "", e.role + " · "), ACT[e.action] || e.action);
    if (e.action === "run.resumed" && REPLAY[e.data.replay])
      s.append(" · " + REPLAY[e.data.replay]);
    d.append(
      s,
      E("span", "code", "#" + e.seq + " " + fmt(e.at) + " · " + e.action),
      jsonBox(e.data),
    );
    root.append(d);
  }
}
function trainingCases(result) {
  const cases = new Map();
  const stages = TRAINING_STAGES.map(([key, name]) => {
    const rows = result[key]?.cases ?? [];
    const byCase = new Map();
    for (const row of rows) {
      const id = JSON.stringify([row.prompt, row.expected]);
      cases.set(id, row);
      byCase.set(id, row);
    }
    return { name, byCase };
  });
  if (!cases.size) {
    dialog("留出集逐题对照", P("此运行未保存逐题结果。"));
    return;
  }
  const chooser = E("select"),
    selection = box("");
  for (const [id, row] of cases) chooser.add(new Option(row.prompt, id));
  const show = () => {
    const id = chooser.value,
      sample = cases.get(id);
    selection.replaceChildren(
      P("提示词 " + sample.prompt),
      P("期望动作 " + sample.expected.join(" → ")),
      box(
        "training-case-stages",
        ...stages.map(({ name, byCase }) => {
          const item = E("article"),
            row = byCase.get(id);
          item.append(E("h3", "", name));
          if (row) {
            item.append(
              P("实际动作 " + row.actions.join(" → ")),
              P("奖励 " + row.reward),
              badge(row.pass ? "通过" : "未通过", row.pass ? "" : "warm"),
            );
          } else item.append(P("未保存此题结果"));
          return item;
        }),
      ),
    );
  };
  chooser.onchange = show;
  show();
  const items = [field("选择留出样例", chooser), selection];
  const finalCases = result.grpo?.cases ?? [];
  if (finalCases.length) {
    const raw = E("details", "training-case-raw");
    raw.append(E("summary", "", "查看 GRPO 全部逐题数据"), jsonBox(finalCases));
    items.push(raw);
  }
  dialog("留出集逐题对照", ...items);
}
function renderOutcome(row, root) {
  const r = row.result;
  root.replaceChildren();
  if (!r) {
    root.append(P(row.error || "任务执行后，结果将出现在这里。"));
    return;
  }
  if (row.kind === "research") {
    root.append(E("div", "result", r.answer));
    if (r.limitations?.length)
      root.append(E("p", "notice", r.limitations.join(" · ")));
    root.append(section("引用来源"), ...r.sources.map(sourceRow));
  } else if (row.kind === "travel") {
    root.append(
      box(
        "row",
        E("h2", "", r.city + " · " + r.days.length + " 日"),
        badge(r.source_mode === "live" ? "实时来源" : "离线情景", "lav"),
      ),
      P("预算 ¥" + r.budget + "　已知费用估算 ¥" + r.known_estimate),
    );
    for (const d of r.days)
      root.append(
        E("h3", "", d.date + " · " + d.straight_km + " km"),
        P(d.stops.map((s) => s.name).join(" → ") || "未安排"),
        ...d.stops.map((s) =>
          btnRow(
            s.name,
            s.lat +
              ", " +
              s.lon +
              " · " +
              (s.fee === null ? "价格待核实" : "¥" + s.fee),
            () => dialog(s.name, jsonBox(s)),
          ),
        ),
      );
    root.append(
      btn("天气与住宿来源", () =>
        dialog("行程数据", jsonBox(r.weather), jsonBox(r.hotel)),
      ),
      P([r.brief || "", ...r.notes].join(" ")),
    );
  } else if (row.kind === "training") {
    root.append(E("h3", "", "留出集任务成功率"));
    for (const [k, name] of TRAINING_STAGES) {
      const success = r[k]?.success;
      if (success === undefined) {
        root.append(P(name + " 未保存成功率"));
        continue;
      }
      const m = E("meter");
      m.min = 0;
      m.max = 1;
      m.value = success;
      root.append(
        box("metricbar", name + " " + (m.value * 100).toFixed(1) + "%", m),
      );
    }
    root.append(
      P(
        r.parameters +
          " 参数 · " +
          r.train_size +
          " 训练样例 · " +
          r.test_size +
          " 留出样例",
      ),
      btn("查看逐题轨迹与奖励", () => trainingCases(r)),
    );
    const prompt = input("please inspect commit then act");
    root.append(
      section("加载检查点预测"),
      box(
        "formline",
        prompt,
        btn("预测动作", async () => {
          const p = await api("runs/" + row.id + "/predict", {
            text: prompt.value,
          });
          const heat = E("canvas", "attention"),
            g = heat.getContext("2d"),
            n = p.tokens.length;
          const cell = 38,
            margin = 85;
          heat.width = margin + n * cell + 6;
          heat.height = 52 + n * cell;
          g.font = "11px monospace";
          g.textBaseline = "middle";
          g.textAlign = "right";
          for (let i = 0; i < n; i++) {
            g.fillStyle = "#263d32";
            g.fillText(p.tokens[i], margin - 6, 40 + (i + 0.5) * cell);
            g.save();
            g.translate(margin + (i + 0.5) * cell, 34);
            g.rotate(-0.6);
            g.textAlign = "left";
            g.fillText(p.tokens[i], 0, 0);
            g.restore();
            for (let j = 0; j < n; j++) {
              const w = p.attention[i][j];
              g.fillStyle = "rgba(49,109,76," + (0.04 + 0.95 * w) + ")";
              g.fillRect(margin + j * cell, 40 + i * cell, cell - 1, cell - 1);
            }
          }
          dialog(
            "检查点预测",
            E("h3", "", p.actions.join(" → ")),
            P(
              "第一层注意力权重，四个头取均值。每一行只可见当前及之前的 token。",
            ),
            heat,
            btn("查看数值", () => dialog("注意力矩阵", jsonBox(p))),
          );
        }),
      ),
    );
  } else {
    root.append(
      E("h2", "", r.passed + " / " + r.total + " 通过"),
      P(
        r.benchmark +
          (r.p95_ms !== undefined ? " · P95 " + r.p95_ms + " ms" : ""),
      ),
      ...r.cases.map((c) =>
        btnRow(
          c.name,
          c.suite + (c.ms !== undefined ? " · " + c.ms + " ms" : ""),
          () => dialog(c.name, jsonBox(c)),
          badge(c.pass ? "通过" : "失败", c.pass ? "" : "warm"),
        ),
      ),
    );
  }
}
async function runView(id, token) {
  let row = await api("runs/" + id);
  if (epoch !== token) return;
  const events = await api("runs/" + id + "/events");
  if (epoch !== token) return;
  const status = badge(STATUS[row.status]),
    trace = box("trace"),
    out = box(""),
    controls = box("actions");
  const reg = () => {
    controls.replaceChildren(
      btn("返回研究台", () => {
        parentRun = null;
        go("research");
      }),
    );
    if (["failed", "cancelled", "interrupted"].includes(row.status))
      controls.append(
        btn(
          "恢复运行",
          async () => {
            await api("runs/" + id + "/resume", {});
            render();
          },
          "primary",
        ),
      );
    if (["queued", "running"].includes(row.status))
      controls.append(
        btn("取消任务", async () => {
          await api("runs/" + id + "/cancel", {});
        }),
      );
    if (row.status === "completed") {
      const a = E("a", "link", "导出报告 ↓");
      a.href = scope + "/studio/api/runs/" + id + "/export";
      a.download = "";
      controls.append(a);
      if (row.kind === "research")
        controls.append(
          btn(
            "继续追问",
            () => {
              parentRun = id;
              go("research");
            },
            "primary",
          ),
        );
    }
  };
  reg();
  view.append(
    heading(KIND[row.kind] + "运行", row.request.question, status),
    P("分支 " + (row.request.branch ?? "未知") + " · 固定 HEAD " + row.request.head),
    controls,
    section("运行详情", E("span", "folio", id.slice(0, 9))),
    box("grid two", card("结果", out), card("执行轨迹", trace)),
  );
  renderOutcome(row, out);
  renderTrace(trace, events);
  if (["queued", "running", "cancelling"].includes(row.status)) {
    stream = new EventSource(
      scope + "/studio/api/runs/" + id + "/stream?after=" + (events.at(-1)?.seq || 0),
    );
    stream.addEventListener("trace", (e) => {
      if (epoch === token) {
        const event = JSON.parse(e.data);
        if (event.action === "run.resumed" && row.status === "queued")
          status.textContent = STATUS.running;
        events.push(event);
        renderTrace(trace, events);
      }
    });
    stream.addEventListener("done", async () => {
      if (epoch !== token) return;
      stream.close();
      row = await api("runs/" + id);
      if (epoch !== token) return;
      status.textContent = STATUS[row.status];
      reg();
      renderOutcome(row, out);
    });
  }
}
async function knowledge(token) {
  const tabs = box("tabs"),
    body = box("panelstack");
  view.append(
    heading(
      "知识与记忆",
      "检索已提交的仓库快照，检查资料出处，并管理跨任务记忆。",
    ),
    tabs,
    section("工作区资料"),
    body,
  );
  const search = async () => {
    const query = input("ReAct"),
      hits = box("table");
    body.replaceChildren(
      card(
        "混合检索",
        box("formline", query, btn("检索", find, "primary")),
        P(home.retrieval),
      ),
      hits,
    );
    let searchVersion = 0;
    async function find() {
      const version = ++searchVersion;
      const rows = await api("search?q=" + encodeURIComponent(query.value));
      if (version !== searchVersion) return;
      hits.replaceChildren(...rows.map(sourceRow));
      if (!rows.length) hits.append(P("没有匹配资料。"));
    }
    await find();
  };
  const add = () => {
    const t = input(),
      b = area();
    body.replaceChildren(
      card(
        "添加文本资料",
        field("标题", t),
        field("正文", b),
        btn(
          "切分并索引",
          async () => {
            await api("documents", { title: t.value, body: b.value });
            await search();
          },
          "primary",
        ),
      ),
    );
  };
  const memory = async () => {
    const rows = await api("memories"),
      b = area(),
      kind = select(
        { semantic: "语义事实", procedural: "程序方法", episodic: "情景记录" },
        "semantic",
      );
    body.replaceChildren(
      card(
        "保存长期记忆",
        field("类型", kind),
        field("内容", b),
        btn(
          "保存记忆",
          async () => {
            await api("memories", { body: b.value, kind: kind.value });
            await memory();
          },
          "primary",
        ),
      ),
      recentMem(rows),
    );
  };
  function recentMem(rows) {
    return box(
      "table",
      ...rows.map((r) =>
        btnRow(truncate(r.body), r.kind + " · " + fmt(r.at), () =>
          dialog("记忆", E("p", "result", r.body), P(r.origin)),
        ),
      ),
    );
  }
  tabs.append(
    btn("检索资料", search),
    btn("导入文本", add),
    btn("长期记忆", memory),
    btn("重新索引 HEAD", async () =>
      dialog("仓库索引", jsonBox(await api("reindex", {}))),
    ),
  );
  if (epoch === token) await search();
}
function workflow() {
  graph ||= structuredClone(home.default_graph);
  const board = box(""),
    editor = box(""),
    title = input(graph.name),
    q = area("这个仓库怎样保证报告可复核？"),
    provider = backend();
  function redraw() {
    board.replaceChildren(
      ...graph.nodes.map((n) => {
        const deps = graph.edges.filter((e) => e[1] === n.id).map((e) => e[0]);
        return box(
          "graphnode",
          badge(OP[n.op], "lav"),
          E("b", "", n.id),
          E("span", "", deps.length ? "← " + deps.join(", ") : "输入"),
          btn("移除", () => {
            graph.nodes = graph.nodes.filter((x) => x.id !== n.id);
            graph.edges = graph.edges.filter((e) => !e.includes(n.id));
            redraw();
          }),
        );
      }),
    );
    const nid = input(""),
      op = select(OP, "retrieve"),
      ids = Object.fromEntries(graph.nodes.map((n) => [n.id, n.id]));
    const from = select(ids, graph.nodes[0]?.id),
      to = select(ids, graph.nodes.at(-1)?.id);
    editor.replaceChildren(
      field("新节点 ID", nid),
      box(
        "formline",
        op,
        btn("增加节点", () => {
          if (
            !nid.value.trim() ||
            graph.nodes.some((n) => n.id === nid.value.trim())
          )
            throw Error("节点 ID 需要唯一");
          graph.nodes.push({ id: nid.value.trim(), op: op.value });
          redraw();
        }),
      ),
      section("依赖边"),
      box(
        "chips",
        ...graph.edges.map(([a, b]) =>
          btn(
            a + " → " + b + " ×",
            () => {
              graph.edges = graph.edges.filter(
                (e) => !(e[0] === a && e[1] === b),
              );
              redraw();
            },
            "edge",
          ),
        ),
      ),
      box(
        "options",
        from,
        "→",
        to,
        btn("连接", () => {
          graph.edges.push([from.value, to.value]);
          redraw();
        }),
      ),
    );
  }
  view.append(
    heading("工作流", "编辑有向图，连接检索、写作与审稿节点；保存时验证依赖。"),
    box(
      "grid equal",
      card("流程定义", field("名称", title), board, editor),
      card(
        "执行与复用",
        field("调查问题", q),
        field("引擎", provider),
        box(
          "actions",
          btn("保存图", async () => {
            graph.name = title.value;
            await api("graphs", graph);
            dialog("已保存", P(graph.name));
          }),
          btn(
            "运行工作流",
            () =>
              submit({
                question: q.value,
                kind: "research",
                mode: "workflow",
                backend: provider.value,
                graph,
              }),
            "primary",
          ),
        ),
        section("已保存流程"),
        btn("加载已保存的图", async () => {
          const rows = await api("graphs");
          dialog(
            "流程库",
            ...(rows.length
              ? rows.map((r) =>
                  btnRow(r.id, r.updated, () => {
                    graph = structuredClone(r.value);
                    $("details").close();
                    render();
                  }),
                )
              : [P("暂无已保存的图。")]),
          );
        }),
        btn("导入 / 导出 JSON", () => {
          const raw = area(JSON.stringify(graph, null, 2));
          raw.rows = 14;
          dialog(
            "工作流 JSON",
            raw,
            btn("载入此定义", () => {
              const val = JSON.parse(raw.value);
              if (!Array.isArray(val.nodes) || !Array.isArray(val.edges))
                throw Error("图需包含 nodes 与 edges");
              graph = val;
              $("details").close();
              render();
            }),
          );
        }),
      ),
    ),
  );
  redraw();
}
function travel() {
  const city = input("成都"),
    days = input("2", "number"),
    money = input("900", "number"),
    start = input(new Date().toLocaleDateString("en-CA"), "date"),
    provider = backend();
  Object.assign(days, { min: 1, max: 5, step: 1, required: true });
  Object.assign(money, { min: 1, max: 100000, step: 1, required: true });
  const source = select(
    { fixture: "离线情景 · 成都 / 杭州", live: "实时地理、天气与住宿" },
    "fixture",
  );
  const form = card(
    "行程约束",
    field("目的地", city),
    box("grid equal", field("出发日期", start), field("天数（1–5）", days)),
    field("预计总预算（1–100000 元）", money),
    field("地点来源", source),
    field("行程说明引擎", provider),
    box(
      "actions",
      btn(
        "规划行程 →",
        () => {
          if (!days.reportValidity() || !money.reportValidity()) return;
          return submit({
            kind: "travel",
            city: city.value,
            question: city.value + "旅行计划",
            days: days.valueAsNumber,
            money: money.valueAsNumber,
            start: start.value,
            backend: provider.value,
            live_data: source.value === "live",
          });
        },
        "primary",
      ),
    ),
  );
  view.append(
    heading(
      "旅行规划",
      "三位研究员共享一次 MCP 连接，查询地点、天气和住宿，再按距离与预算编排。",
    ),
    box(
      "grid equal",
      form,
      card(
        "规划过程",
        E("h3", "", "地点与地理坐标"),
        P("按每日地点上限，从当前坐标选择可负担的近邻候选。"),
        E("h3", "", "天气与住宿"),
        P(
          "实时模式向开放地理、气象与地图服务请求资料，缺失报价会体现在费用说明中。",
        ),
        E("h3", "", "来源与估算"),
        P(
          "离线情景使用随项目提供的本地样例。结果列出每个地点的来源、坐标与费用依据。",
        ),
      ),
    ),
    section("最近行程"),
    recentTable(home.runs.filter((r) => r.kind === "travel").slice(0, 5)),
  );
}
function townMap(c, w) {
  const ctx = c.getContext("2d"),
    W = 720,
    H = 420;
  c.width = W;
  c.height = H;
  ctx.fillStyle = "#e7ecd8";
  ctx.fillRect(0, 0, W, H);
  const x = (i) => 62 + i * 92,
    y = (i) => 48 + i * 63;
  ctx.strokeStyle = "#fdf8e9";
  ctx.lineWidth = 18;
  for (let i = 0; i < 7; i++) {
    ctx.beginPath();
    ctx.moveTo(x(i), 5);
    ctx.lineTo(x(i), H);
    ctx.stroke();
  }
  for (let i = 0; i < 6; i++) {
    ctx.beginPath();
    ctx.moveTo(0, y(i));
    ctx.lineTo(W, y(i));
    ctx.stroke();
  }
  ctx.font = "15px sans-serif";
  ctx.textAlign = "center";
  for (const [s, a, b] of [
    ["档案馆", 1, 1],
    ["温室", 5, 2],
    ["码头", 3, 4],
    ["集市", 4, 1],
    ["钟楼", 2, 3],
  ]) {
    ctx.fillStyle = "#b5cbb2";
    ctx.fillRect(x(a) - 29, y(b) - 21, 58, 35);
    ctx.fillStyle = "#40584e";
    ctx.fillText(s, x(a), y(b) + 35);
  }
  for (const [i, [id, npc]] of Object.entries(w.residents).entries()) {
    const xx = x(npc.x) + (i - 1) * 10,
      yy = y(npc.y) - 7;
    ctx.beginPath();
    ctx.arc(xx, yy, 13, 0, 7);
    ctx.fillStyle = ["#57538b", "#c2774c", "#497869"][i];
    ctx.fill();
    ctx.fillStyle = "white";
    ctx.font = "600 13px sans-serif";
    ctx.fillText(npc.name[0], xx, yy + 5);
    if (id === selectedNPC) {
      ctx.strokeStyle = "#263d32";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(xx, yy, 17, 0, 7);
      ctx.stroke();
    }
  }
}
async function town(token) {
  const w = await api("town");
  if (epoch !== token) return;
  const c = E("canvas", "scene");
  c.setAttribute("aria-label", "小镇地图与居民位置");
  const chooser = select(
      Object.fromEntries(
        Object.entries(w.residents).map(([k, v]) => [
          k,
          v.name + " · " + v.role,
        ]),
      ),
      selectedNPC,
    ),
    msg = area(),
    provider = backend();
  msg.placeholder = "与居民聊聊，下一次见面时可以问起这段记忆。";
  chooser.onchange = () => {
    selectedNPC = chooser.value;
    render();
  };
  const resident = w.residents[selectedNPC],
    log = box(
      "table",
      ...w.log
        .slice(-10)
        .reverse()
        .map((l) =>
          btnRow(
            truncate(l.text, 80),
            "时刻 " + l.tick + " · " + l.action,
            () => dialog("小镇事件", jsonBox(l)),
          ),
        ),
    );
  const next = btn(
    "推进一个时刻",
    async () => {
      await api("town/tick", {});
      render();
    },
    "primary",
  );
  next.id = "tickTown";
  view.append(
    heading(
      "赛博小镇",
      "观察居民的行动、相遇与跨会话记忆。",
      badge("时刻 " + w.tick),
    ),
    box(
      "grid two",
      box("mapcard", box("toolbar", E("h2", "", "小镇地图"), next), c),
      card(
        "居民对话",
        field("角色", chooser),
        P(
          resident.place +
            " · 好感度 " +
            resident.affinity +
            " · 交谈 " +
            resident.visits +
            " 次",
        ),
        field("对话模式", provider),
        field("消息", msg),
        btn(
          "发送",
          async () => {
            const value = await api("town/speak", {
              resident: selectedNPC,
              message: msg.value,
              backend: provider.value,
            });
            await render();
            dialog(
              resident.name,
              E("p", "result", value.text),
              P(
                "好感度 " +
                  value.affinity +
                  " · 召回 " +
                  value.recalled.length +
                  " 条记忆",
              ),
            );
          },
          "primary",
        ),
      ),
    ),
    section("最近的小镇事件"),
    w.log.length
      ? log
      : E("p", "notice", "推进时间或发送一条消息，观察世界发生的变化。"),
  );
  townMap(c, w);
}
function labs() {
  const provider = backend(),
    seed = input("17", "number");
  view.append(
    heading(
      "训练与评测",
      "对照留出集，观察真实策略参数更新，以及工具、检索和上下文的逐题结果。",
    ),
    box(
      "grid equal",
      card(
        "策略训练",
        badge("PyTorch · CPU", "lav"),
        P(
          "在两步工具环境中训练小型自回归 Transformer。先学习示范轨迹，再用组内相对奖励更新策略。",
        ),
        field("随机种子", seed),
        btn(
          "运行 SFT → GRPO",
          () =>
            submit({
              kind: "training",
              backend: "local",
              seed: Number(seed.value),
            }),
          "primary",
        ),
      ),
      card(
        "智能体评测",
        badge("Strata benchmark"),
        P("保留预期值、实际值与耗时。选择 OpenAI 时额外实测模型的工具选择。"),
        field("评测后端", provider),
        btn(
          "启动评测",
          () => submit({ kind: "eval", backend: provider.value }),
          "primary",
        ),
      ),
    ),
    section("对照验证"),
    benchmarks(),
    section("历史实验"),
    recentTable(home.runs.filter((r) => ["training", "eval"].includes(r.kind))),
  );
}
function benchmarks() {
  const reports = home.runs.filter(
      (r) => r.kind === "research" && r.status === "completed",
    ),
    opts = Object.fromEntries(
      reports.map((r) => [
        r.id,
        truncate(r.request.question, 40) + " · " + r.id.slice(0, 5),
      ]),
    );
  const a = select(opts, reports[0]?.id),
    b = select(opts, reports[1]?.id);
  return box(
    "grid equal",
    card(
      "外部基准",
      P(
        "BFCL 从固定版本的官方题库取三道工具调用题。GAIA 格式成绩使用你在本地提供的答案与预测。",
      ),
      btn("实测 BFCL 三题", () =>
        submit({
          kind: "eval",
          backend: "openai",
          profile: "bfcl",
          question: "BFCL v4 固定三题",
        }),
      ),
      btn("导入 GAIA 格式评分", () => {
        const t = area(),
          p = area();
        t.placeholder = "每行包含 task_id 与 Final answer";
        p.placeholder = "每行包含 task_id 与 model_answer";
        dialog(
          "本地答案评分",
          field("参考答案 JSONL", t),
          field("预测 JSONL", p),
          btn(
            "评分",
            async () =>
              dialog(
                "评分结果",
                jsonBox(
                  await api("gaia-grade", {
                    truth: t.value,
                    predictions: p.value,
                  }),
                ),
              ),
            "primary",
          ),
        );
      }),
    ),
    card(
      "双向盲评",
      P(
        "选择同一问题的两份报告。Terra high 交换顺序评分，意见不一致时标记为待定。",
      ),
      field("报告 A", a),
      field("报告 B", b),
      btn("开始盲评", async () =>
        dialog(
          "两次评审",
          jsonBox(await api("compare", { first: a.value, second: b.value })),
        ),
      ),
    ),
  );
}
function connectorLinks() {
  const a = E("a", "link", "下载 n8n 工作流");
  a.href = scope + "/integrations/n8n.json";
  a.download = "";
  const b = E("a", "link", "下载 OpenAPI 工具定义");
  b.href = scope + "/integrations/openapi.json";
  b.download = "";
  return card(
    "低代码连接",
    P(
      "n8n 可直接导入工作流。Dify 自定义工具和 Coze 插件可使用 OpenAPI 定义，运行端需能访问其中的服务地址。",
    ),
    box("actions", a, b),
  );
}
function protocol() {
  const log = box(
    "card",
    E("h2", "", "交互结果"),
    P("执行协议操作后可查看实际返回。"),
  );
  const show = (title, r) =>
    log.replaceChildren(E("h2", "", title), jsonBox(r));
  view.append(
    heading("协议中心", "查看服务声明，并与工作室的协议端点直接交互。"),
    box(
      "grid three",
      card(
        "MCP",
        badge("stdio"),
        P("通过官方客户端协商协议，列出工具、资源与提示，再读取 Git 提交。"),
        btn(
          "连接并调用",
          async () => {
            const pending = P("正在连接 MCP 并读取 Git 提交…");
            pending.setAttribute("role", "status");
            log.replaceChildren(E("h2", "", "MCP 会话"), pending);
            try {
              show("MCP 会话", await api("mcp-probe", {}));
            } catch (err) {
              const message = P(err.message || String(err));
              message.setAttribute("role", "alert");
              log.replaceChildren(E("h2", "", "MCP 探测失败"), message);
            }
          },
          "primary",
        ),
      ),
      card(
        "A2A",
        badge("v0.3 · JSON-RPC", "lav"),
        P("发现 Agent Card，发送任务，获取任务状态与产物。"),
        btn("查看 Agent Card", async () =>
          show(
            "Agent Card",
            await api(scope + "/.well-known/agent-card.json", undefined, true),
          ),
        ),
        btn("发送研究任务", async () =>
          show(
            "A2A 任务",
            await api(
              scope + "/a2a/research",
              {
                jsonrpc: "2.0",
                id: 1,
                method: "message/send",
                params: {
                  message: {
                    kind: "message",
                    role: "user",
                    messageId: crypto.randomUUID(),
                    parts: [{ kind: "text", text: "ReAct 工作原理" }],
                  },
                  configuration: { blocking: true },
                },
              },
              true,
            ),
          ),
        ),
      ),
      card(
        "ANP",
        badge("JSON-LD 发现"),
        P("从 well-known 目录发现本地智能体，读取能力描述及其交互接口。"),
        btn("发现服务", async () => {
          const items = await api(
            scope + "/.well-known/agent-descriptions",
            undefined,
            true,
          );
          const descriptions = await Promise.all(
            items.items.map((i) =>
              api(new URL(i["@id"]).pathname, undefined, true),
            ),
          );
          show("本地发现与接口", { directory: items, descriptions });
        }),
      ),
    ),
    section("协议响应"),
    log,
    section("连接与注册"),
    box(
      "grid equal",
      connectorLinks(),
      card(
        "登记智能体",
        btn("注册本地目录项", () => {
          const id = input(),
            name = input(),
            url = input();
          dialog(
            "服务注册",
            field("服务 ID", id),
            field("显示名称", name),
            field("JSON-RPC 接口 URL", url),
            btn(
              "保存",
              async () => {
                await api("agents", {
                  id: id.value,
                  name: name.value,
                  url: url.value,
                });
                $("details").close();
              },
              "primary",
            ),
          );
        }),
      ),
    ),
  );
}
async function render() {
  const token = ++epoch;
  if (stream) {
    stream.close();
    stream = null;
  }
  view.replaceChildren();
  $("error").hidden = true;
  try {
    const data = await api("overview");
    if (epoch !== token) return;
    home = data;
    if (!home.configured && preferred === "openai") preferred = "local";
    $("reponame").textContent = home.repo;
    $("backendStatus").textContent = home.configured
      ? home.model + " / " + home.effort
      : "本地策略 · 未配置模型";
    const [page, id] = (location.hash.slice(1) || "research").split("/");
    const nav = page === "run" ? "research" : page;
    $("breadcrumb").textContent =
      page === "run" ? "运行详情" : NAV[nav]?.[1] || "研究台";
    $("nav").replaceChildren(
      ...Object.entries(NAV).map(([key, [symbol, name]]) => {
        const b = btn(
          "",
          () => {
            if (key === "research") parentRun = null;
            go(key);
          },
          "navbtn" + (nav === key ? " active" : ""),
        );
        b.append(E("i", "", symbol), name);
        return b;
      }),
    );
    if (page === "run") await runView(id, token);
    else if (page === "repositories") await repositories(token);
    else if (page === "knowledge") await knowledge(token);
    else if (page === "workflow") workflow();
    else if (page === "travel") travel();
    else if (page === "town") await town(token);
    else if (page === "labs") labs();
    else if (page === "protocol") protocol();
    else research();
  } catch (err) {
    if (epoch === token) fail(err);
  }
}
window.addEventListener("hashchange", render);
render();
