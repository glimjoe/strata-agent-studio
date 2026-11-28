"use strict";
const $ = (id) => document.getElementById(id);
const scope = location.pathname.match(/^(\/w\/[0-9a-f]{32})\//)?.[1] || "";
if (scope) document.querySelector(".brand").href = scope + "/studio";
const labels = {locating:"定位目标",needs_target:"待确认",planning:"制定计划",scanning:"调查中",complete:"调查完成"};
let workspace, run, selected = null, playing = false, cycle = 0, points = [], viewToken = 0;
const node = (tag, cls, text) => {
  const elem = document.createElement(tag);
  if (cls) elem.className = cls;
  if (text !== undefined) elem.textContent = text;
  return elem;
};
const button = (cls, text, handler) => {
  const b = node("button", cls, text);
  b.type = "button";
  b.addEventListener("click", () => Promise.resolve(handler()).catch(showError));
  return b;
};
function showError(err) {
  $("error").textContent = err.message || String(err);
  $("error").hidden = false;
  playing = false;
  if (run) renderControls();
}
async function api(path, body) {
  const options = body === undefined ? {} : {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)};
  const res = await fetch(scope + path, options);
  const json = await res.json();
  if (!res.ok) throw new Error(json.error || "连接失败");
  $("error").hidden = true;
  return json;
}
function compact(text, max = 50) {
  const s = String(text);
  return s.length > max ? s.slice(0,max - 1) + "…" : s;
}
function value(o) {
  if (!o) return "待观察";
  return o.display;
}
function dialog(id) { if (!$(id).open) $(id).showModal(); }
function stop() { playing = false; cycle++; }
async function refreshWorkspace() {
  workspace = await api("/api/workspace");
  $("repoName").textContent = workspace.name;
  $("footMode").textContent = workspace.model ? "本机模型 · " + workspace.model : "离线决策模式";
  $("samples").replaceChildren(...workspace.questions.map(q => button("sample",q,() => {$("prompt").value=q; $("prompt").focus();})));
}
async function openRun(id) {
  stop();
  const token = ++viewToken;
  const fresh = await api("/api/runs/" + id);
  if (token !== viewToken) return;
  selected = null;
  run = fresh;
  render();
}
function render() {
  $("empty").hidden = true;
  $("session").hidden = false;
  $("question").textContent = run.question.replaceAll("`","");
  $("target").textContent = run.target?.spec || "正在定位观察目标";
  $("pin").textContent = "固定 HEAD · " + run.head.slice(0,9) +
    (workspace.repository_id ? " · 分支 " + (run.branch ?? "未知") : "");
  $("status").textContent = labels[run.status];
  const r = run.report;
  if (selected === null || !run.observations[selected]) {
    selected = r.changes[0]?.after ?? (Object.keys(run.observations).length ? Math.max(...Object.keys(run.observations).map(Number)) : null);
  }
  const first = run.observations[0], last = run.observations[run.commits.length-1];
  let trajectory = "等待观察";
  if (r.changes.length && r.complete && !r.unknown.length) {
    trajectory = [r.changes[0].old,...r.changes.map(c=>c.new)].map(v=>compact(v,14)).join(" → ");
    if (r.changes.length > 4) trajectory = r.changes.length + " 次变化";
  } else if (r.complete && first && last && !r.unknown.length) trajectory = compact(value(last),28);
  else if (r.read) trajectory = r.read + " / " + r.total + " 个快照";
  $("trajectory").textContent = trajectory;
  $("coverage").textContent = "第一父链 · " + r.read + " / " + r.total + " 快照" + (run.truncated ? " · 有限历史窗口" : "");
  $("changeCount").textContent = r.changes.length + " 处";
  $("summary").textContent = r.summary + (run.truncated ? " 更早历史超出本次窗口。" : "");
  $("changes").replaceChildren(...r.changes.map(c => {
    const b = button("change","",()=>select(c.after));
    const desc = node("span","change-main");
    desc.append(node("b","",compact(c.old,32)+" → "+compact(c.new,32)),
                node("small","",run.commits[c.after].title));
    b.append(node("span","change-label",c.label), desc, node("span","arrow","↗"));
    return b;
  }));
  $("export").href = scope + "/api/runs/" + run.id + "/report.md";
  $("eventCount").textContent = run.events.length + " 步";
  $("events").replaceChildren(...[...run.events].reverse().map(e => {
    const li = node("li");
    li.append(node("b","",e.note),node("span","",e.tool+" · "+e.detail));
    return li;
  }));
  renderControls(); renderEvidence(); draw();
}
function select(idx) {
  selected = idx;
  renderEvidence(); draw();
}
function renderEvidence() {
  const o = run.observations[selected];
  const commit = run.commits[selected];
  $("evidenceId").textContent = o ? "E" + (selected+1) : "—";
  if (o && commit) {
    const detail = node("details");
    detail.append(node("summary","","查看复核命令"),node("pre","",run.commands[selected]));
    $("evidence").replaceChildren(node("div","source-title",commit.title),
      node("div","meta",commit.sha.slice(0,12)+" · "+commit.date.slice(0,10)),
      node("pre","",(o.line ? "L"+o.line+"  " : "") + o.excerpt),detail);
  } else $("evidence").replaceChildren(node("p","hint","读取提交后可在这里查看原始观察结果。"));
  $("snapshots").replaceChildren(...run.commits.map((c,i)=>{
    const item = run.observations[i];
    const b = button("snap" + (i === selected ? " selected" : ""), "", () => select(i));
    b.disabled = !item;
    b.setAttribute("aria-pressed", String(i === selected));
    b.append(node("span","idx","E"+(i+1)),node("span","hash",c.sha.slice(0,8)),
      node("span","title",c.title),node("span","value",compact(value(item),16)));
    return b;
  }));
}
function renderControls() {
  const box = $("controls"); box.replaceChildren();
  const pending = run.status !== "complete";
  box.hidden = !pending;
  if (!pending) return;
  const row = node("div","flow");
  if (run.status === "needs_target") {
    row.append(node("strong","","确认观察目标"),node("small","",run.events.at(-1).note));
    const input = node("input");
    input.setAttribute("aria-label","观察目标");
    input.value = run.suggestion || run.choices[0] || "";
    input.placeholder = "文件路径#/JSON指针 或 文件路径::文本";
    if (run.choices.length) {
      const list = node("select");
      list.setAttribute("aria-label","候选字段");
      for (const spec of run.choices) list.append(new Option(spec,spec));
      list.value = input.value; list.onchange = () => {input.value = list.value;};
      row.append(list);
    }
    const group = node("div","target-input");
    group.append(input,button("primary","确认并继续",async()=>{
      const id=run.id;
      const next=await api("/api/runs/"+id+"/target",{version:run.version,target:input.value});
      if (run.id !== id) return;
      run=next; render(); await play();
    }));
    row.append(group);
  } else {
    row.append(node("strong","",playing ? "正在调查，已逐步保存" : "已保存检查点 · 可继续调查"));
    if (playing) row.append(button("outline","暂停",()=>{stop();renderControls();}));
    else row.append(button("outline","单步执行",oneStep),button("primary","连续运行",play));
  }
  box.append(row);
}
async function oneStep() {
  const id = run.id, expected = run.version;
  const fresh = await api("/api/runs/"+id+"/step",{version:expected});
  if (run.id !== id || run.version > fresh.version) return;
  run = fresh; render();
}
async function play() {
  if (playing || ["needs_target","complete"].includes(run.status)) return;
  playing = true; const token = ++cycle; renderControls();
  try {
    while (token === cycle && !["complete","needs_target"].includes(run.status)) {
      await oneStep();
      if (token === cycle && run.status !== "complete") await new Promise(r=>setTimeout(r,220));
    }
  } finally {
    if (token === cycle) { playing=false; renderControls(); }
  }
}
function draw() {
  if (!run) return;
  const canvas = $("chart"), rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const dpr = window.devicePixelRatio || 1, w=rect.width, h=rect.height;
  canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr);
  const ctx=canvas.getContext("2d"); ctx.scale(dpr,dpr);
  ctx.font='11px "SFMono-Regular", Consolas, monospace';
  const seen = run.observations, all = Object.values(seen).filter(o=>o.kind!=="unknown");
  const numeric = all.length > 0 && all.every(o=>o.kind==="value" && typeof o.value==="number" && Math.abs(o.value) <= Number.MAX_SAFE_INTEGER);
  const categories = [...new Set(all.map(value))].sort();
  const num = o => numeric ? o.value : categories.indexOf(value(o));
  const nums = all.map(num), lo=all.length ? Math.min(...nums) : 0, hi=all.length ? Math.max(...nums) : 1;
  const left=54, right=w-15, top=15, bottom=h-28, count=run.commits.length;
  const x=i=>count>1?left+(right-left)*i/(count-1):(left+right)/2;
  const y=n=>hi===lo?(top+bottom)/2:top+(bottom-top)*(1-(n-lo)/(hi-lo));
  ctx.textBaseline="middle"; ctx.fillStyle="#c3d4c4";ctx.strokeStyle="#3b5a4c";ctx.lineWidth=1;
  for(const n of new Set([hi,lo])) {
    const yy=y(n);ctx.beginPath();ctx.moveTo(left,yy);ctx.lineTo(right,yy);ctx.stroke();
    const label=all.length?(numeric?String(n):categories[n]):"—";ctx.fillText(compact(label,7),1,yy,49);
  }
  points=[];
  for(let i=0;i<count;i++) {
    const o=seen[i]; if (!o || o.kind==="unknown") continue;
    const xx=x(i), yy=y(num(o)); points.push({x:xx,y:yy,idx:i});
    const prev=seen[i-1]; if (!prev || prev.kind==="unknown") continue;
    ctx.strokeStyle="#efba76";ctx.lineWidth=2.5;ctx.beginPath();ctx.moveTo(x(i-1),y(num(prev)));
    ctx.lineTo(xx,y(num(prev)));ctx.lineTo(xx,yy);ctx.stroke();
  }
  for(const p of points) {
    ctx.beginPath();ctx.arc(p.x,p.y,selected===p.idx?5:3,0,2*Math.PI);
    ctx.fillStyle=selected===p.idx?"#fff8e2":"#eabb7d";ctx.fill();
    if(selected===p.idx){ctx.beginPath();ctx.arc(p.x,p.y,8.5,0,2*Math.PI);ctx.strokeStyle="#f3d3a7";ctx.lineWidth=1;ctx.stroke();}
  }
  if(count){
    ctx.fillStyle="#b9cbbb";ctx.textBaseline="bottom";ctx.fillText("E1",left,h-2);
    if(count>1){ctx.textAlign="right";ctx.fillText("E"+count,right,h-2);}
  }
  canvas.setAttribute("aria-label","第一父链变化轨迹。"+run.report.summary+" 可在提交索引中选择证据。");
}
$("chart").addEventListener("click",e=>{
  const r=$("chart").getBoundingClientRect();
  const nearest=points.map(p=>({...p,d:Math.hypot(p.x-(e.clientX-r.left),p.y-(e.clientY-r.top))})).sort((a,b)=>a.d-b.d)[0];
  if(nearest && nearest.d<28) select(nearest.idx);
});
new ResizeObserver(draw).observe($("chart"));
function compose() {
  $("prompt").value=""; $("spec").value=""; $("window").value=64; dialog("compose"); $("prompt").focus();
}
$("newRun").onclick=compose; $("emptyStart").onclick=compose;
document.querySelectorAll("dialog .close").forEach(b=>b.onclick=()=>b.closest("dialog").close());
$("history").onclick=async()=>{
  try {
    await refreshWorkspace();
    $("archiveList").replaceChildren(...workspace.recent.map(s=>{
      const b=button("archive-row","",async()=>{$("archive").close();await openRun(s.id);});
      b.append(node("b","",s.question.replaceAll("`","")),node("small","",labels[s.status]+" · "+new Date(s.created).toLocaleString("zh-CN")));
      return b;
    }));
    if(!workspace.recent.length) $("archiveList").textContent="还没有调查记录。";
    dialog("archive");
  }catch(e){showError(e);}
};
$("form").onsubmit=async e=>{
  e.preventDefault();
  const submit=e.submitter; if (submit) submit.disabled=true;
  try {
    const question=$("prompt").value.trim(), target=$("spec").value.trim();
    if(!question) { $("prompt").focus(); return; }
    stop(); ++viewToken;
    const fresh=await api("/api/runs",{question,target:target||null,window:Number($("window").value)});
    $("compose").close(); run=fresh; selected=null; render(); await play();
  }catch(err){$("compose").close();showError(err);}
  finally{if(submit) submit.disabled=false;}
};
(async()=>{
  await refreshWorkspace();
  const linked = new URLSearchParams(location.search).get("run");
  if(linked && /^[0-9a-f]{32}$/.test(linked)) await openRun(linked);
  else if(workspace.recent.length) await openRun(workspace.recent[0].id);
  else $("empty").hidden=false;
})().catch(showError);
