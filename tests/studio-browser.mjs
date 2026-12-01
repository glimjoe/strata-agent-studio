// Runs inside the shared headless Chrome harness in browser.mjs.
import assert from "node:assert/strict";
import { writeFile } from "node:fs/promises";
export async function studioBrowser({
  send,
  evaluate,
  waitPage,
  click,
  errors,
}) {
  const byText = (t) =>
    evaluate(
      "Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()===" +
        JSON.stringify(t) +
        ").click()",
    );
  const pageText = (t, ms) =>
    waitPage(
      "document.querySelector('#view').textContent.includes(" +
        JSON.stringify(t) +
        ")",
      ms,
    );
  const nav = async (key, title) => {
    await evaluate("location.hash=" + JSON.stringify(key));
    await pageText(title);
  };
  await waitPage("!!document.querySelector('#startResearch')");
  const menu = await evaluate(`(async () => {
    const overview = await (await fetch('/studio/api/overview')).json();
    return {
      expected: overview.modes.map(id => [id, overview.mode_labels[id]]),
      actual: Array.from(document.querySelector('#mode').options, o => [o.value, o.text])
    };
  })()`);
  assert.deepEqual(menu.actual, menu.expected);
  const originalQuestion = "最近有哪些 Git 提交？";
  await byText(originalQuestion);
  assert.equal(await evaluate("document.querySelector('#question').value"), originalQuestion);
  assert.equal(await evaluate("document.querySelector('.research-options').open"), false);
  await click(".research-options summary");
  await evaluate("document.querySelector('#mode').value='team'");
  await click("#startResearch");
  await pageText("找到的相关资料");
  await waitPage("!!document.querySelector('.citation')");
  const originalId = await evaluate("location.hash.split('/')[1]");
  const saved = await evaluate("fetch('/studio/api/runs/' + location.hash.split('/')[1]).then(r => r.json())");
  assert.equal(saved.status, "completed");
  assert.equal(saved.request.mode, "team");
  const modelRendering = await evaluate(`(async () => {
    const {researchReport} = await import('/research-report.js');
    const source = {id: 'D111111111111111', title: '手册', body: '当时保存的原文', source: 'import:manual'};
    const answer = '<em>原句</em> [' + source.id + ']，另一处 [' + source.id + ']，旧编号 [D222222222222222]。';
    const render = sources => researchReport({request:{backend:'openai'},result:{answer,sources}}, {}, '');
    const current = render([source]);
    return [current.querySelector('.result').textContent, current.querySelectorAll('.citation').length,
      !!current.querySelector('em'), render([]).querySelector('.result').textContent];
  })()`);
  assert.deepEqual(modelRendering, ["<em>原句</em> 1，另一处 1，旧编号 [D222222222222222]。", 2, false,
    "<em>原句</em> [D111111111111111]，另一处 [D111111111111111]，旧编号 [D222222222222222]。"]);
  assert.equal(await evaluate("document.querySelector('.process-details').open"), false);
  const reference = await evaluate("Number(document.querySelector('.citation').textContent)");
  await click(".full-excerpt > summary");
  assert.ok((await evaluate("document.querySelector('.full-excerpt .result').innerText")).includes(saved.result.sources[0].title));
  await click(".full-excerpt > summary");
  await click(".citation");
  const quote = () => evaluate("document.querySelector('.evidence[open] blockquote')?.textContent");
  assert.equal(await quote(), saved.result.sources[reference - 1].body);
  assert.ok(await evaluate("document.activeElement.matches('.evidence[open] > summary')"));
  await click(".process-details > summary");
  assert.ok(await evaluate("document.querySelector('.trace').children.length >= 10"));
  const sequence = await evaluate("[...document.querySelectorAll('.trace .code')].map(e => Number(e.textContent.match(/^#(\\d+)/)[1]))");
  assert.deepEqual(sequence, sequence.toSorted((a, b) => a - b));
  const exported = await evaluate("fetch(document.querySelector('[download]').href).then(r => r.text())");
  assert.ok(exported.includes(originalQuestion));
  const excerpt = saved.result.excerpts[saved.result.sources[reference - 1].id];
  assert.ok(excerpt?.text);
  assert.equal(await evaluate("document.querySelector('.evidence[open] mark').textContent"), excerpt.text);
  assert.ok(exported.includes(excerpt.text));
  await byText("继续追问");
  await waitPage("!!document.querySelector('#startResearch')");
  await send("Page.reload");
  await pageText("你的追问");
  await pageText(originalQuestion);
  await evaluate("document.querySelector('#question').value='这些提交中改了哪些文档？'");
  await click("#startResearch");
  await pageText("找到的相关资料");
  const child = await evaluate("fetch('/studio/api/runs/' + location.hash.split('/')[1]).then(r => r.json())");
  assert.notEqual(child.id, originalId);
  assert.equal(child.request.parent, originalId);
  await byText("继续追问");
  await pageText("正在追问");
  await evaluate("document.querySelector('#question').value='哪些证据可以复核？'");
  await click("#startResearch");
  await pageText("找到的相关资料");
  await send("Page.reload");
  await pageText("返回上一问");
  await click(".parent-question a");
  await waitPage("location.hash === '#run/" + child.id + "' && document.querySelector('.parent-question a')?.hash === '#run/" + originalId + "'");
  await click(".parent-question a");
  await pageText(originalQuestion);
  await waitPage("location.hash === '#run/" + originalId + "' && !!document.querySelector('.citation')");
  assert.equal(await evaluate("!!document.querySelector('.parent-question')"), false);
  await click('#nav a[href="#recent"]');
  await pageText("这些提交中改了哪些文档？");
  await evaluate("[...document.querySelectorAll('button.item')].find(b => b.querySelector('b').textContent === " + JSON.stringify(originalQuestion) + ").click()");
  await waitPage("!!document.querySelector('.citation')");
  assert.equal(await evaluate("location.hash"), "#run/" + originalId);
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await click(".citation");
  assert.equal(await quote(), saved.result.sources[reference - 1].body);
  assert.equal(await evaluate("document.documentElement.scrollWidth"), 390);
  assert.equal(await evaluate("document.querySelector('.evidence[open] mark').textContent"), excerpt.text);
  await click(".back");
  await waitPage("!!document.querySelector('#startResearch')");
  await click("#moreNav summary");
  assert.ok(await evaluate("document.querySelector('#moreNav a[href=\"#workflow\"]').checkVisibility()"));
  await click("#moreNav summary");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  if (process.argv[3]) {
    const frame = await send("Page.captureScreenshot", {
      format: "png",
      fromSurface: true,
    });
    await writeFile(process.argv[3], Buffer.from(frame.data, "base64"));
  }
  console.log("PASS question, saved citation, export, follow-up after reload, history and mobile navigation");
  await nav("workflow", "流程定义");
  await byText("运行工作流");
  await pageText("任务完成");
  await pageText("节点完成");
  await nav("knowledge", "混合检索");
  await byText("导入文本");
  await evaluate(
    "document.querySelector('#view input').value='Browser evidence';document.querySelector('#view textarea').value='x'.repeat(1800)+' browser proof fixture archive'",
  );
  await evaluate(`
    window.__strataFetch = window.fetch;
    window.fetch = async (...args) => {
      const response = await window.__strataFetch(...args);
      if (String(args[0]) === '/studio/api/search?q=ReAct') {
        await new Promise(resolve => { window.__releaseSearch = resolve; });
      }
      return response;
    };
  `);
  await byText("切分并索引");
  await pageText("混合检索");
  await waitPage("typeof window.__releaseSearch === 'function'");
  await evaluate(
    "document.querySelector('#view input').value='fixture archive'",
  );
  await byText("检索");
  await pageText("Browser evidence");
  await evaluate(`
    window.__releaseSearch();
    window.fetch = window.__strataFetch;
    delete window.__strataFetch;
    delete window.__releaseSearch;
    new Promise(resolve => setTimeout(resolve, 0));
  `);
  assert.ok(
    await evaluate("document.querySelector('#view').textContent.includes('Browser evidence')"),
    "A stale default search must not replace the latest query results",
  );
  await byText("收录清单");
  await pageText("按文件路径或资料标题筛选");
  await evaluate("document.querySelector('.inventory input').value='Browser evidence';document.querySelector('.inventory input').dispatchEvent(new Event('input'))");
  assert.deepEqual(await evaluate("[...document.querySelectorAll('.inventory li')].map(e=>e.textContent)"), ["Browser evidence"]);

  // Exercise the retained reader for reports written before excerpt positions existed.
  assert.equal(await evaluate(`(async () => {
    const {researchReport} = await import('/research-report.js');
    const source = {id:'D111111111111111', title:'旧报告', body:'当次保存的全文', source:'note:QA'};
    const old = researchReport({request:{backend:'local'}, result:{sources:[source],answer:source.body}}, {}, '');
    return old.querySelector('.local-excerpt p').textContent === source.body
      && old.querySelector('blockquote').textContent === source.body;
  })()`), true);
  await nav("travel", "行程约束");
  const travelRunCount = () => evaluate(`(async () => {
    const overview = await (await fetch('/studio/api/overview')).json();
    return overview.runs.filter(row => row.kind === 'travel').length;
  })()`);
  const travelCountBefore = await travelRunCount();
  const invalidTravelInputs = [
    [0, "0"], [0, "6"], [0, "1.5"], [0, ""],
    [1, "0"], [1, "100001"], [1, "1.5"], [1, ""],
  ];
  for (const [field, value] of invalidTravelInputs) {
    await evaluate(`{
      const number = document.querySelectorAll('#view input[type=number]')[${field}];
      number.value = ${JSON.stringify(value)};
      window.__invalidTravelField = null;
      number.addEventListener('invalid', () => {
        window.__invalidTravelField = number.validationMessage;
      }, {once: true});
    }`);
    await byText("规划行程 →");
    await waitPage("!document.querySelector('#view .primary')?.disabled");
    assert.equal(
      await travelRunCount(), travelCountBefore,
      `Invalid travel input ${field}=${value} created a run`,
    );
    assert.ok(
      await evaluate("window.__invalidTravelField"),
      `Travel input ${field}=${value} needs a validation message`,
    );
    await evaluate(`document.querySelectorAll('#view input[type=number]')[${field}].value = ${field === 0 ? 2 : 900}`);
  }
  for (const [days, money] of [[1, 1], [5, 100000]]) {
    await evaluate(`{
      const [days, money] = document.querySelectorAll('#view input[type=number]');
      days.value = ${days};
      money.value = ${money};
    }`);
    await byText("规划行程 →");
    await pageText("生成行程");
    await pageText("天气与住宿来源");
    await nav("travel", "行程约束");
  }
  assert.equal(await travelRunCount(), travelCountBefore + 2);
  await byText("规划行程 →");
  await pageText("生成行程");
  await pageText("天气与住宿来源");
  await nav("town", "居民对话");
  await click("#tickTown");
  await pageText("时刻 1");
  await evaluate(
    "document.querySelector('#view textarea').value='谢谢，记住蓝色风筝'",
  );
  await byText("发送");
  await waitPage("document.querySelector('#details').open");
  await click("#close");
  await pageText("蓝色风筝");
  await nav("labs", "策略训练");
  await byText("启动评测");
  await pageText("8 / 8 通过");
  await nav("labs", "策略训练");
  await byText("运行 SFT → GRPO");
  await pageText("取消任务");
  await byText("取消任务");
  await pageText("恢复运行", 90000);
  const trainingPath = await evaluate("'/studio/api/runs/' + location.hash.split('/')[1]");
  const readJSON = (path) =>
    evaluate(`fetch(${JSON.stringify(path)}).then(r => r.json())`);
  const cancelled = await readJSON(trainingPath);
  assert.equal(cancelled.status, "cancelled");
  const beforeResume = await readJSON(trainingPath + "/events");
  assert.equal(beforeResume.at(-1).action, "run.cancelled");
  assert.ok(beforeResume.every((event) => event.action !== "run.resumed"));
  await byText("恢复运行");
  await pageText("加载检查点预测", 90000);
  const training = await readJSON(trainingPath);
  assert.equal(training.id, cancelled.id);
  assert.equal(training.status, "completed");
  assert.deepEqual(training.request, cancelled.request);
  const afterResume = await readJSON(trainingPath + "/events");
  assert.deepEqual(afterResume.slice(0, beforeResume.length), beforeResume);
  const recovered = afterResume.slice(beforeResume.length);
  assert.deepEqual(recovered[0].data, { kind: "training", replay: "from_start" });
  assert.deepEqual(recovered.slice(0, 2).map((event) => event.action), ["run.resumed", "train.metric"]);
  assert.equal(recovered.at(-1).action, "run.completed");
  await pageText("恢复尝试开始 · 从任务入口重新执行");
  const stages = [
    ["initial", "训练前"],
    ["sft", "监督微调"],
    ["grpo", "GRPO"],
  ];
  const trainingMetrics = () =>
    evaluate("[...document.querySelectorAll('#view meter')].map(m => m.value)");
  assert.deepEqual(await trainingMetrics(), stages.map(([key]) => training.result[key].success));
  const comparison = () =>
    evaluate(`[...document.querySelectorAll('#detailBody article')].map(node => ({
      name: node.querySelector('h3').textContent,
      text: node.textContent,
    }))`);
  const showTrainingCase = async (sample, missingStage) => {
    assert.ok(
      await evaluate(`(() => {
        const select = document.querySelector('#detailBody select');
        const option = [...select.options].find(o => o.textContent.includes(${JSON.stringify(sample.prompt)}));
        if (!option) return false;
        select.value = option.value;
        select.dispatchEvent(new Event('change'));
        return true;
      })()`),
      `Missing saved sample ${sample.prompt}`,
    );
    const details = await evaluate("document.querySelector('#detailBody').textContent");
    assert.ok(details.includes("期望动作 " + sample.expected.join(" → ")));
    const visible = await comparison();
    assert.deepEqual(visible.map(({ name }) => name), stages.map(([, name]) => name));
    for (const [index, [key]] of stages.entries()) {
      if (key === missingStage) {
        assert.equal(visible[index].text, visible[index].name + "未保存此题结果");
        continue;
      }
      const saved = training.result[key].cases.find(
        (row) => row.prompt === sample.prompt && JSON.stringify(row.expected) === JSON.stringify(sample.expected),
      );
      assert.equal(
        visible[index].text,
        visible[index].name + "实际动作 " + saved.actions.join(" → ") +
          "奖励 " + saved.reward + (saved.pass ? "通过" : "未通过"),
      );
    }
  };
  const target = training.result.grpo.cases.at(-1);
  await byText("查看逐题轨迹与奖励");
  await waitPage("document.querySelector('#details').open");
  assert.ok(
    await evaluate("!!document.querySelector('#detailBody select')"),
    "The training dialog must let the user select a case shared across stages",
  );
  assert.equal(
    await evaluate("document.querySelector('#detailBody select').options.length"),
    training.result.test_size,
  );
  await showTrainingCase(target);
  await click("#detailBody summary");
  assert.deepEqual(
    JSON.parse(await evaluate("document.querySelector('#detailBody details[open] pre').textContent")),
    training.result.grpo.cases,
  );
  await click("#close");

  await nav("labs", "历史实验");
  await evaluate(`
    window.__strataFetch = window.fetch;
    window.__trainingWrites = [];
    window.fetch = async (path, options) => {
      if (options?.method === 'POST') window.__trainingWrites.push(path);
      const response = await window.__strataFetch(path, options);
      if (path !== ${JSON.stringify(trainingPath)}) return response;
      const row = await response.json();
      row.result.sft.cases.reverse();
      delete row.result.initial.cases;
      return Response.json(row);
    };
  `);
  await evaluate(`[...document.querySelectorAll('#view .item')].find(
    button => button.querySelector('b').textContent === ${JSON.stringify(training.request.question)}
  ).click()`);
  await pageText("加载检查点预测");
  await pageText("恢复尝试开始 · 从任务入口重新执行");
  await pageText("任务取消");
  assert.deepEqual(await trainingMetrics(), stages.map(([key]) => training.result[key].success));
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await waitPage("document.documentElement.clientWidth === 390");
  await byText("查看逐题轨迹与奖励");
  await waitPage("document.querySelector('#details').open");
  await showTrainingCase(target, "initial");
  assert.ok(await evaluate(`(() => {
    const dialog = document.querySelector('#details');
    return dialog.scrollWidth <= dialog.clientWidth;
  })()`), "The case comparison dialog must fit the mobile viewport");
  assert.deepEqual(await evaluate("window.__trainingWrites"), []);
  await evaluate(`
    window.fetch = window.__strataFetch;
    delete window.__strataFetch;
    delete window.__trainingWrites;
  `);
  await click("#close");
  await waitPage("!document.querySelector('#details').open");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  console.log("PASS training cancellation, same-ID recovery and persisted boundary");
  console.log("PASS training case comparison, saved data, reordered stages, missing results and mobile dialog");
  await byText("预测动作");
  await waitPage("!!document.querySelector('#details[open] canvas.attention')");
  await byText("查看数值");
  await waitPage("!!document.querySelector('#details[open] pre')");
  const prediction = JSON.parse(
    await evaluate("document.querySelector('#details pre').textContent"),
  );
  assert.equal(prediction.attention.length, prediction.tokens.length);
  for (const [i, row] of prediction.attention.entries()) {
    assert.ok(Math.abs(row.reduce((sum, value) => sum + value, 0) - 1) < 0.002);
    assert.ok(row.slice(i + 1).every((value) => value === 0));
  }
  await click("#close");
  await nav("protocol", "协议中心");
  await evaluate(`
    window.__strataFetch = window.fetch;
    window.fetch = (path, ...args) => path === '/studio/api/mcp-probe'
      ? new Promise(resolve => { window.__finishProbe = resolve; })
      : window.__strataFetch(path, ...args);
  `);
  await byText("连接并调用");
  assert.ok(
    await evaluate("document.querySelector('#view [role=status]')?.textContent.includes('正在连接 MCP')"),
    "The MCP result area must show progress while the request is pending",
  );
  await evaluate(`
    window.__finishProbe(new Response(JSON.stringify({error: 'MCP 探测超时（20 秒），请重试。'}), {status: 504}));
    window.fetch = window.__strataFetch;
    delete window.__strataFetch;
    delete window.__finishProbe;
  `);
  await waitPage("document.querySelector('#view [role=alert]')?.textContent.includes('MCP 探测超时')");
  await waitPage("[...document.querySelectorAll('button')].some(b=> b.textContent === '连接并调用' && !b.disabled)");
  await byText("连接并调用");
  await pageText("strata://workspace");
  await pageText("Git 第一父链");
  await byText("发送研究任务");
  await pageText("artifacts");
  await byText("发现服务");
  await pageText("CollectionPage");
  await nav("research", "你想了解这个项目的什么？");
  await send("Emulation.setDeviceMetricsOverride", {
    width: 390,
    height: 844,
    deviceScaleFactor: 1,
    mobile: true,
  });
  assert.equal(await evaluate("document.documentElement.scrollWidth"), 390);
  assert.deepEqual(errors, []);
  console.log(
    "PASS Studio: research, trace, workflow, knowledge, travel MCP, town, eval, checkpoint prediction, protocols, mobile layout",
  );
}
