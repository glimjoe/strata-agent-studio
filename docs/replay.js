"use strict";
const el = (id) => document.getElementById(id);
const actions = {
  "model.result": "模型返回",
  "tool.call": "发起工具调用",
  "tool.result": "取得工具结果",
  "context.packed": "装入证据上下文",
  "draft.created": "生成报告",
  "run.started": "固定研究起点",
  "mcp.initialize": "完成 MCP 协商",
  "itinerary.created": "生成约束行程",
  "train.metric": "记录训练指标",
};
let rows = [],
  record,
  step = 0,
  timer = null;
function make(tag, text) {
  const e = document.createElement(tag);
  e.textContent = text;
  return e;
}
function stop() {
  clearInterval(timer);
  timer = null;
  el("play").textContent = "播放";
}
function draw() {
  if (!record) return;
  const c = el("chart"),
    w = c.clientWidth,
    h = c.clientHeight,
    d = devicePixelRatio || 1;
  if (!w || !h) return;
  c.width = w * d;
  c.height = h * d;
  const g = c.getContext("2d");
  g.scale(d, d);
  const n = record.events.length,
    coords = record.events.map((_, i) => [
      12 + ((w - 24) * i) / Math.max(n - 1, 1),
      record.success ? 12 + (1 - record.success[i]) * (h - 24) : h * 0.5,
    ]);
  g.strokeStyle = "#69866f";
  g.lineWidth = 2;
  g.beginPath();
  coords.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.stroke();
  coords.forEach(([x, y], i) => {
    g.fillStyle = i <= step ? "#d3edae" : "#779583";
    g.beginPath();
    g.arc(x, y, i === step ? 6 : 3.2, 0, 7);
    g.fill();
    if (i === step) {
      g.strokeStyle = "#e7f6d4";
      g.beginPath();
      g.arc(x, y, 10, 0, 7);
      g.stroke();
    }
  });
}
function show(i) {
  if (!record) return;
  step = Math.max(0, Math.min(i, record.events.length - 1));
  const [role, op, note] = record.events[step];
  el("role").textContent = role;
  el("action").textContent = actions[op] || op;
  el("detail").textContent = note;
  el("step").value = step;
  el("progress").textContent = step + 1 + " / " + record.events.length + " 步";
  [...el("timeline").querySelectorAll("button")].forEach((b, j) =>
    b.setAttribute("aria-current", String(j === step)),
  );
  draw();
}
function pick(id) {
  stop();
  record = rows.find((r) => r.id === id) || rows[0];
  if (!record) return;
  el("kind").textContent = record.kind;
  el("process").open = false;
  el("raw").open = false;
  el("answer").textContent = record.summary;
  el("chart").setAttribute(
    "aria-label",
    record.success
      ? "各训练轮次的留出集成功率，范围 0 至 100%"
      : "当前运行的事件位置",
  );
  el("question").textContent = record.question;
  el("outcome").textContent = record.outcome;
  el("facts").replaceChildren(
    ...record.facts.map(([k, v]) => {
      const e = make("div", "");
      e.append(make("small", k), make("b", v));
      return e;
    }),
  );
  el("links").replaceChildren(
    ...record.links.map(([k, v]) => {
      const a = make("a", k + " ↗");
      a.href = v;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      return a;
    }),
  );
  el("step").max = record.events.length - 1;
  el("timeline").replaceChildren(
    ...record.events.map(([role, op], j) => {
      const li = make("li", ""),
        b = make("button", "");
      b.append(
        make("span", String(j + 1).padStart(2, "0")),
        role + " · " + (actions[op] || op),
      );
      b.onclick = () => {
        stop();
        show(j);
      };
      li.append(b);
      return li;
    }),
  );
  [...el("cases").children].forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.id === record.id)),
  );
  show(0);
}
el("previous").onclick = () => {
  stop();
  show(step - 1);
};
el("next").onclick = () => {
  stop();
  show(step + 1);
};
el("step").oninput = (e) => {
  stop();
  show(Number(e.target.value));
};
el("play").onclick = () => {
  if (!record) return;
  if (timer) {
    stop();
    return;
  }
  if (step === record.events.length - 1) show(0);
  el("play").textContent = "暂停";
  timer = setInterval(() => {
    show(step + 1);
    if (step === record.events.length - 1) stop();
  }, 900);
};
window.addEventListener("hashchange", () => pick(location.hash.slice(1)));
el("process").ontoggle = () => {
  if (el("process").open) draw();
  else stop();
};
window.addEventListener("resize", draw);
(async () => {
  const response = await fetch("replays.json");
  if (!response.ok) throw Error("回放未加载");
  rows = await response.json();
  el("cases").replaceChildren(
    ...rows.map((r) => {
      const b = make("button", "");
      b.append(make("small", r.kind), make("b", r.title));
      b.dataset.id = r.id;
      b.onclick = () => {
        location.hash = r.id;
      };
      return b;
    }),
  );
  pick(location.hash.slice(1));
})().catch((e) => {
  el("question").textContent = e.message;
});
