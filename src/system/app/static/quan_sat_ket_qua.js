/* Presentation only: never computes verdicts or waits for auxiliary jobs. */
(() => {
  const $ = (id) => document.getElementById(id);
  const coreUrls = new Map();
  const number = (value, digits = 3) => Number.isFinite(value) ? value.toFixed(digits) : "—";

  function table(title, headings, rows) {
    const panel = document.createElement("section"); panel.className = "memory-panel";
    const h = document.createElement("h3"); h.textContent = title; panel.append(h);
    const grid = document.createElement("table");
    if (headings.length) {
      const header = document.createElement("tr");
      headings.forEach((text) => { const cell = document.createElement("th"); cell.textContent = text; header.append(cell); });
      grid.append(header);
    }
    rows.forEach((values) => {
      const row = document.createElement("tr");
      values.forEach((value) => { const cell = document.createElement("td"); cell.textContent = String(value ?? "—"); row.append(cell); });
      grid.append(row);
    });
    panel.append(grid); return panel;
  }

  function renderCore(data, rootId = "inspection-summary", downloadId = "inspection-core-json-link") {
    const report = data.report, root = $(rootId); root.replaceChildren();
    const rows = [["Kiểm tra", data.inspection_id], ["Khay", report.tray_id || report.setup_id],
      ["Chất lượng", report.quality?.đạt === false ? "KHÔNG ĐỦ ĐỂ ĐO" : "ĐẠT CỔNG THỬ NGHIỆM"],
      ["Kết luận", report.summary?.needs_review ? "CẦN XÁC NHẬN" : report.summary?.has_known_defect ? "CÓ BẤT THƯỜNG" : "XEM TỪNG HỐC"],
      ["Thời gian lõi", `${number(report.performance?.processing_ms, 1)} ms`],
      ["Browser chờ lõi", `${number(data.client_timing?.browser_wait_ms, 1)} ms`],
      ["Cảnh báo", [...(report.quality?.lý_do || []), ...(report.quality?.cảnh_báo || [])].join(", ") || "—"]];
    rows.forEach(([label, value]) => {
      const node = document.createElement("div"); node.className = "metric";
      const title = document.createElement("strong"); title.textContent = `${label}: `;
      const text = document.createElement("span"); text.textContent = value; node.append(title, text); root.append(node);
    });
    root.append(table("Theo hốc", ["Hốc", "Trạng thái", "Pixel lõi", "Ngang / mẫu", "Dọc / mẫu", "Lệch ngang", "Lệch dọc", "Lý do"],
      (report.pockets || []).map((pocket) => [pocket.pocket_id, pocket.state, pocket.dense_changed_pixels,
        number(pocket.comparison?.tỷ_lệ_ngang_so_mẫu), number(pocket.comparison?.tỷ_lệ_dọc_so_mẫu),
        number(pocket.comparison?.lệch_tâm_ngang), number(pocket.comparison?.lệch_tâm_dọc), (pocket.reasons || []).join(", ") || "—"])));
    const stages = report.performance?.stage_ms || {};
    root.append(table("Thời gian từng bước lõi", ["Bước", "ms"],
      Object.entries(stages).sort((a, b) => b[1] - a[1]).map(([name, value]) => [name, number(value, 1)])));
    const alignment = report.quality?.số_đo?.alignment_diagnostics;
    if (alignment) {
      root.append(table("Kiểm chứng căn chỉnh", ["Trường", "Giá trị"], [
        ["Ổn định và đã kiểm chứng", alignment.verified ? "CÓ" : "CHƯA — CẦN XÁC NHẬN"],
        ["Lý do dừng", alignment.stop_reason], ["Chặng được chọn", alignment.selected_stage],
        ["Ngân sách vòng đã dùng (không phải số vòng thực)", alignment.iteration_budget_used],
        ["Điểm ECC gốc", number(alignment.optimizer_score, 6)],
        ["Tương quan nền giữ lại để kiểm chứng", number(alignment.verification?.correlation, 6)],
        ["Pixel nền tối ưu / kiểm chứng", `${alignment.fit_pixels ?? "—"} / ${alignment.held_out_pixels ?? "—"}`],
      ]));
      root.append(table("Các chặng căn chỉnh", ["Chặng", "ms", "ECC", "Nền kiểm chứng", "Dịch góc / chặng trước (px)", "Qua cổng"],
        (alignment.stages || []).map((stage) => [stage.stage, number(stage.stage_ms, 1),
          number(stage.optimizer_score, 6), number(stage.verification?.correlation, 6),
          number(stage.maximum_corner_shift_from_previous_px), stage.accepted ? "CÓ" : "KHÔNG"])));
    }
    if (coreUrls.has(rootId)) URL.revokeObjectURL(coreUrls.get(rootId));
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type: "application/json"}));
    coreUrls.set(rootId, url);
    $(downloadId).href = url;
    $(downloadId).download = `core_${data.inspection_id}.json`;
  }

  function renderTrace(data) {
    const root = $("inspection-request-trace"); root.replaceChildren();
    const report = data.report;
    root.append(table("Đầu vào / service", ["Trường", "Giá trị"], [
      ["Request", data.request_id], ["Profile revision", report.profile_revision],
      ["Algorithm", report.algorithm_revision], ["Cache", report.trace?.cache_hit ? "HIT" : "MISS"],
      ["Camera / frame", `${report.camera_id || "—"} / ${report.frame_id || "—"}`],
      ["Nguồn", report.source_kind], ["Khả năng đo", JSON.stringify(report.task_observability || {})],
      ...Object.entries(report.trace?.server_stage_ms || {}).map(([name, ms]) => [name, `${number(ms, 1)} ms`]),
    ]));
  }

  function renderAuxiliary(state) {
    const node = $("inspection-aux-status");
    node.textContent = `Bằng chứng: ${state.status} · ${state.evidence_saved ? "đã lưu" : "chưa xác nhận lưu"}${state.detail ? ` · ${state.detail}` : ""}${state.timing ? ` · lưu/dispatch ${number(state.timing.persistence_and_dispatch_ms, 1)} ms · tới bằng chứng ${number(state.timing.request_to_evidence_ms, 1)} ms` : ""}`;
    node.className = `status ${state.status === "FAILED" ? "error" : ""}`;
    const link = $("inspection-json-link");
    link.classList.toggle("hidden", !state.evidence_saved);
    if (state.evidence_saved) link.href = state.result_url;
  }

  function renderGallery(images, rootId) {
    const gallery = $(rootId); gallery.replaceChildren();
    (images || []).forEach((image) => {
      const figure = document.createElement("figure"); figure.className = "gallery-item";
      const img = document.createElement("img"); img.src = image.url; img.loading = "lazy"; img.decoding = "async"; img.alt = image.name;
      const caption = document.createElement("figcaption"); caption.textContent = image.name;
      figure.append(img, caption);
      figure.addEventListener("click", () => document.dispatchEvent(new CustomEvent("vision:open-image", {detail: image})));
      gallery.append(figure);
    });
  }

  function renderDiagnostics(state) {
    const node = $("inspection-debug-status");
    node.textContent = `Ảnh chi tiết: ${state.status}${state.detail ? ` · ${state.detail}` : ""}${state.render_ms != null ? ` · render ${number(state.render_ms, 1)} ms` : ""}`;
    node.className = `status ${state.status === "FAILED" ? "error" : ""}`;
    renderGallery(state.images, "inspection-gallery");
  }

  function renderPreview(state) {
    $("inspection-preview-status").textContent = `Ảnh lõi: ${state.status}`;
    renderGallery(state.images, "inspection-core-gallery");
  }

  function renderAI(state) {
    $("inspection-ai-status").textContent = `AI quan sát: ${state.status || state.mode || "—"} · không đổi kết luận lõi`;
  }

  function reset() {
    if (coreUrls.has("inspection-summary")) {
      URL.revokeObjectURL(coreUrls.get("inspection-summary")); coreUrls.delete("inspection-summary");
    }
    ["inspection-summary", "inspection-request-trace", "inspection-gallery", "inspection-core-gallery"].forEach((id) => $(id).replaceChildren());
    renderAuxiliary({status: "WAITING_FOR_CORE", evidence_saved: false});
    renderDiagnostics({status: "WAITING_FOR_CORE"}); renderAI({status: "WAITING_FOR_CORE"});
    renderPreview({status: "WAITING_FOR_CORE"});
  }
  window.VisionResults = {renderCore, renderTrace, renderAuxiliary, renderDiagnostics, renderPreview, renderAI, reset};
})();
