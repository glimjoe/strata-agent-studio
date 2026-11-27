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
