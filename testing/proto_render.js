// Renders a prototype offline and runs the extractor of references/change-sync-protocol.md §12 «A prototype» —
// read from the protocol itself, so the test checks the code the protocol shows. Used by design_snapshot_test.py
// when Playwright is installed, and by hand to make the fixtures' rows:
//   node testing/proto_render.js <prototype.html> <out.json> [<switch's visible text> ...]
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [, , file, out, ...clicks] = process.argv;
const proto = fs.readFileSync(path.join(__dirname, "..", "references", "change-sync-protocol.md"), "utf8");
const sec = proto.slice(proto.indexOf("**A prototype**"));
const m = sec.match(/```js\n([\s\S]*?)\n```/);
if (!m) { console.error("no extractor in §12"); process.exit(2); }
const EXTRACT = m[1];

(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await page.route("**/*", r => r.abort());               // offline: the prototype's own bytes only
  await page.setContent(fs.readFileSync(file, "utf8"), { waitUntil: "load" }).catch(() => {});
  for (const label of clicks) await page.getByRole("button", { name: label, exact: true }).first().click();
  await page.waitForTimeout(300);
  let rows = [];
  for (const f of page.frames()) rows = rows.concat(await f.evaluate(EXTRACT));
  fs.writeFileSync(out, JSON.stringify({ rows }, null, 1) + "\n");
  await browser.close();
})().catch(e => { console.error(e.message); process.exit(1); });
