const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class Element {
  constructor() { this.children = []; this.textContent = ""; this.classList = {toggle() {}}; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  addEventListener() {}
}
const nodes = new Map();
const document = {
  getElementById(id) { if (!nodes.has(id)) nodes.set(id, new Element()); return nodes.get(id); },
  createElement() { return new Element(); },
  dispatchEvent() {},
};
const window = {};
let revoked = 0;
vm.runInNewContext(fs.readFileSync("src/system/app/static/quan_sat_ket_qua.js", "utf8"), {
  window, document, Blob, URL: {createObjectURL() { return "blob:core-test"; }, revokeObjectURL() { revoked++; }},
});
const results = window.VisionResults;
results.reset();
results.renderCore({inspection_id: "core-1", report: {setup_id: "tray-1", quality: {đạt: true,
  số_đo: {alignment_diagnostics: {verified: true, stop_reason: "STABLE_VERIFIED_SOLUTION",
    selected_stage: 1, iteration_budget_used: 10, optimizer_score: .97,
    verification: {correlation: .98}, stages: [{stage: 1, stage_ms: 40,
      optimizer_score: .97, verification: {correlation: .98}, accepted: true}]}}},
  performance: {processing_ms: 12, stage_ms: {alignment: 7}}, pockets: [{pocket_id: "p1", state: "CAN_XAC_NHAN"}]}});
const core = document.getElementById("inspection-summary");
const initial = core.children;
function allText(node) { return [node.textContent, ...node.children.map(allText)].join(" "); }
assert.ok(allText(core).includes("Kiểm chứng căn chỉnh"));
assert.ok(allText(core).includes("0.980000"));
assert.ok(allText(core).includes("không phải số vòng thực"));
results.renderAuxiliary({status: "PERSISTING", evidence_saved: false});
results.renderDiagnostics({status: "FAILED", detail: "Disk slow"});
results.renderAI({status: "TIMED_OUT"});
results.renderPreview({status: "READY", images: [{name: "mask", url: "mask.png"}]});
assert.strictEqual(core.children, initial, "Auxiliary updates must not rerender core");
assert.equal(document.getElementById("inspection-core-gallery").children.length, 1);
assert.equal(document.getElementById("inspection-gallery").children.length, 0);
results.reset();
assert.equal(revoked, 1, "Core download URLs must be released");
console.log("Result presentation: 7 checks passed");
