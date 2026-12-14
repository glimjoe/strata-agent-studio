import assert from "node:assert/strict";

export async function repositoryBrowser({send, evaluate, waitPage, click, errors, repositoryUrls, releaseRepositoryRun}) {
  const literal = JSON.stringify;
  const repo = name =>
    "[...document.querySelectorAll('.repo-entry')].find(e=>e.querySelector('h2').textContent===" + literal(name) + ")";
  const button = (container, text) =>
    "[...(" + container + ")?.querySelectorAll('button') ?? []].find(e=>e.textContent===" + literal(text) + ")";
  const clickButton = (container, text) => evaluate(button(container, text) + ".click()");
  const card = selector => "document.querySelector(" + literal(selector) + ")";
  const navigateCatalog = async () => {
    await waitPage("!!document.querySelector('#moreNav summary')");
    await click("#moreNav summary");
    await click('#moreNav a[href="#repositories"]');
    await waitPage("!!" + repo("bootstrap"));
  };
  const addRepo = async (url, name) => {
    const form = card(".repo-layout > .card");
    await evaluate("(" + form + ").querySelector('select').value='gitlab';" +
      "(" + form + ").querySelector('input[type=url]').value=" + literal(url) + ";" +
      "(" + form + ").querySelector('input[type=url]').dispatchEvent(new Event('input'));" +
      "(" + form + ").querySelector('input[type=password]').value='synthetic-pat';" +
      "(" + form + ").querySelector('input[type=checkbox]').checked=true");
    await clickButton(form, "添加仓库");
    await waitPage("!!" + repo(name));
    assert.equal(await evaluate("(" + form + ").querySelector('input[type=password]').value"), "");
    await clickButton(repo(name), "选择分支");
    await waitPage("(" + repo(name) + ")?.querySelector('select')?.options.length === 2");
    await clickButton(repo(name), "拉取代码");
    await waitPage("(" + repo(name) + ")?.querySelector('[role=status]')?.textContent.includes('拉取完成')", 20000);
  };
  const switchRepo = async (name) => {
    await evaluate("(" + repo(name) + ").querySelector('.repo-enter').click()");
    await waitPage("location.pathname.startsWith('/w/') && document.querySelector('#reponame')?.textContent === " + literal(name));
    await waitPage("!!document.querySelector('#startResearch')");
    return evaluate("location.pathname");
  };
  const submit = async (question) => {
    await evaluate("document.querySelector('#question').value=" + literal(question));
    await click("#startResearch");
    await waitPage("location.hash.startsWith('#run/') && document.querySelector('#view')?.textContent.includes('任务完成') && !!document.querySelector('#view a[download]')");
    return evaluate("location.hash.split('/')[1]");
  };

  await navigateCatalog();
  assert.equal(await evaluate("(" + repo("bootstrap") + ").querySelector('.repo-name').textContent.includes('当前仓库')"), true);
  assert.equal(await evaluate("document.querySelector('.repo-layout input[type=password]').parentElement.hidden"), true);
  await addRepo(repositoryUrls[0], "alpha-repo");
  await addRepo(repositoryUrls[1], "beta-repo");
  const alpha = await switchRepo("alpha-repo");
  const checkInventory = async name => {
    await evaluate("location.hash='knowledge'");
    await waitPage("document.querySelector('#view').textContent.includes('收录清单')");
    await clickButton(card("#view"), "收录清单");
    await waitPage("document.querySelector('.inventory')?.textContent.includes(" + literal(name) + ")");
    assert.equal(await evaluate("document.querySelector('.inventory li').textContent"), "config.json");
    await evaluate("location.hash='research'");
    await waitPage("!!document.querySelector('#startResearch')");
  };
  await checkInventory("alpha-repo");
  const oldRun = await submit("alpha Git 提交证据");
  const exportLink = await evaluate("document.querySelector('a[download]').getAttribute('href')");
  assert.equal(exportLink, alpha + "/api/runs/" + oldRun + "/export");
  assert.equal(await evaluate("document.querySelector('#gitWorkbench').getAttribute('href')"), alpha.replace(/\/studio$/, "/git"));
  await click("#moreNav summary");
  await click("#impactWorkbench");
  await waitPage("location.pathname === " + literal(alpha.replace(/\/studio$/, "/git")) +
    " && document.querySelector('#impact')?.open && !!document.querySelector('#impactBase').value");
  await click("#impactForm button");
  await waitPage("document.querySelector('.impact-file')?.textContent.includes('config.json')");
  await click("#impact .close");
  await click(".brand");
  await waitPage("location.pathname === " + literal(alpha) + " && !!document.querySelector('#startResearch')");
  await navigateCatalog();
  const heldRun = await evaluate("fetch(" + literal(alpha + "/api/runs") + ",{method:'POST'," +
    "headers:{'Content-Type':'application/json'},body:JSON.stringify({question:'Held browser Git lookup',backend:'local'})})" +
    ".then(r=>r.json()).then(r=>r.id)");
  await evaluate("window.alphaView = new EventSource(" + literal(alpha + "/api/runs/" + heldRun + "/stream") + ")");
  await waitPage("window.alphaView?.readyState === EventSource.OPEN");
  const beta = await switchRepo("beta-repo");
  await releaseRepositoryRun();
  assert.notEqual(beta, alpha);
  assert.equal(await evaluate("typeof window.alphaView"), "undefined");
  await waitPage("fetch(" + literal(alpha + "/api/runs/" + heldRun) + ").then(r=>r.json()).then(r=>r.status==='completed')");
  assert.equal(await evaluate("document.querySelector('#view').textContent.includes('alpha Git 提交证据')"), false);
  assert.equal(await evaluate("fetch(" + literal(beta + "/api/runs/" + oldRun + "/events") + ").then(r=>r.status)"), 404);
  await checkInventory("beta-repo");
  const betaRun = await submit("beta Git 提交证据");
  assert.notEqual(betaRun, oldRun);
  await navigateCatalog();
  await send("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await waitPage("document.documentElement.clientWidth===390");
  assert.equal(await evaluate("document.documentElement.scrollWidth"),390);
  await clickButton(repo("alpha-repo"), "选择更新分支");
  await waitPage("(" + repo("alpha-repo") + ")?.querySelector('select')?.options.length === 2");
  await clickButton(repo("alpha-repo"), "替换 PAT");
  await evaluate("document.querySelector('#details input').value='qa-expired-pat'");
  await clickButton(card("#details"), "保存 PAT");
  await waitPage("!document.querySelector('#details').open");
  const published = await evaluate("(" + repo("alpha-repo") + ").querySelector('.repo-ref').textContent");
  await clickButton(repo("alpha-repo"), "拉取并更新");
  await waitPage("(" + repo("alpha-repo") + ")?.querySelector('[role=status]')?.textContent.includes('拉取失败')", 20000);
  assert.equal(await evaluate("(" + repo("alpha-repo") + ").querySelector('.repo-ref').textContent"), published);
  await switchRepo("alpha-repo");
  await waitPage("document.querySelector('#view').textContent.includes('alpha Git 提交证据')");
  assert.equal(await evaluate("document.querySelector('#view').textContent.includes('beta Git 提交证据')"), false);
  assert.deepEqual(errors, []);
  console.log("PASS repository management, two repository switches, scoped exports and mobile width");
}
