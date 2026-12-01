import assert from "node:assert/strict";
export async function replayBrowser({
  send,
  evaluate,
  waitPage,
  click,
  errors,
}) {
  await waitPage("document.querySelectorAll('#cases button').length===3");
  for (const id of ["git", "policy", "trip"]) {
    await click("button[data-id=" + id + "]");
    await waitPage(
      "document.querySelector('button[data-id=" +
        id +
        "]').getAttribute('aria-pressed')==='true'",
    );
    assert.equal(await evaluate("document.querySelector('#process').open"), false);
    const selected = await evaluate(`fetch('replays.json').then(r => r.json()).then(rows => rows.find(r => r.id === ${JSON.stringify(id)}))`);
    assert.equal(await evaluate("document.querySelector('#answer').innerText"), selected.summary);
    assert.deepEqual(await evaluate("[...document.querySelectorAll('#links a')].map(a => a.href)"), selected.links.map(([, url]) => url));
    await click("#raw summary");
    assert.equal(await evaluate("document.querySelector('#outcome').innerText"), selected.outcome);
    await click("#process > summary");
    await click("#next");
    await waitPage("document.querySelector('#step').value==='1'");
    await click("#play");
    await waitPage("Number(document.querySelector('#step').value)>1");
    await click("#play");
    assert.ok(
      await evaluate(
        "document.querySelector('#outcome').textContent.length>20",
      ),
    );
  }
  await send("Emulation.setDeviceMetricsOverride", {
    width: 390,
    height: 844,
    deviceScaleFactor: 1,
    mobile: true,
  });
  assert.equal(await evaluate("document.documentElement.scrollWidth"), 390);
  assert.deepEqual(errors, []);
  console.log(
    "PASS public replay: three artifacts, step selection, playback and mobile layout",
  );
}
