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
  await evaluate(
    "document.querySelector('#question').value='ReAct 与仓库提交证据'",
  );
  await evaluate("document.querySelector('#mode').value='team'");
  await click("#startResearch");
  await pageText("任务完成");
  await pageText("引用来源");
  assert.ok(
    await evaluate("document.querySelector('.trace').children.length>=10"),
  );
  await byText("返回研究台");
  await waitPage("!!document.querySelector('#startResearch')");
  if (process.argv[3]) {
    const frame = await send("Page.captureScreenshot", {
      format: "png",
      fromSurface: true,
    });
    await writeFile(process.argv[3], Buffer.from(frame.data, "base64"));
  }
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
  await pageText("加载检查点预测", 90000);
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
  await nav("research", "发起一项研究");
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
