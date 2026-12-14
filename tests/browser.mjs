// Optional end-to-end test. Node 22+ and Chrome are used only for this check.
import {providerBrowser} from "./provider-browser.mjs";
import {replayBrowser} from "./replay-browser.mjs";
import {studioBrowser} from "./studio-browser.mjs";
import {repositoryBrowser} from "./repository-browser.mjs";
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {mkdtemp, mkdir, readFile, readdir, rm, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const tmp = await mkdtemp(join(tmpdir(), "strata-browser-"));
const chrome = process.env.CHROME_BIN || (process.platform === "darwin" ?
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" : "google-chrome");
const children = [];
let socket;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function until(f, description, ms=12000) {
  const deadline = Date.now()+ms;
  do {
    const result = await f();
    if (result) return result;
    await sleep(60);
  } while (Date.now()<deadline);
  throw new Error("Timed out: " + description);
}
function start(command, args) {
  const child = spawn(command,args,{cwd:root,stdio:["ignore","pipe","pipe"]});
  let output="";
  const append = data => {output=(output+data.toString()).slice(-32000);};
  child.stdout.on("data",append); child.stderr.on("data",append);
  child.on("error", err=>append(err.message));
  children.push(child);
  return () => output;
}

try {
  const studio=process.argv[2]==="--studio", replay=process.argv[2]==="--replay",
    repositories=process.argv[2]==="--repositories", providers=process.argv[2]==="--providers";
  let url, repositoryUrls, releaseRepositoryRun, gateway;
  if(replay && process.argv[3]) url=process.argv[3];
  else if(replay) {
    const log=start("python3",["-u","-m","http.server","0","--bind","127.0.0.1","--directory","docs"]);
    url=await until(()=>{const m=log().match(/port (\d+)/);return m?"http://127.0.0.1:"+m[1]:null;},"replay server");
  }else if(providers){
    const log = start(process.env.PYTHON || join(root,".venv/bin/python"), [
      "-B", "-c", "import runpy; runpy.run_path('tests/model_fixture.py', run_name='__main__')", tmp]);
    gateway = await until(()=>log().match(/MODEL_GATEWAY=(http:\/\/127\.0\.0\.1:\d+)/)?.[1], "model fixture");
    url = await until(()=>log().match(/^http:\/\/127\.0\.0\.1:\d+$/m)?.[0], "model Studio");
  }else if(repositories){
    const log = start(process.env.PYTHON || join(root,".venv/bin/python"), [
      "-B", "-c", "import runpy; runpy.run_path('tests/repository_fixture.py', run_name='__main__')",
      join(tmp,"repositories"),
    ]);
    const fixture = await until(()=>log().split("\n").find(line=>line.startsWith('{"urls":')),"Git HTTP fixture");
    repositoryUrls = JSON.parse(fixture).urls;
    releaseRepositoryRun = () => writeFile(join(tmp,"repositories","release-browser-run"), "");
    url = await until(()=>log().match(/^http:\/\/127\.0\.0\.1:\d+$/m)?.[0],"repository Studio server");
  }else{
    const serverLog = start(process.env.PYTHON || (studio ? join(root,".venv/bin/python") : "python3"),
      ["-B","strata.py","--state",join(tmp,"data"),...(studio?["studio","--key-file",join(tmp,"unused")]:["demo"]),"--port","0"]);
    url = await until(()=>serverLog().match(/http:\/\/127\.0\.0\.1:\d+/)?.[0],"web server");
  }
  const browserLog = start(chrome,["--headless=new","--remote-debugging-port=0","--remote-debugging-address=127.0.0.1",
    "--user-data-dir="+join(tmp,"chrome"),"--disable-background-networking","--disable-component-update",
    "--disable-sync","--disable-default-apps","--no-first-run","about:blank"]);
  const ws = await until(()=>browserLog().match(/DevTools listening on (ws:\/\/\S+)/)?.[1],"headless browser");
  const tabs = await (await fetch(new URL("/json/list",ws.replace("ws:","http:")))).json();
  socket = new WebSocket(tabs.find(t=>t.type==="page").webSocketDebuggerUrl);
  await once(socket,"open");
  const pending = new Map(), errors=[];
  let id = 0;
  socket.onmessage = e => {
    const msg = JSON.parse(e.data);
    if (msg.method==="Runtime.exceptionThrown") errors.push(msg.params.exceptionDetails.text);
    if (!pending.has(msg.id)) return;
    const {resolve,reject} = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(msg.error.message)); else resolve(msg.result);
  };
  function send(method,params={}) {
    const seq=++id;
    return new Promise((resolve,reject)=>{
      pending.set(seq,{resolve,reject});
      socket.send(JSON.stringify({id:seq,method,params}));
    });
  }
  async function evaluate(expression) {
    const result=await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
    if(result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
    return result.result.value;
  }
  const waitPage = (expr, ms) => until(()=>evaluate(expr),expr,ms);
  const click = s => evaluate("document.querySelector("+JSON.stringify(s)+").click()");
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride",{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  await send("Page.navigate",{url});
  if(providers){await providerBrowser({send,evaluate,waitPage,click,gateway,errors});}
  else if(replay){await replayBrowser({send,evaluate,waitPage,click,errors});}
  else if(studio){await studioBrowser({send,evaluate,waitPage,click,errors});}
  else if(repositories){await repositoryBrowser({send,evaluate,waitPage,click,errors,repositoryUrls,releaseRepositoryRun});}
  else{
  await waitPage("document.querySelector('#changes')?.children.length === 3");
  assert.equal(await evaluate("document.querySelector('#trajectory').textContent"),"60 → 5 → 60 → 5");
  assert.equal(await evaluate("document.querySelector('#snapshots').children.length"),9);
  if (process.argv[2]) {
    const frame = await send("Page.captureScreenshot",{format:"png",fromSurface:true});
    await writeFile(process.argv[2],Buffer.from(frame.data,"base64"));
  }
  await click("#changes button:nth-child(2)");
  assert.equal(await evaluate("document.querySelector('#evidenceId').textContent"),"E6");
  const downloads=join(tmp,"downloads");
  await mkdir(downloads);
  await send("Browser.setDownloadBehavior",{behavior:"allow",downloadPath:downloads});
  await click("#export");
  const filename=await until(async()=>(await readdir(downloads)).find(p=>p.endsWith(".md")),"Markdown download");
  assert.match(await readFile(join(downloads,filename),"utf8"),/\[E5\] → \[E6\]/);
  console.log("PASS seeded evidence, snapshot selection and exported report");

  await click("#openImpact");
  await waitPage("document.querySelector('#impactChoices')?.options.length === 10");
  await evaluate("document.querySelector('#impactBase').value=document.querySelector('#impactChoices').lastChild.value;" +
    "document.querySelector('#impactHead').value='分支 · main'");
  await click("#impactForm button");
  await waitPage("document.querySelectorAll('.impact-file').length === 3");
  assert.match(await evaluate("document.querySelector('.impact-file pre').textContent"), /A L3 .*cold_ttl_seconds.*60/);
  await click("#impactResult .section-head button");
  const report = await until(async()=>(await readdir(downloads)).find(p=>p.startsWith("impact-") && p.endsWith(".md")), "impact report");
  assert.match(await readFile(join(downloads, report), "utf8"), /config\/cache.json[\s\S]*B L3 .*cold_ttl_seconds.*5[\s\S]*缺省配置/);
  await click(".impact-file button");
  await waitPage("document.querySelector('#compareMessage').textContent === '两端不同'");
  assert.equal(await evaluate("document.querySelector('#comparePath').value"), "config/cache.json");
  await click("#compare .close");
  await evaluate("document.querySelector('#impactResult select').value='src';" +
    "document.querySelector('#impactResult select').dispatchEvent(new Event('change'))");
  assert.equal(await evaluate("document.querySelectorAll('.impact-file').length"), 1);
  assert.match(await evaluate("document.querySelector('.impact-file').textContent"), /serve_stale/);
  await evaluate("document.querySelector('#impactHead').dispatchEvent(new Event('input',{bubbles:true}))");
  assert.equal(await evaluate("document.querySelector('#impactResult').textContent"), "");
  await click("#impact .close");
  console.log("PASS version impact, pinned snapshots, module filter and Markdown");

  await click("#newRun");
  await click("#samples button:nth-child(2)");
  await click("#form button[type=submit]");
  await waitPage("document.querySelector('#status').textContent === '调查中'");
  await click("#controls button");
  await waitPage("document.querySelector('#controls').textContent.includes('单步执行')");
  await sleep(350);
  const before=await evaluate("document.querySelector('#events').children.length");
  await click("#controls button");
  await waitPage("document.querySelector('#events').children.length === "+(before+1));
  await send("Page.reload");
  await waitPage("document.querySelector('#controls')?.textContent.includes('单步执行')");
  assert.equal(await evaluate("document.querySelector('#events').children.length"),before+1);
  await click("#controls .primary");
  await waitPage("document.querySelector('#status').textContent === '调查完成'");
  assert.equal(await evaluate("document.querySelector('#trajectory').textContent"),"900 → 1200");
  console.log("PASS new investigation, pause, single step, reload and resume");

  await click("#newRun");
  await evaluate("document.querySelector('#prompt').value='查 enabled'");
  await click("#form button[type=submit]");
  await waitPage("!!document.querySelector('#controls select')");
  assert.equal(await evaluate("document.querySelector('#controls select').length"),2);
  await click("#controls .primary");
  await waitPage("document.querySelector('#status').textContent === '调查完成'");
  await click("#history");
  await waitPage("document.querySelector('#archive').open");
  await click("#archiveList button:last-child");
  await waitPage("document.querySelector('#changes').children.length === 3");
  await send("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await waitPage("document.documentElement.clientWidth===390");
  assert.equal(await evaluate("document.documentElement.scrollWidth"),390);
  await click("#openImpact");
  await waitPage("document.querySelector('#impactChoices')?.options.length === 10");
  await click("#impactForm button");
  await waitPage("!!document.querySelector('.impact-file')");
  assert.ok(await evaluate("document.querySelector('#impact').scrollWidth <= document.querySelector('#impact').clientWidth"));
  await click("#impact .close");
  await click("#openCompare");
  await waitPage("document.querySelector('#commitChoices')?.options.length === 9");
  await evaluate(`(() => {
    const options = document.querySelector('#commitChoices').options;
    document.querySelector('#compareBase').value = options[5].value;
    document.querySelector('#compareHead').value = options[0].value;
    document.querySelector('#comparePath').value = 'config/cache.json';
    document.querySelector('#comparePointer').value = '/cache/cold_ttl_seconds';
  })()`);
  await click("#compareForm button");
  await waitPage("document.querySelectorAll('#compareResult .compare-side').length === 2");
  assert.equal(await evaluate("document.querySelector('#compareMessage').textContent"), "两端相同");
  assert.equal(await evaluate("document.querySelector('#compareResult strong').textContent"), "5（数值）");
  await click("#compareResult summary");
  assert.ok(await evaluate("document.querySelector('#compareResult pre').textContent.includes('cold_ttl_seconds')"));
  assert.equal(await evaluate("document.querySelector('#compare').scrollWidth <= document.querySelector('#compare').clientWidth"), true);
  assert.deepEqual(errors,[]);
  console.log("PASS ambiguity confirmation, history, mobile width and zero JS exceptions");
  }
} finally {
  socket?.close();
  await Promise.all(children.map(async child=>{
    if(child.exitCode===null && child.signalCode===null && child.pid) {
      const exit=once(child,"exit"); child.kill("SIGTERM"); await exit;
    }
  }));
  await rm(tmp,{recursive:true,force:true,maxRetries:3});
}
