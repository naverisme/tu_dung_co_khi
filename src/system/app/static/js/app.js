const $ = (id) => document.getElementById(id);
const state = { file: null, referenceFile: null, trays: new Map(), customSlots: [], rims: [], drawing: [], baselineImage: null };

function updateRunAvailability() {
  $("runButton").disabled = !state.file || !state.referenceFile || !state.trays.size;
}

function setConnection(message, mode = "ready") {
  const element = $("connectionState");
  element.textContent = message;
  element.dataset.mode = mode;
}
function text(id, value) { $(id).textContent = value ?? "--"; }
function percent(value) { return value == null ? "--" : `${(Number(value) * 100).toFixed(1)}%`; }
function slotTone(slot) {
  if (["OCCUPIED", "VACANT"].includes(slot.state)) return "ok";
  if (["TILTED", "TILTED_MISALIGNED"].includes(slot.state)) return "hazard";
  return "warning";
}
function addCell(row, content, className = "") {
  const cell = document.createElement("td");
  cell.textContent = content ?? "--";
  if (className) cell.className = className;
  row.appendChild(cell);
}
function renderSlots(slots, referenceSlots = []) {
  const body = $("slotsBody");
  body.replaceChildren();
  if (!slots.length) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 8;
    cell.textContent = "Chưa có phán quyết từng hốc: phiên này chỉ quan sát foreground và đang yêu cầu kiểm duyệt.";
    row.appendChild(cell); body.appendChild(row);
    return;
  }
  const referenceBySlot = new Map(referenceSlots.map((slot) => [slot.slot_index, slot]));
  slots.forEach((slot) => {
    const row = document.createElement("tr");
    const contour = slot.contour_metrics || {};
    const identity = slot.identity_metrics || {};
    const reference = referenceBySlot.get(slot.slot_index);
    const state = reference?.state || slot.state;
    addCell(row, `#${slot.slot_index}`);
    addCell(row, state, `state state--${slotTone({ state })}`);
    addCell(row, slot.expected_sku || "--");
    addCell(row, identity.matched_sku || "Không kết luận");
    addCell(row, `Lọt ${percent(reference?.containment_ratio ?? contour.containment_ratio)} · In-band ${percent(contour.in_band_ratio)}`);
    addCell(row, `Tràn ${percent(reference?.spillover_ratio ?? contour.spillover_ratio)} · ${contour.max_spillover_px ?? "--"} px · Lệch ${reference?.angle_deviation_deg ?? contour.tilt_angle_deg ?? "--"}°`);
    addCell(row, `Tổng ${percent(identity.similarity_score)} · Hình ${percent(identity.geometric_similarity)} · Vector ${percent(identity.ai_similarity)}`);
    addCell(row, slot.error_message || "Không có lỗi được báo cáo.");
    body.appendChild(row);
  });
}
function renderForensics(logs) {
  const list = $("forensicsList");
  list.replaceChildren();
  text("forensicsCount", `${logs.length} sự kiện do lõi trả về`);
  if (!logs.length) {
    const empty = document.createElement("p");
    empty.className = "no-events";
    empty.textContent = "Không có sự kiện cần truy vết trong lần kiểm định này.";
    list.appendChild(empty);
    return;
  }
  logs.forEach((log) => {
    const item = document.createElement("article");
    item.className = "forensic-item";
    const title = document.createElement("strong");
    title.textContent = `${log.ticket_id || "NO_TICKET"} · Hốc #${log.slot_index ?? "--"} · ${log.violation_name || "VIOLATION"}`;
    const detail = document.createElement("p");
    detail.textContent = log.description || "Không có mô tả từ lõi.";
    item.append(title, detail);
    list.appendChild(item);
  });
}
function renderResult(data) {
  $("emptyState").hidden = true;
  $("resultContent").hidden = false;
  const verdict = data.verdict || "--";
  text("verdictValue", verdict);
  $("verdictValue").dataset.status = verdict;
  text("statusMessage", data.status_message || "Không có thông điệp từ lõi.");
  text("severityValue", data.violation_severity || "--");
  const tray = state.trays.get(data.tray_id);
  text("runMetadata", `${data.sample_filename || "Ảnh tải lên"} · ${tray?.label || `Khay ${data.tray_id || "--"}`} · ${data.execution_time_ms ?? "--"} ms`);
  const observationOnly = data.verdict === "REVIEW_REQUIRED";
  text("quantityValue", observationOnly ? "CHƯA KẾT LUẬN" : `${data.detected_occupied ?? 0} có vật / ${data.detected_vacant ?? 0} trống`);
  text("quantityDetail", observationOnly ? "Không dùng số lượng từ pipeline legacy trong phiên quan sát." : `Sức chứa cấu hình: ${data.nominal_capacity ?? "--"} · Hốc không hợp lệ: ${data.invalid_count ?? "--"}`);
  const hardware = data.layer_5_modbus_and_forensics || {};
  const canRotate = hardware.coil_00004_carousel_allowed;
  text("rotationValue", canRotate ? "CÓ THỂ QUAY" : "KHÓA QUAY");
  $("rotationValue").dataset.safe = String(Boolean(canRotate));
  text("rotationDetail", `Mã lỗi lõi: ${hardware.register_30002_error_code ?? "--"}. Đây là kết quả model, không phải xác nhận PLC trực tiếp.`);
  const images = data.images || {};
  const referenceComparison = data.layer_4_reference_comparison;
  const notice = $("referenceComparisonNotice");
  if (referenceComparison) {
    notice.hidden = false;
    const global = referenceComparison.global_object_extraction || {};
    const quality = global.usable ? "đủ điều kiện quan sát" : `cần review: ${(global.reasons || []).join(", ") || "không xác định"}`;
    notice.dataset.mode = referenceComparison.usable && global.usable ? "ok" : "warning";
    const geometry = referenceComparison.usable ? "Đối chiếu vị trí theo viền hốc đang hoạt động." : `Chưa đối chiếu vị trí: thiếu viền trong tại ${(referenceComparison.missing_geometry_slots || []).join(", ") || "--"}.`;
    notice.textContent = `Foreground thử nghiệm: ${(global.contours || []).length} contour đỏ từ ảnh hiện tại − baseline (${quality}). Đây chưa phải viền vật đã kiểm định. ${geometry}`;
  } else {
    notice.hidden = false;
    notice.dataset.mode = "warning";
    notice.textContent = "Không có ảnh baseline để tách viền vật.";
  }
  $("rawImage").src = images.raw_annotated || "";
  $("referenceImage").src = images.reference_rectified || "";
  $("rectifiedImage").src = images.rectified_topdown || "";
  $("contourImage").src = images.contour_overlay || "";
  $("cavityMaskImage").src = images.neon_mask || "";
  $("toolMaskImage").src = images.tool_mask || "";
  $("differenceMaskImage").src = images.reference_difference_mask || "";
  renderSlots(observationOnly ? [] : (data.layer_4_slots || []), referenceComparison?.slots || []);
  renderForensics(observationOnly ? [] : (hardware.forensic_logs || []));
}
async function runAudit() {
  const button = $("runButton");
  button.disabled = true;
  setConnection("Đang chạy kiểm định lõi…", "loading");
  try {
    const form = new FormData();
    if (!state.file || !state.referenceFile) throw new Error("Phải chọn cả ảnh baseline và ảnh kiểm định.");
    form.append("image", state.file);
    form.append("reference_image", state.referenceFile);
    const tray = state.trays.get($("traySelect").value);
    if (!tray) throw new Error("Phải chọn profile khay gốc trước khi kiểm định.");
    form.append("tray_id", tray.tray_id);
    form.append("expected_slot_count", String(expectedCount()));
    form.append("orientation", tray.orientation);
    const manual_override = state.rims.length === expectedCount();
    form.append("custom_slots_json", JSON.stringify(manual_override ? state.rims.map((rim) => rimBounds(rim.rim_contour)) : state.customSlots));
    form.append("rim_contours_json", JSON.stringify(manual_override ? state.rims : []));
    const response = await fetch("/api/audit/deep-telemetry", { method: "POST", body: form });
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.detail || "Không thể chạy kiểm định.");
    renderResult(data);
    setConnection("Đã nhận kết quả lõi", "ready");
  } catch (error) {
    setConnection(error.message || "Lỗi kết nối với lõi kiểm định.", "error");
  } finally { button.disabled = false; }
}
async function detectSlots() {
  if (!state.referenceFile) return;
  const button = $("detectSlotsButton");
  button.disabled = true;
  text("slotDetectionStatus", "Đang trích contour hốc từ baseline…");
  try {
    const tray = state.trays.get($("traySelect").value);
    const form = new FormData();
    form.append("image", state.referenceFile);
    form.append("tray_id", tray.tray_id);
    const response = await fetch("/api/setup/auto-detect-pockets", { method: "POST", body: form });
    const data = await response.json();
    if (!response.ok || !data.success) throw new Error(data.detail || "Không thể trích contour hốc.");
    const expected = Number($("slotCountInput").value);
    state.customSlots = data.pockets || [];
    state.rims = [];
    state.drawing = [];
    const list = $("slotDetectionList");
    list.replaceChildren();
    state.customSlots.forEach((slot, index) => {
      const item = document.createElement("span");
      item.textContent = `Đáy ${index + 1}: ${slot.width}×${slot.height}px`;
      list.appendChild(item);
    });
    list.hidden = false;
    text("slotDetectionStatus", state.customSlots.length === expected ? `Đã tách ${expected} viền trong từ biên vùng màu. Có thể chạy kiểm định hoặc vẽ đè khi cần.` : `Tách ${state.customSlots.length}/${expected} viền trong. Cần chỉnh baseline hoặc vẽ đè phần thiếu.`);
    openRimEditor(data.rectified_image);
  } catch (error) {
    state.customSlots = [];
    text("slotDetectionStatus", error.message || "Không thể trích contour hốc.");
  } finally {
    button.disabled = !state.referenceFile;
    updateRunAvailability();
  }
}
function rimBounds(points) {
  const xs = points.map(([x]) => x), ys = points.map(([, y]) => y);
  return { x1: Math.floor(Math.min(...xs)), y1: Math.floor(Math.min(...ys)), x2: Math.ceil(Math.max(...xs)), y2: Math.ceil(Math.max(...ys)) };
}
function strokePolygon(ctx, points, colour, closed = true) {
  if (!points.length) return;
  ctx.beginPath(); ctx.moveTo(...points[0]); points.slice(1).forEach((point) => ctx.lineTo(...point));
  if (closed && points.length > 2) ctx.closePath();
  ctx.strokeStyle = colour; ctx.lineWidth = 2; ctx.stroke();
  points.forEach((point) => { ctx.fillStyle = colour; ctx.beginPath(); ctx.arc(point[0], point[1], 3, 0, Math.PI * 2); ctx.fill(); });
}
function drawRimEditor() {
  const canvas = $("rimCanvas"), ctx = canvas.getContext("2d");
  if (!state.baselineImage) return;
  ctx.clearRect(0, 0, canvas.width, canvas.height); ctx.drawImage(state.baselineImage, 0, 0);
  state.customSlots.forEach((slot) => { strokePolygon(ctx, slot.polygon || [], "#ffbf4f"); strokePolygon(ctx, slot.polygon || [], "#65d69a"); });
  state.rims.forEach((rim, index) => { strokePolygon(ctx, rim.rim_contour, "#65d69a"); ctx.fillStyle = "#65d69a"; ctx.fillText(`#${index + 1}`, rim.rim_contour[0][0] + 5, rim.rim_contour[0][1] - 5); });
  strokePolygon(ctx, state.drawing, "#52d5e8", false);
  text("rimStatus", `Tự động: ${state.customSlots.length}/${Number($("slotCountInput").value)} · Vẽ đè: ${state.rims.length}/${Number($("slotCountInput").value)} · Điểm đang vẽ: ${state.drawing.length}`);
  updateRunAvailability();
}
function openRimEditor(dataUrl) {
  const image = new Image();
  image.onload = () => { state.baselineImage = image; const canvas = $("rimCanvas"); canvas.width = image.naturalWidth; canvas.height = image.naturalHeight; $("rimEditor").hidden = false; drawRimEditor(); };
  image.src = dataUrl;
}
function finishRim() {
  if (state.drawing.length < 3) { text("rimStatus", "Mỗi viền cần ít nhất ba điểm."); return; }
  if (state.rims.length >= Number($("slotCountInput").value)) { text("rimStatus", "Đã đủ số viền đã chọn; xóa viền để vẽ lại."); return; }
  state.rims.push({ slot_index: state.rims.length + 1, rim_contour: state.drawing }); state.drawing = []; drawRimEditor();
}
function updateTrayProfile() {
  const tray = state.trays.get($("traySelect").value);
  if (!tray) return;
  const mode = tray.custom_slots_json && tray.custom_slots_json !== "[]" ? "hốc tùy biến" : `hốc ${tray.orientation === "horizontal" ? "ngang" : "dọc"}`;
  text("trayProfile", `${tray.slot_count} hốc · ${mode} · Profile: ${tray.profile_json_path || "CSDL"}`);
}
async function loadTrayProfiles() {
  const select = $("traySelect");
  try {
    const response = await fetch("/api/system/state");
    const data = await response.json();
    if (!response.ok) throw new Error("Không thể tải danh sách khay.");
    select.replaceChildren();
    (data.trays || []).forEach((tray) => {
      const option = document.createElement("option");
      option.value = tray.tray_id;
      option.textContent = `${tray.tray_id} · ${tray.slot_count} hốc`;
      select.appendChild(option);
      state.trays.set(tray.tray_id, {
        ...tray,
        label: `${tray.tray_id} · ${tray.slot_count} hốc`,
        orientation: tray.orientation || "vertical",
      });
    });
    if (!state.trays.size) throw new Error("Chưa có profile khay được đăng ký.");
    select.disabled = false;
    updateTrayProfile();
    updateRunAvailability();
  } catch (error) {
    text("trayProfile", error.message || "Không thể tải profile khay.");
    setConnection("Không có profile khay hợp lệ", "error");
  }
}
$("imageInput").addEventListener("change", (event) => {
  state.file = event.target.files?.[0] || null;
  $("fileName").textContent = state.file ? `Đã chọn: ${state.file.name}` : "Bắt buộc: ảnh cần đánh giá.";
  updateRunAvailability();
});
$("referenceImageInput").addEventListener("change", (event) => {
  state.referenceFile = event.target.files?.[0] || null;
  state.customSlots = [];
  state.rims = [];
  state.drawing = [];
  $("rimEditor").hidden = true;
  $("referenceFileName").textContent = state.referenceFile ? `Baseline: ${state.referenceFile.name}` : "Bắt buộc: ảnh khay trống, cùng camera và cùng độ phân giải.";
  $("detectSlotsButton").disabled = !state.referenceFile;
  text("slotDetectionStatus", state.referenceFile ? "Bấm “Tách viền từ màu” để lấy viền trong tự động." : "Chọn baseline trước.");
  updateRunAvailability();
});
$("traySelect").addEventListener("change", updateTrayProfile);
$("slotCountInput").addEventListener("input", () => { if (state.rims.length > Number($("slotCountInput").value)) state.rims = state.rims.slice(0, Number($("slotCountInput").value)); drawRimEditor(); });
$("detectSlotsButton").addEventListener("click", detectSlots);
$("runButton").addEventListener("click", runAudit);
$("finishRimButton").addEventListener("click", finishRim);
$("undoRimPointButton").addEventListener("click", () => { state.drawing.pop(); drawRimEditor(); });
$("clearRimsButton").addEventListener("click", () => { state.rims = []; state.drawing = []; drawRimEditor(); });
$("rimCanvas").addEventListener("click", (event) => {
  if (!state.baselineImage || state.rims.length >= Number($("slotCountInput").value)) return;
  const rect = event.currentTarget.getBoundingClientRect();
  state.drawing.push([Math.round((event.clientX - rect.left) * event.currentTarget.width / rect.width), Math.round((event.clientY - rect.top) * event.currentTarget.height / rect.height)]);
  drawRimEditor();
});
$("rimCanvas").addEventListener("dblclick", (event) => { event.preventDefault(); finishRim(); });
loadTrayProfiles();
