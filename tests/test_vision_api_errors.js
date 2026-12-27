const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("src/system/app/static/vision_setup.js", "utf8");
const start = source.indexOf("  async function readApiJson(response) {");
const end = source.indexOf("  function fileForm() {", start);
assert.ok(start >= 0 && end > start);
const readApiJson = vm.runInNewContext(`${source.slice(start, end)}; readApiJson;`, {URL});
const response = (status, path, body) => ({status, url: `http://127.0.0.1:8000${path}`, text: async () => body});

(async () => {
  for (const path of ["/api/vision-setup/inspect/start", "/api/vision-setup/run/start"]) {
    await assert.rejects(readApiJson(response(404, path, '{"detail":"Not Found"}')), (error) =>
      error.message.includes(path) && error.message.includes("python run_server.py") && error.message.includes("Ctrl+F5"));
  }
  const missingProfile = await readApiJson(response(404, "/api/vision-setup/inspect/start", '{"detail":"Không tìm thấy profile."}'));
  assert.equal(missingProfile.detail, "Không tìm thấy profile.");
  await assert.rejects(readApiJson(response(500, "/api/vision-setup/inspect/start", "Internal Server Error")), /HTTP 500 thay vì JSON/);
  const accepted = await readApiJson(response(202, "/api/vision-setup/inspect/start", '{"accepted":true,"status_url":"/state"}'));
  assert.equal(accepted.accepted, true);
  assert.equal(accepted.status_url, "/state");
  console.log("Vision API errors: 5 checks passed");
})().catch((error) => { console.error(error); process.exitCode = 1; });
