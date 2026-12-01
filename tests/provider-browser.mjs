import assert from "node:assert/strict";

export async function providerBrowser({send, evaluate, waitPage, click, gateway, errors}) {
  const button = (label) => evaluate("[...document.querySelectorAll('button')].find(b=>b.checkVisibility() && b.textContent.trim()===" + JSON.stringify(label) + ").click()");
  const formField = label => `[...document.querySelectorAll('.provider-settings label.field')].find(l=>l.firstChild.textContent===${JSON.stringify(label)}).querySelector('input,select')`;
  const fill = (label, value, event) => evaluate(`(() => { const e=${formField(label)}; e.value=${JSON.stringify(value)}; e.dispatchEvent(new Event('${event}')); })()`);
  const filter = (panel, value) => evaluate(`(() => {
    const e=document.querySelector('${panel} input[type=search]');
    e.value=${JSON.stringify(value)}; e.dispatchEvent(new Event('input'));
  })()`);
  const visibleChecks = () => evaluate("Array.from(document.querySelectorAll('.model-checks input[type=checkbox]')).filter(e=>e.checkVisibility()).map(e=>e.value)");
  async function configure(preset, format, path, mid) {
    await click(".model-picker > summary");
    await button("管理模型服务");
    await waitPage("document.querySelector('.provider-settings')?.textContent.includes('添加服务')");
    await button("添加服务");
    await fill("服务类型", preset, "change");
    if (preset === "openai")
      assert.equal(await evaluate(formField("接口格式") + ".querySelector('option[value=messages]') === null"), true);
    await fill("接口格式", format, "change");
    await fill("基础地址", gateway + path, "input");
    await fill("API Key", "qa-browser-" + preset, "input");
    await waitPage(`document.querySelector('.endpoint-preview')?.textContent.includes(${JSON.stringify(gateway+path)}) && ![...document.querySelectorAll('button')].find(b=>b.textContent==='获取模型').disabled`);
    await button("获取模型");
    await waitPage("!!document.querySelector('.model-checks input:checked')");
    assert.equal(await evaluate("document.querySelector('.model-checks input:checked').value"), mid);
    assert.equal(await evaluate("document.querySelector('.model-panel select').textContent.includes(" + JSON.stringify(mid) + ")"), false);
    if (preset === "deepseek") {
      await filter(".provider-settings", "长文");
      assert.deepEqual(await visibleChecks(), ["custom"]);
      await click(".model-checks input[value=custom]");
      await filter(".provider-settings", "  FLasH  ");
      assert.deepEqual(await visibleChecks(), [mid]);
      await filter(".provider-settings", "no-such-model");
      assert.deepEqual(await visibleChecks(), []);
      assert.ok(await evaluate("document.querySelector('.provider-settings').innerText.includes('没有匹配的模型')"));
      await filter(".provider-settings", "");
      assert.equal((await visibleChecks()).length, 3);
      await filter(".provider-settings", "长文");
    }
    await button("保存");
    await waitPage("!!document.querySelector('.provider-row') && !document.querySelector('.model-checks')");
    await click("#close");
    if (preset === "deepseek") {
      await filter(".model-panel", "长文");
      assert.deepEqual(await evaluate("Array.from(document.querySelector('.model-panel select').options).filter(o=>!o.disabled).map(o=>JSON.parse(o.value)[1])"), ["custom"]);
    }
    await filter(".model-panel", preset === "deepseek" ? "  FLaSh  " : "chatGPT");
    assert.equal(await evaluate("Array.from(document.querySelector('.model-panel select').options).filter(o=>!o.disabled).length"), 1);
    await evaluate(`(() => {const e=document.querySelector('.model-panel select'); e.value=[...e.options].find(o=>o.text.includes(${JSON.stringify(mid)})).value;e.dispatchEvent(new Event('change'));})()`);
    const levels = await evaluate("Array.from(document.querySelectorAll('.model-panel select')[1].options, o=>o.value)");
    assert.deepEqual(levels, preset === "deepseek" ? ["none","low","high","max"] : ["none","low","medium","high","xhigh","max"]);
    await click(".model-picker > summary");
  }

  async function submit(question, mid, effort) {
    assert.ok((await evaluate("document.querySelector('.model-picker summary').textContent")).includes(effort));
    await evaluate("document.querySelector('#question').value=" + JSON.stringify(question));
    await click("#startResearch");
    await waitPage("!!document.querySelector('#view a[download]') && document.querySelector('.run-meta').textContent.includes(" + JSON.stringify(mid) + ")");
    const row = await evaluate("fetch('/studio/api/runs/'+location.hash.split('/')[1]).then(r=>r.json())");
    assert.equal(row.request.selection.model, mid);
    assert.equal(row.request.selection.effort, effort);
    assert.deepEqual(row.result.models, [mid + "-qa"]);
    assert.ok(row.result.citations.length);
    const md = await evaluate("fetch(document.querySelector('#view a[download]').href).then(r=>r.text())");
    assert.ok(md.includes(mid + "-qa") && md.includes(effort));
    return row;
  }

  await waitPage("!!document.querySelector('#startResearch')");
  await configure("deepseek", "messages", "/claude", "deepseek-flash");
  const setEffort = level => evaluate(`(() => {const e=document.querySelectorAll('.model-panel select')[1];e.value=${JSON.stringify(level)};e.dispatchEvent(new Event('change'));})()`);
  await setEffort("low");
  await send("Page.reload");
  await waitPage("document.querySelector('.model-picker summary')?.textContent.includes('low')");
  await setEffort("max");
  const flash = await submit("最近一次 Git 提交修改了什么？", "deepseek-flash", "max");
  await button("继续追问");
  await waitPage("!!document.querySelector('#startResearch')");
  await send("Emulation.setDeviceMetricsOverride", {width:390,height:844,deviceScaleFactor:1,mobile:true});
  await configure("openai", "responses", "/openai/v1", "gpt-6.1-terra");
  await send("Page.reload");
  await waitPage("document.querySelector('.model-picker summary')?.textContent.includes('gpt-6.1-terra')");
  assert.equal(await evaluate("document.documentElement.scrollWidth"), 390);
  await click(".model-picker > summary");
  await filter(".model-panel", "no-such-model");
  assert.ok(await evaluate("document.querySelector('.model-panel select').disabled"));
  assert.ok(await evaluate("document.querySelector('.model-panel').innerText.includes('没有匹配的模型')"));
  const terra = await submit("继续确认具体出处。", "gpt-6.1-terra", "high");
  assert.equal(terra.request.parent, flash.id);
  assert.deepEqual(errors, []);
  console.log("PASS discover, select, persist, two authenticated tool rounds, scoped follow-up, export and mobile model picker");
}
