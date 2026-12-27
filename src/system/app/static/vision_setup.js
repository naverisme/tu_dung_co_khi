(() => {
  const $ = (id) => document.getElementById(id);
  const state = {
    emptyFile: null, occupiedFile: null, emptyCorners: [], occupiedCorners: [],
    emptyImage: null, occupiedImage: null, emptyRectified: null, occupiedRectified: null,
    pockets: [], currentPolygon: [], rectifiedSize: null, manualOccupiedSelection: false,
    occupiedPredictedCorners: [], occupiedCornerConfirmed: [],
    lastRunId: null, setupId: null, inspectionFile: null, inspectionImage: null, inspectionCorners: [],
    inspectionCornerConfirmed: [], automaticCornersAccepted: false,
    manualInspectionSelection: false, inspectionReferenceVersion: 0,
    inspectionInputToken: null, profileRevision: null, inspectionRequestId: null, activeInspectionId: null,
    inspectionRunVersion: 0, inspectionBusy: false,
    setupBusy: false, setupRequestId: null, setupSubmissionKey: null,
  };
  const emptyCanvas = $("empty-source"), occupiedCanvas = $("occupied-source"), pocketCanvas = $("pocket-canvas");
  const cornerNames = ["TL", "TR", "BR", "BL"];

  function selectedCorner(canvas) {
    const name = canvas.id === "empty-source" ? "empty" : canvas.id === "occupied-source" ? "occupied" : "inspection";
    const index = Number($(`${name}-corner-edit`).value);
    if (!Number.isInteger(index)) return null;
    const points = name === "empty" ? state.emptyCorners : name === "occupied" ? state.occupiedCorners : state.inspectionCorners;
    return points[index] || null;
  }
  function centerCornerInViewport(canvas, point) {
    if (!point) return;
    const viewport = canvas.parentElement;
    viewport.scrollLeft = point[0] * canvas.clientWidth / canvas.width - viewport.clientWidth / 2;
    viewport.scrollTop = point[1] * canvas.clientHeight / canvas.height - viewport.clientHeight / 2;
  }
  function setCanvasZoom(canvas, zoom) {
    const viewport = canvas.parentElement;
    const centerX = (viewport.scrollLeft + viewport.clientWidth / 2) / Math.max(1, viewport.scrollWidth);
    const centerY = (viewport.scrollTop + viewport.clientHeight / 2) / Math.max(1, viewport.scrollHeight);
    canvas.style.width = `${zoom * 100}%`;
    requestAnimationFrame(() => {
      const point = selectedCorner(canvas);
      if (point) centerCornerInViewport(canvas, point);
      else {
        viewport.scrollLeft = centerX * viewport.scrollWidth - viewport.clientWidth / 2;
        viewport.scrollTop = centerY * viewport.scrollHeight - viewport.clientHeight / 2;
      }
    });
  }
  for (const [name, canvas] of [["empty", emptyCanvas], ["occupied", occupiedCanvas], ["inspection", $("inspection-source")]]) {
    $(`${name}-zoom`).addEventListener("change", (event) => setCanvasZoom(canvas, Number(event.target.value)));
    $(`${name}-corner-edit`).addEventListener("change", () => centerCornerInViewport(canvas, selectedCorner(canvas)));
    canvas.addEventListener("keydown", (event) => {
      const moves = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      const move = moves[event.key];
      if (!move || (name === "occupied" && !state.manualOccupiedSelection)
          || (name === "inspection" && !state.manualInspectionSelection)) return;
      const points = name === "empty" ? state.emptyCorners : name === "occupied" ? state.occupiedCorners : state.inspectionCorners;
      const edit = $(`${name}-corner-edit`).value;
      const index = edit === "next" ? points.length - 1 : Number(edit);
      if (index < 0 || index >= points.length) return;
      event.preventDefault();
      const step = event.shiftKey ? 10 : 1;
      points[index] = [Math.max(0, Math.min(canvas.width - 1, points[index][0] + move[0] * step)),
                       Math.max(0, Math.min(canvas.height - 1, points[index][1] + move[1] * step))];
      if (name === "occupied") state.occupiedCornerConfirmed[index] = true;
      if (name === "inspection") state.inspectionCornerConfirmed[index] = true;
      if (name === "inspection") drawInspection();
      else { drawSource(canvas, name === "empty" ? state.emptyImage : state.occupiedImage, points, name); refreshReady(); }
    });
  }

  function setStatus(id, text, kind = "") {
    const node = $(id); node.textContent = text; node.className = `status ${kind}`.trim();
  }
  function invalidateRectification() {
    state.emptyRectified = null; state.occupiedRectified = null; state.rectifiedSize = null;
    state.pockets = []; state.currentPolygon = [];
    $("pocket-section").classList.remove("active"); $("results-section").classList.add("hidden");
    $("add-pocket").disabled = true; $("undo-point").disabled = true; $("remove-pocket").disabled = true; $("run-button").disabled = true;
    pocketCanvas.getContext("2d").clearRect(0, 0, pocketCanvas.width, pocketCanvas.height);
    renderPocketList();
  }
  function drawSource(canvas, image, points, title) {
    if (!image) return;
    const ctx = canvas.getContext("2d");
    canvas.width = image.naturalWidth; canvas.height = image.naturalHeight;
    ctx.drawImage(image, 0, 0);
    points.forEach((point, index) => {
      const confirmed = canvas.id === "empty-source" ? true
        : canvas.id === "occupied-source" && state.manualOccupiedSelection ? !!state.occupiedCornerConfirmed[index]
          : canvas.id === "inspection-source" && state.manualInspectionSelection ? !!state.inspectionCornerConfirmed[index]
            : false;
      const marker = confirmed ? "#45ecb3" : "#ffb02e";
      const radius = Math.max(4, canvas.width / 420);
      ctx.beginPath(); ctx.arc(point[0], point[1], radius, 0, Math.PI * 2);
      ctx.strokeStyle = marker; ctx.lineWidth = Math.max(1.5, canvas.width / 1500); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(point[0] - radius * 1.6, point[1]); ctx.lineTo(point[0] + radius * 1.6, point[1]);
      ctx.moveTo(point[0], point[1] - radius * 1.6); ctx.lineTo(point[0], point[1] + radius * 1.6); ctx.stroke();
      ctx.font = `bold ${Math.max(14, canvas.width / 140)}px sans-serif`;
      ctx.lineWidth = Math.max(2, canvas.width / 1300); ctx.strokeStyle = "#101820";
      ctx.strokeText(cornerNames[index], point[0] + radius * 2, point[1] - radius * 2);
      ctx.fillStyle = marker; ctx.fillText(cornerNames[index], point[0] + radius * 2, point[1] - radius * 2);
    });
    if (points.length === 4) {
      ctx.beginPath(); ctx.moveTo(...points[0]); points.slice(1).forEach((point) => ctx.lineTo(...point)); ctx.closePath();
      ctx.strokeStyle = "#f8d64e"; ctx.lineWidth = Math.max(2, canvas.width / 600); ctx.stroke();
    }
    canvas.setAttribute("aria-label", title);
  }
  function drawPocketCanvas() {
    if (!state.emptyRectified) return;
    const image = state.emptyRectified, ctx = pocketCanvas.getContext("2d");
    pocketCanvas.width = image.naturalWidth; pocketCanvas.height = image.naturalHeight;
    ctx.drawImage(image, 0, 0);
    state.pockets.forEach((pocket) => {
      const points = pocket.uv.map(([u, v]) => [u * (pocketCanvas.width - 1), v * (pocketCanvas.height - 1)]);
      ctx.beginPath(); points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath();
      ctx.fillStyle = "#00d18f33"; ctx.strokeStyle = "#00f0a8"; ctx.lineWidth = Math.max(2, pocketCanvas.width / 500);
      ctx.fill(); ctx.stroke();
      const x = Math.min(...points.map((p) => p[0])), y = Math.min(...points.map((p) => p[1]));
      ctx.font = `bold ${Math.max(14, pocketCanvas.width / 80)}px sans-serif`;
      ctx.lineWidth = 4; ctx.strokeStyle = "#06130f"; ctx.strokeText(pocket.id, x + 5, Math.max(20, y - 5));
      ctx.fillStyle = "#5dffbf"; ctx.fillText(pocket.id, x + 5, Math.max(20, y - 5));
    });
    state.currentPolygon.forEach(([u, v], index) => {
      const x = u * (pocketCanvas.width - 1), y = v * (pocketCanvas.height - 1);
      ctx.beginPath(); ctx.arc(x, y, Math.max(5, pocketCanvas.width / 220), 0, Math.PI * 2); ctx.fillStyle = "#ffb02e"; ctx.fill();
      if (index) { const [pu, pv] = state.currentPolygon[index - 1]; ctx.beginPath(); ctx.moveTo(pu * (pocketCanvas.width - 1), pv * (pocketCanvas.height - 1)); ctx.lineTo(x, y); ctx.strokeStyle = "#ffb02e"; ctx.lineWidth = 3; ctx.stroke(); }
    });
  }
  function loadPreview(file, canvas, which) {
    if (!file) return;
    const image = new Image();
    image.onload = () => {
      if (which === "empty") { state.emptyImage = image; drawSource(canvas, image, state.emptyCorners, "Ảnh khay trống"); }
      else { state.occupiedImage = image; drawSource(canvas, image, state.occupiedCorners, "Ảnh khay có vật"); }
      refreshReady();
    };
    image.src = URL.createObjectURL(file);
  }
  function refreshReady() {
    const cornersReady = state.manualOccupiedSelection
      ? state.occupiedCorners.length === 4 && state.occupiedCornerConfirmed.length === 4 && state.occupiedCornerConfirmed.every(Boolean)
      : true;
    $("rectify-button").disabled = !(state.emptyFile && state.occupiedFile && state.emptyCorners.length === 4 && cornersReady);
    $("rectify-button").textContent = state.manualOccupiedSelection ? "Nắn thẳng bằng điểm thủ công" : "Tự tham chiếu 4 điểm & nắn thẳng";
    $("empty-corners-help").textContent = state.emptyImage ? `${state.emptyCorners.length}/4 góc` : "Chưa có ảnh";
    $("occupied-corners-help").textContent = !state.occupiedImage ? "Chưa chọn ảnh." : state.manualOccupiedSelection
      ? `${state.occupiedCornerConfirmed.filter(Boolean).length}/4 góc xác nhận`
      : state.occupiedCorners.length === 4 ? "Đã tự tham chiếu 4 góc từ ảnh trống (đường viền vàng)." : "Bốn điểm sẽ được tự tham chiếu từ ảnh khay trống.";
  }
  function updateRunAvailability() {
    const trayId = $("setup-id").value.trim().normalize("NFC").toLocaleLowerCase("vi-VN");
    const exists = (window.__visionSetupProfiles || []).some((profile) => profile.setup_accepted && profile.tray_id.trim().normalize("NFC").toLocaleLowerCase("vi-VN") === trayId);
    $("run-button").disabled = state.setupBusy || !state.pockets.length || !trayId || exists;
    if (exists) setStatus("run-status", `ID khay '${$("setup-id").value.trim()}' đã có setup. Chọn ID khác; profile cũ có thể chọn ở bước 3.`, "error");
  }
  $("setup-id").addEventListener("input", updateRunAvailability);
  function clickPoint(canvas, event) {
    const rect = canvas.getBoundingClientRect();
    return window.VisionCanvasCoordinates.pointFromClient({
      clientX: event.clientX, clientY: event.clientY, left: rect.left, top: rect.top,
      width: rect.width, height: rect.height, pixelWidth: canvas.width, pixelHeight: canvas.height,
    });
  }
  function cornersInsideImage(points, image) {
    return image && Array.isArray(points) && points.length === 4 && points.every((point) =>
      Array.isArray(point) && point.length === 2 && Number.isFinite(point[0]) && Number.isFinite(point[1])
      && point[0] >= 0 && point[0] < image.naturalWidth && point[1] >= 0 && point[1] < image.naturalHeight);
  }
  function sourceClick(kind, canvas, event) {
    const points = kind === "empty" ? state.emptyCorners : state.occupiedCorners;
    const image = kind === "empty" ? state.emptyImage : state.occupiedImage;
    if (kind === "occupied" && !state.manualOccupiedSelection) return;
    if (!image) return;
    const point = clickPoint(canvas, event);
    if (!point) return;
    canvas.focus();
    const edit = $(`${kind}-corner-edit`).value;
    if (edit === "next") {
      if (points.length >= 4) { setStatus("setup-status", "Đã đủ 4 góc. Chọn góc TL/TR/BR/BL trong mục Điểm để chỉnh lại."); return; }
      points.push(point);
      if (kind === "occupied") state.occupiedCornerConfirmed[points.length - 1] = true;
    } else {
      const index = Number(edit);
      if (index >= points.length) { setStatus("setup-status", `Hãy thêm góc ${cornerNames[index]} theo thứ tự trước khi chỉnh.`, "error"); return; }
      points[index] = point;
      if (kind === "occupied") state.occupiedCornerConfirmed[index] = true;
    }
    drawSource(canvas, image, points, kind); refreshReady();
  }
  emptyCanvas.addEventListener("click", (event) => sourceClick("empty", emptyCanvas, event));
  occupiedCanvas.addEventListener("click", (event) => sourceClick("occupied", occupiedCanvas, event));
  $("empty-file").addEventListener("change", (event) => { invalidateRectification(); state.emptyFile = event.target.files[0] || null; state.emptyCorners = []; state.occupiedCorners = []; state.occupiedPredictedCorners = []; state.occupiedCornerConfirmed = []; $("empty-corner-edit").value = "next"; loadPreview(state.emptyFile, emptyCanvas, "empty"); });
  $("occupied-file").addEventListener("change", (event) => { invalidateRectification(); state.occupiedFile = event.target.files[0] || null; state.occupiedCorners = []; state.occupiedPredictedCorners = []; state.occupiedCornerConfirmed = []; $("occupied-corner-edit").value = "next"; loadPreview(state.occupiedFile, occupiedCanvas, "occupied"); });
  $("empty-reset").addEventListener("click", () => { invalidateRectification(); state.emptyCorners = []; state.occupiedCorners = []; state.occupiedPredictedCorners = []; state.occupiedCornerConfirmed = []; $("empty-corner-edit").value = "next"; $("occupied-corner-edit").value = "next"; if (state.emptyImage) drawSource(emptyCanvas, state.emptyImage, [], "empty"); if (state.occupiedImage) drawSource(occupiedCanvas, state.occupiedImage, [], "occupied"); refreshReady(); });
  $("manual-mode").addEventListener("click", () => {
    invalidateRectification(); state.manualOccupiedSelection = !state.manualOccupiedSelection;
    if (state.manualOccupiedSelection && cornersInsideImage(state.occupiedPredictedCorners, state.occupiedImage)) {
      state.occupiedCorners = state.occupiedPredictedCorners.map((point) => [...point]);
      state.occupiedCornerConfirmed = [false, false, false, false];
      $("occupied-corner-edit").value = "0";
    } else {
      state.occupiedCorners = []; state.occupiedCornerConfirmed = [];
      $("occupied-corner-edit").value = "next";
    }
    if (state.occupiedImage) drawSource(occupiedCanvas, state.occupiedImage, state.occupiedCorners, "occupied");
    $("manual-mode").textContent = state.manualOccupiedSelection ? "Dùng tự tham chiếu từ ảnh trống" : "Chọn 4 điểm ảnh full thủ công";
    setStatus("setup-status", state.manualOccupiedSelection ? "Phóng ảnh và xác nhận từng góc TL → TR → BR → BL; có thể chỉnh lại từng góc trong mục Điểm." : "Chế độ tự động: bấm 4 góc trên ảnh trống.");
    refreshReady();
  });

  async function readApiJson(response) {
    const body = await response.text();
    let data;
    try { data = JSON.parse(body); }
    catch {
      throw new Error(`Máy chủ trả HTTP ${response.status} thay vì JSON. Hãy khởi động lại server nếu vừa cập nhật mã; nếu lỗi lặp lại, xem log server.`);
    }
    const path = new URL(response.url || "/", "http://localhost").pathname;
    if (response.status === 404 && data?.detail === "Not Found" && path.startsWith("/api/vision-setup/")) {
      throw new Error(`Backend chưa có API ${path} (HTTP 404). Giao diện và server có thể khác phiên bản. Dừng server bằng Ctrl+C, chạy lại python run_server.py rồi tải lại trang bằng Ctrl+F5.`);
    }
    return data;
  }
  function fileForm() {
    const form = new FormData();
    form.append("empty_image", state.emptyFile); form.append("occupied_image", state.occupiedFile);
    form.append("empty_corners_json", JSON.stringify(state.emptyCorners));
    form.append("occupied_corners_json", JSON.stringify(state.occupiedCorners));
    return form;
  }
  $("rectify-button").addEventListener("click", async () => {
    const button = $("rectify-button"); button.disabled = true; setStatus("setup-status", "Đang nắn thẳng hai ảnh…");
    try {
      if (!state.manualOccupiedSelection) {
        setStatus("setup-status", "Đang tìm đặc trưng chung để tham chiếu bốn góc sang ảnh full…");
        const transferForm = new FormData();
        transferForm.append("empty_image", state.emptyFile); transferForm.append("occupied_image", state.occupiedFile);
        transferForm.append("empty_corners_json", JSON.stringify(state.emptyCorners));
        const transferResponse = await fetch("/api/vision-setup/transfer-corners", { method: "POST", body: transferForm });
        const transfer = await readApiJson(transferResponse);
        if (!transferResponse.ok) throw new Error(transfer.detail || "Không tự tham chiếu được; hãy dùng chọn góc thủ công.");
        state.occupiedPredictedCorners = cornersInsideImage(transfer.occupied_corners, state.occupiedImage)
          ? transfer.occupied_corners.map((point) => [...point]) : [];
        const quality = transfer.metrics;
        if (!transfer.accepted) {
          state.occupiedCorners = [];
          drawSource(occupiedCanvas, state.occupiedImage, transfer.occupied_corners, "Ảnh full · chỉ là dự đoán");
          const support = quality.spatial_support_fraction;
          const errorPx = Number.isFinite(quality.median_reprojection_error_px_at_match_scale)
            ? `${quality.median_reprojection_error_px_at_match_scale.toFixed(2)} px` : "không đủ inlier";
          setStatus("setup-status", `Không chấp nhận 4 góc dự đoán (${quality.ransac_inliers} inlier, tỉ lệ ${(quality.inlier_ratio * 100).toFixed(1)}%, sai số ${errorPx}, phủ ${Math.min(support.source_x, support.source_y, support.occupied_x, support.occupied_y) * 100 | 0}%). Phóng ảnh, chọn thủ công và xác nhận lại cả 4 góc.`, "error");
          return;
        }
        state.occupiedCorners = transfer.occupied_corners;
        drawSource(occupiedCanvas, state.occupiedImage, state.occupiedCorners, "Ảnh full · góc tự tham chiếu");
        setStatus("setup-status", `Đã tham chiếu 4 góc tự động · ${quality.ransac_inliers} inlier · sai số trung vị ${quality.median_reprojection_error_px_at_match_scale.toFixed(2)} px. Đang nắn thẳng…`, "ok");
      }
      const response = await fetch("/api/vision-setup/rectify-preview", { method: "POST", body: fileForm() });
      const data = await readApiJson(response); if (!response.ok) throw new Error(data.detail || "Không nắn được ảnh.");
      state.rectifiedSize = data.rectified_size_wh;
      const loadData = (url) => new Promise((resolve, reject) => { const img = new Image(); img.onload = () => resolve(img); img.onerror = reject; img.src = url; });
      [state.emptyRectified, state.occupiedRectified] = await Promise.all([loadData(data.empty_rectified), loadData(data.occupied_rectified)]);
      state.pockets = []; state.currentPolygon = []; drawPocketCanvas(); renderPocketList();
      $("pocket-section").classList.add("active"); $("polygon-help").textContent = "Bấm các điểm quanh hốc đầu tiên; sau đó nhập ID và lưu.";
      $("add-pocket").disabled = false; $("run-button").disabled = true;
      setStatus("setup-status", `Đã nắn thẳng ${data.rectified_size_wh[0]} × ${data.rectified_size_wh[1]} px.`, "ok");
    } catch (error) { setStatus("setup-status", error.message, "error"); }
    finally { refreshReady(); }
  });

  pocketCanvas.addEventListener("click", (event) => {
    if (!state.emptyRectified) return;
    const point = clickPoint(pocketCanvas, event);
    if (!point) return;
    const [x, y] = point;
    const u = Math.max(0, Math.min(1, x / Math.max(1, pocketCanvas.width - 1)));
    const v = Math.max(0, Math.min(1, y / Math.max(1, pocketCanvas.height - 1)));
    state.currentPolygon.push([u, v]);
    drawPocketCanvas(); $("undo-point").disabled = false;
    $("polygon-help").textContent = `Đa giác hiện tại: ${state.currentPolygon.length} điểm.`;
  });
  $("undo-point").addEventListener("click", () => { state.currentPolygon.pop(); drawPocketCanvas(); $("undo-point").disabled = !state.currentPolygon.length; });
  function renderPocketList() {
    const list = $("pocket-list"); list.replaceChildren();
    if (!state.pockets.length) { const li = document.createElement("li"); li.className = "muted"; li.textContent = "Chưa có hốc."; list.append(li); }
    state.pockets.forEach((pocket) => {
      const li = document.createElement("li");
      const title = document.createElement("span");
      title.textContent = `${pocket.id} · ${pocket.uv.length} điểm`;
      const mode = document.createElement("select");
      mode.setAttribute("aria-label", `Yêu cầu cho ${pocket.id}`);
      for (const [value, text] of [["", "Tự suy từ ảnh setup"], ["REQUIRED", "Bắt buộc có vật"],
        ["OPTIONAL", "Có hoặc không có vật"], ["MUST_BE_EMPTY", "Bắt buộc trống"], ["UNREGISTERED", "Chưa đăng ký vật"]]) {
        const option = document.createElement("option"); option.value = value; option.textContent = text; mode.append(option);
      }
      mode.value = pocket.mode || ""; mode.addEventListener("change", () => { pocket.mode = mode.value || null; });
      const tool = document.createElement("input"); tool.type = "text"; tool.maxLength = 64;
      tool.placeholder = "ID loại vật (tùy chọn)"; tool.value = pocket.tool_id || "";
      tool.setAttribute("aria-label", `ID loại vật của ${pocket.id}`);
      tool.addEventListener("input", () => { pocket.tool_id = tool.value.trim() || null; });
      li.append(title, mode, tool); list.append(li);
    });
    $("remove-pocket").disabled = !state.pockets.length;
    updateRunAvailability();
    drawPocketCanvas();
  }
  $("add-pocket").addEventListener("click", () => {
    const id = $("pocket-id").value.trim();
    if (!id) { setStatus("run-status", "Nhập ID cho hốc trước khi lưu.", "error"); return; }
    if (state.pockets.some((p) => p.id === id)) { setStatus("run-status", "ID hốc phải duy nhất.", "error"); return; }
    if (state.currentPolygon.length < 3) { setStatus("run-status", "Mỗi hốc cần ít nhất 3 điểm.", "error"); return; }
    state.pockets.push({ id, uv: state.currentPolygon.map((point) => [...point]) });
    state.currentPolygon = []; $("pocket-id").value = ""; $("undo-point").disabled = true;
    renderPocketList(); setStatus("run-status", `Đã lưu ${id}. Có thể vẽ hốc tiếp theo.`, "ok");
  });
  $("remove-pocket").addEventListener("click", () => { state.pockets.pop(); renderPocketList(); });

  $("run-button").addEventListener("click", async () => {
    const form = fileForm(); form.append("setup_id", $("setup-id").value.trim());
    form.append("pockets_json", JSON.stringify(state.pockets.map((p) => ({ id: p.id, polygon_uv: p.uv,
      ...(p.mode ? { mode: p.mode } : {}), ...(p.tool_id ? { tool_id: p.tool_id } : {}) }))));
    const submissionKey = JSON.stringify([$("setup-id").value.trim(), state.emptyCorners, state.occupiedCorners, state.pockets,
      state.emptyFile?.name, state.emptyFile?.size, state.emptyFile?.lastModified,
      state.occupiedFile?.name, state.occupiedFile?.size, state.occupiedFile?.lastModified]);
    if (state.setupSubmissionKey !== submissionKey) state.setupRequestId = null;
    state.setupSubmissionKey = submissionKey;
    state.setupRequestId ||= crypto.randomUUID();
    form.append("request_id", state.setupRequestId);
    const emptyFile = state.emptyFile, occupiedFile = state.occupiedFile;
    const isCurrent = () => state.setupSubmissionKey === submissionKey && state.emptyFile === emptyFile && state.occupiedFile === occupiedFile;
    state.setupBusy = true;
    const button = $("run-button"); button.disabled = true; setStatus("run-status", "Đang chạy các tầng xử lý và tạo ảnh tham chiếu…");
    try {
      const response = await fetch("/api/vision-setup/run/start", { method: "POST", body: form });
      const accepted = await readApiJson(response); if (!response.ok) throw new Error(accepted.detail || "Không nhận được setup.");
      const observed = await waitForCore(accepted.status_url, isCurrent, (text) => setStatus("run-status", text));
      if (!observed || !isCurrent()) return;
      window.VisionResults.renderCore(observed.core.result, "setup-core-summary", "setup-core-json-link");
      $("results-section").classList.remove("hidden");
      $("results-section").scrollIntoView({behavior: "smooth", block: "start"});
      const aux = await waitForSetupAuxiliary(accepted.status_url, observed, isCurrent);
      if (!aux || !isCurrent()) return;
      const saved = await fetch(aux.result_url, {cache: "no-store"});
      const report = await readApiJson(saved);
      if (!saved.ok) throw new Error("Không đọc được báo cáo setup đã lưu.");
      const data = {...aux, report};
      renderResults(data); $("setup-aux-details").classList.remove("hidden");
      await loadSavedProfiles(data.run_id);
      if (data.report.setup_accepted === false) {
        const reasons = data.report.rejection?.quality?.lý_do || [data.report.rejection?.stage || "SETUP_REJECTED"];
        setStatus("run-status", `Đã lưu ảnh chẩn đoán; setup bị từ chối: ${reasons.join(", ")}. Mã phiên: ${data.run_id}`, "error");
      } else {
        setStatus("run-status", `Hoàn tất. Mã phiên: ${data.run_id}`, "ok");
      }
    } catch (error) { if (isCurrent()) { setStatus("run-status", error.message, "error"); $("setup-aux-status").textContent = error.message; } }
    finally { state.setupBusy = false; updateRunAvailability(); }
  });

  function renderResults(data) {
    const report = data.report, summary = $("result-summary"); summary.replaceChildren();
    const quality = report.processing?.quality || report.rejection?.quality || {};
    const local = report.processing?.quality_by_pocket || report.rejection?.local_quality || {};
    const localWarnings = Object.entries(local).flatMap(([id, row]) => (row.cảnh_báo || []).map((warning) => `${id}: ${warning}`));
    const focus = quality.số_đo || {};
    const metrics = [
      ["Setup", report.setup_id], ["Cổng chất lượng", report.setup_accepted === false ? "TỪ CHỐI · XEM DIAGNOSTIC" : "ĐÃ QUA"],
      ["Hốc", report.pockets.length], ["Ứng viên", report.candidates.length],
      ["Giữ nét cạnh", focus.edge_retention_ratio == null ? "Chưa đủ họa tiết để so" : `${(focus.edge_retention_ratio * 100).toFixed(1)}% so ảnh trống`],
      ["Cảnh báo chất lượng", (quality.cảnh_báo || []).join(", ") || "Không có"],
      ["Cảnh báo căn chỉnh cục bộ", localWarnings.join("; ") || "Không có"],
      ["Xử lý lõi", report.processing?.performance?.processing_ms == null ? "—" : `${report.processing.performance.processing_ms.toFixed(0)} ms`],
      ["Toàn yêu cầu", data.elapsed_ms == null ? "—" : `${data.elapsed_ms.toFixed(0)} ms`],
      ["Chính sách", report.interpretation.threshold_status], ["Đánh giá", "Replay setup · không phải kiểm chứng độc lập"],
    ];
    metrics.forEach(([label, value]) => {
      const div = document.createElement("div"); div.className = "metric";
      const strong = document.createElement("strong"); strong.textContent = `${label}: `;
      const text = document.createElement("span"); text.textContent = String(value);
      div.append(strong, text); summary.append(div);
    });
    const setupStages = report.processing?.performance?.stage_ms || {};
    if (Object.keys(setupStages).length) summary.append(tablePanel("Thời gian xử lý lõi theo bước", Object.entries(setupStages).sort((a, b) => b[1] - a[1]).map(([name, ms]) => [name, `${ms.toFixed(1)} ms`])));
    $("json-link").href = data.result_url;
    const gallery = $("image-gallery"); gallery.replaceChildren();
    const sorted = [...data.images].sort((a, b) => (a.name === "overview_all_steps.png" ? -1 : b.name === "overview_all_steps.png" ? 1 : a.name.localeCompare(b.name)));
    sorted.forEach((image) => {
      const figure = document.createElement("figure"); figure.className = "gallery-item";
      const img = document.createElement("img"); img.src = image.url; img.loading = "lazy"; img.alt = image.name;
      const caption = document.createElement("figcaption"); caption.textContent = image.name;
      figure.append(img, caption); figure.addEventListener("click", () => showLightbox(image.url, image.name)); gallery.append(figure);
    });
    $("results-section").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  const formatBytes = (value) => {
    let size = Number(value) || 0, unit = "B";
    if (size >= 1024) { size /= 1024; unit = "KiB"; }
    if (size >= 1024) { size /= 1024; unit = "MiB"; }
    if (size >= 1024) { size /= 1024; unit = "GiB"; }
    return `${size.toFixed(size < 10 && unit !== "B" ? 2 : 1)} ${unit}`;
  };
  function tablePanel(title, rows) {
    const section = document.createElement("section"); section.className = "memory-panel";
    const heading = document.createElement("h3"); heading.textContent = title; section.append(heading);
    const table = document.createElement("table");
    rows.forEach(([label, value]) => { const row = document.createElement("tr"); const left = document.createElement("td"), right = document.createElement("td"); left.textContent = label; right.textContent = value; row.append(left, right); table.append(row); });
    section.append(table); return section;
  }
  function renderMemory(memory) {
    const root = $("memory-dashboard"); root.replaceChildren(); root.classList.remove("hidden");
    if (!memory) { root.textContent = "Không đọc được thống kê dung lượng."; return; }
    if (!memory.persistent_disk && !memory.uncompressed_arrays) {
      root.textContent = memory.memory_note || "Chưa có thống kê dung lượng profile.";
      return;
    }
    const disk = memory.persistent_disk || {}, arrays = memory.uncompressed_arrays || {};
    root.append(tablePanel("Lưu trữ trên đĩa (đo thực tế)", [
      ["NPZ · mảng nén không mất dữ liệu", formatBytes(disk.setup_arrays_npz_bytes)],
      ["JSON · cấu hình và metadata", formatBytes(disk.setup_manifest_json_bytes)],
      ["Ảnh tham chiếu góc khay cho ảnh mới", formatBytes(disk.registration_reference_frame_bytes)],
      ["Tổng profile + ảnh tham chiếu", formatBytes(disk.total_with_registration_frame_bytes || disk.total_bytes)],
      ["Tỉ lệ NPZ / payload thô", `${(Number(disk.npz_lossless_compression_ratio || 0) * 100).toFixed(1)}%`],
    ]));
    root.append(tablePanel("Mảng khi nạp vào RAM", [
      ["Tổng payload mảng thô", formatBytes(arrays.total_bytes)],
      ["Ảnh nền BGR", formatBytes(arrays.baseline_bgr_bytes)],
      ["Ngưỡng nền + mask ổn định", formatBytes((arrays.background_threshold_bytes || 0) + (arrays.stable_mask_bytes || 0))],
      ["Mask hốc + mẫu vật", formatBytes((arrays.pocket_masks_bytes || 0) + (arrays.object_reference_masks_bytes || 0))],
      ["Mảng giữ bởi pipeline đã chuẩn bị", formatBytes(memory.prepared_runtime_array_bytes)],
    ]));
    root.append(tablePanel("Ước lượng giảm độ phân giải", (memory.resolution_projection || []).map((item) => [
      `${Math.round(item.linear_resolution_scale * 100)}% mỗi chiều`, `${formatBytes(item.estimated_raw_array_bytes)} · giảm ${item.estimated_reduction_percent}% diện tích`,
    ])));
    const note = document.createElement("div"); note.className = "memory-note";
    note.textContent = `${memory.recommendation || ""} ${memory.memory_note || ""}`; root.append(note);
  }
  async function loadSavedProfiles(preferredRunId = null) {
    const select = $("saved-setup-select"), button = $("load-saved-setup");
    try {
      const response = await fetch("/api/vision-setup/saved"), data = await readApiJson(response);
      if (!response.ok) throw new Error(data.detail || "Không tải được profile.");
      window.__visionSetupProfiles = data.profiles || [];
      select.replaceChildren();
      const placeholder = document.createElement("option"); placeholder.value = ""; placeholder.textContent = "— Chọn ID khay —"; select.append(placeholder);
      const profiles = data.profiles || [];
      profiles.forEach((profile) => {
        const option = document.createElement("option"); option.value = profile.run_id;
        const when = new Date(profile.created_timestamp * 1000).toLocaleString("vi-VN");
        const conflict = profile.duplicate_accepted_tray_ids > 1 ? " · ID lịch sử trùng" : "";
        option.textContent = `Khay ${profile.tray_id} · phiên ${profile.run_id.slice(0, 8)} · ${when} · ${profile.pocket_count} hốc${conflict}`;
        option.disabled = !profile.setup_accepted; select.append(option);
      });
      const preferred = profiles.find((profile) => profile.run_id === preferredRunId && profile.setup_accepted);
      if (preferred) { select.value = preferred.run_id; button.disabled = false; loadProfile(preferred); }
      else {
        state.lastRunId = null; state.setupId = null; button.disabled = true;
        $("inspection-section").classList.add("hidden"); $("inspection-results-section").classList.add("hidden");
        $("memory-dashboard").classList.add("hidden"); refreshInspection();
        $("selected-setup-reference").classList.add("hidden");
        setStatus("saved-status", profiles.some((profile) => profile.setup_accepted) ? "Hãy chọn ID khay và mã phiên trước khi kiểm tra." : "Chưa có khay nào qua cổng chất lượng.");
      }
      updateRunAvailability();
    } catch (error) { setStatus("saved-status", error.message, "error"); }
  }
  async function loadProfile(profile = null) {
    const chosen = profile || (window.__visionSetupProfiles || []).find((item) => item.run_id === $("saved-setup-select").value);
    if (!chosen) return;
    const changedProfile = state.lastRunId !== chosen.run_id;
    state.lastRunId = chosen.run_id; state.setupId = chosen.setup_id;
    state.profileRevision = chosen.profile_revision || null;
    if (changedProfile) {
      state.inspectionRunVersion += 1; state.inspectionBusy = false;
      state.inspectionInputToken = null; state.inspectionRequestId = null;
      state.inspectionReferenceVersion += 1;
      state.inspectionCorners = []; state.inspectionCornerConfirmed = [];
      state.automaticCornersAccepted = false; state.manualInspectionSelection = false;
      $("inspection-corner-edit").value = "next";
      $("inspection-results-section").classList.add("hidden");
      $("inspection-aux-section").classList.add("hidden");
      if (state.inspectionImage) drawInspection();
    }
    renderMemory(chosen.memory_usage);
    const enabled = chosen.setup_accepted === true;
    if (enabled) $("setup-workspace").open = false;
    const imageUrl = `/vision-setup-runs/${chosen.run_id}/step_02.png`;
    $("selected-setup-image").src = imageUrl;
    $("selected-setup-caption").textContent = `Ảnh setup khay ${chosen.tray_id} · phiên ${chosen.run_id} · ${new Date(chosen.created_timestamp * 1000).toLocaleString("vi-VN")}`;
    $("selected-setup-reference").classList.toggle("hidden", !enabled);
    $("selected-setup-reference").onclick = () => showLightbox(imageUrl, $("selected-setup-caption").textContent);
    $("inspection-section").classList.toggle("hidden", !enabled);
    $("inspection-profile-title").textContent = `Khay ${chosen.tray_id} · phiên ${chosen.run_id.slice(0, 8)} · ${chosen.pocket_count} hốc`;
    setStatus("saved-status", enabled ? `${chosen.duplicate_accepted_tray_ids > 1 ? "ID lịch sử trùng; " : ""}Đang dùng khay ${chosen.tray_id}, phiên ${chosen.run_id.slice(0, 8)}.` : "Profile bị từ chối, không dùng để kiểm tra.", enabled ? "ok" : "error");
    if (changedProfile && enabled && state.inspectionImage && state.inspectionFile) referenceInspectionImage();
  }
  $("saved-setup-select").addEventListener("change", () => {
    state.inspectionRunVersion += 1; state.inspectionBusy = false;
    $("load-saved-setup").disabled = !$("saved-setup-select").value;
    state.inspectionReferenceVersion += 1;
    state.lastRunId = null; state.setupId = null; state.inspectionCorners = []; state.inspectionCornerConfirmed = []; state.automaticCornersAccepted = false;
    $("inspection-section").classList.add("hidden"); $("inspection-results-section").classList.add("hidden");
    $("inspection-aux-section").classList.add("hidden");
    $("selected-setup-reference").classList.add("hidden");
    setStatus("saved-status", $("saved-setup-select").value ? "Bấm Nạp khay để dùng đúng profile đã chọn." : "Hãy chọn ID khay.");
  });
  $("load-saved-setup").addEventListener("click", async () => {
    try { const response = await fetch("/api/vision-setup/saved"), data = await readApiJson(response); window.__visionSetupProfiles = data.profiles || []; await loadProfile(); }
    catch (error) { setStatus("saved-status", error.message, "error"); }
  });

  const inspectionCanvas = $("inspection-source");
  function refreshInspection() {
    $("inspection-corners-help").textContent = state.inspectionImage
      ? state.automaticCornersAccepted
        ? "Đã tự tham chiếu góc setup (đường vàng). Hãy kiểm tra mắt thường trước khi chạy.": state.manualInspectionSelection
          ? `${state.inspectionCornerConfirmed.filter(Boolean).length}/4 góc xác nhận`
          : "Đang chờ tự tham chiếu 4 góc từ ảnh setup đã lưu."
      : "Chọn profile setup trước rồi tải ảnh.";
    const manualReady = state.manualInspectionSelection && state.inspectionCorners.length === 4
      && state.inspectionCornerConfirmed.length === 4 && state.inspectionCornerConfirmed.every(Boolean);
    $("inspect-button").disabled = state.inspectionBusy || !(state.lastRunId && state.inspectionFile && state.inspectionCorners.length === 4 && (state.automaticCornersAccepted || manualReady));
    $("inspection-manual-mode").disabled = !state.inspectionImage;
    $("inspection-manual-mode").textContent = state.manualInspectionSelection ? "Xác nhận lại 4 góc" : "Chỉnh 4 góc thủ công";
  }
  function drawInspection() { drawSource(inspectionCanvas, state.inspectionImage, state.inspectionCorners, "Ảnh kiểm tra · chọn TL TR BR BL"); refreshInspection(); }
  async function referenceInspectionImage() {
    if (!state.lastRunId || !state.inspectionFile || !state.inspectionImage) return;
    const selectedRunId = state.lastRunId, selectedTrayId = state.setupId, selectedFile = state.inspectionFile;
    const requestVersion = ++state.inspectionReferenceVersion;
    setStatus("inspect-status", `Đang tìm 4 góc cho khay ${selectedTrayId}, phiên ${selectedRunId.slice(0, 8)}…`);
    try {
      const form = new FormData(); form.append("run_id", selectedRunId); form.append("tray_id", selectedTrayId); form.append("inspection_image", selectedFile);
      const response = await fetch("/api/vision-setup/reference-corners", { method: "POST", body: form }); const data = await readApiJson(response);
      if (state.inspectionReferenceVersion !== requestVersion || state.lastRunId !== selectedRunId || state.inspectionFile !== selectedFile) return;
      if (!response.ok) throw new Error(data.detail || "Không tự tìm được góc khay.");
      if (data.memory_usage) renderMemory(data.memory_usage);
      state.inspectionCorners = data.inspection_corners; state.inspectionCornerConfirmed = [];
      state.inspectionInputToken = data.input_token || null;
      state.profileRevision = data.profile_revision || state.profileRevision;
      state.automaticCornersAccepted = data.accepted === true; state.manualInspectionSelection = false; drawInspection();
      const metrics = data.metrics;
      if (metrics.method === "EXACT_SETUP_IMAGE_HASH") {
        setStatus("inspect-status", `Ảnh trùng đúng tệp setup của khay ${selectedTrayId}; đã lấy 4 góc đã lưu. Đây là phát lại setup, không phải kiểm chứng độc lập.`, "ok");
      } else {
        const support = metrics.spatial_support_fraction;
        const coverage = Math.min(support.source_x, support.source_y, support.occupied_x, support.occupied_y) * 100;
        if (state.automaticCornersAccepted) setStatus("inspect-status", `Tự tìm góc thành công${metrics.reference_source === "legacy_annotated_setup_artifact" ? " từ ảnh artifact setup cũ (đã phục hồi tham chiếu)" : ""} · ${metrics.ransac_inliers} điểm khớp tin cậy · ${metrics.agreeing_reliable_regions?.length || 1} vùng ghép đồng thuận · sai số ${metrics.median_reprojection_error_px_at_match_scale.toFixed(2)} px · phủ đặc trưng ${coverage.toFixed(0)}%. Kiểm tra đường vàng trước khi so sánh.`, "ok");
        else setStatus("inspect-status", `Chưa đủ bằng chứng để tự định vị (${metrics.ransac_inliers} inlier, phủ ${coverage.toFixed(0)}%; lý do: ${(metrics.rejection_reasons || []).join(", ") || "không đủ bằng chứng"}). Kiểm tra đúng ID khay, chụp lại rõ nét và giữ khay cùng vùng xung quanh trong khung hình.`, "error");
      }
    } catch (error) {
      if (state.inspectionReferenceVersion !== requestVersion || state.lastRunId !== selectedRunId || state.inspectionFile !== selectedFile) return;
      state.automaticCornersAccepted = false; setStatus("inspect-status", error.message, "error"); refreshInspection();
    }
  }
  $("inspection-file").addEventListener("change", (event) => {
    state.inspectionRunVersion += 1; state.inspectionBusy = false;
    state.inspectionReferenceVersion += 1;
    state.inspectionFile = event.target.files[0] || null; state.inspectionCorners = []; state.inspectionCornerConfirmed = [];
    state.inspectionInputToken = null; state.inspectionRequestId = null;
    state.inspectionImage = null; state.automaticCornersAccepted = false; state.manualInspectionSelection = false;
    $("inspection-corner-edit").value = "next";
    if (!state.inspectionFile) { inspectionCanvas.getContext("2d").clearRect(0, 0, inspectionCanvas.width, inspectionCanvas.height); refreshInspection(); return; }
    const selectedFile = state.inspectionFile;
    const image = new Image(); image.onload = async () => {
      if (state.inspectionFile !== selectedFile) return;
      state.inspectionImage = image; drawInspection();
      await referenceInspectionImage();
    }; image.src = URL.createObjectURL(selectedFile);
  });
  $("inspection-manual-mode").addEventListener("click", () => {
    state.inspectionReferenceVersion += 1;
    const usePrediction = cornersInsideImage(state.inspectionCorners, state.inspectionImage);
    state.manualInspectionSelection = true; state.automaticCornersAccepted = false;
    state.inspectionCorners = usePrediction ? state.inspectionCorners.map((point) => [...point]) : [];
    state.inspectionCornerConfirmed = usePrediction ? [false, false, false, false] : [];
    $("inspection-corner-edit").value = usePrediction ? "0" : "next";
    if (state.inspectionImage) drawInspection();
    setStatus("inspect-status", "Chế độ thủ công: phóng ảnh, chọn TL/TR/BR/BL trong mục Điểm và xác nhận từng góc. Đường viền dự đoán chưa được chấp nhận.");
  });
  inspectionCanvas.addEventListener("click", (event) => {
    if (!state.manualInspectionSelection || !state.inspectionImage) return;
    const point = clickPoint(inspectionCanvas, event);
    if (!point) return;
    inspectionCanvas.focus();
    const edit = $("inspection-corner-edit").value;
    if (edit === "next") {
      if (state.inspectionCorners.length >= 4) { setStatus("inspect-status", "Đã đủ 4 góc. Chọn góc cần chỉnh trong mục Điểm."); return; }
      state.inspectionCorners.push(point);
      state.inspectionCornerConfirmed[state.inspectionCorners.length - 1] = true;
    } else {
      const index = Number(edit);
      if (index >= state.inspectionCorners.length) { setStatus("inspect-status", `Hãy thêm góc ${cornerNames[index]} theo thứ tự trước khi chỉnh.`, "error"); return; }
      state.inspectionCorners[index] = point;
      state.inspectionCornerConfirmed[index] = true;
    }
    drawInspection();
    state.inspectionRequestId = null;
  });
  $("inspection-reset").addEventListener("click", () => { state.inspectionReferenceVersion += 1; state.inspectionCorners = []; state.inspectionCornerConfirmed = []; state.automaticCornersAccepted = false; state.manualInspectionSelection = true; $("inspection-corner-edit").value = "next"; if (state.inspectionImage) drawInspection(); });
  $("inspect-button").addEventListener("click", async () => {
    const browserStarted = performance.now();
    const version = ++state.inspectionRunVersion;
    state.inspectionBusy = true;
    window.VisionResults.reset();
    $("inspection-results-section").classList.remove("hidden");
    $("inspection-aux-section").classList.remove("hidden");
    const button = $("inspect-button"); button.disabled = true; setStatus("inspect-status", "Đang nắn thẳng và phân tích pixel thay đổi, ứng viên, độ phủ…");
    const selectedRunId = state.lastRunId, selectedTrayId = state.setupId, selectedFile = state.inspectionFile;
    const selectedCorners = JSON.stringify(state.inspectionCorners);
    const isCurrent = () => version === state.inspectionRunVersion && state.lastRunId === selectedRunId
      && state.inspectionFile === selectedFile && JSON.stringify(state.inspectionCorners) === selectedCorners;
    try {
      state.inspectionRequestId ||= crypto.randomUUID();
      const form = new FormData(); form.append("run_id", selectedRunId); form.append("tray_id", selectedTrayId);
      if (state.inspectionInputToken) form.append("input_token", state.inspectionInputToken);
      else form.append("inspection_image", selectedFile);
      form.append("corners_json", JSON.stringify(state.inspectionCorners));
      form.append("request_id", state.inspectionRequestId);
      if (state.profileRevision) form.append("profile_revision", state.profileRevision);
      form.append("diagnostics", $("inspection-debug-enabled").checked ? "background" : "none");
      const response = await fetch("/api/vision-setup/inspect/start", { method: "POST", body: form });
      const accepted = await readApiJson(response);
      if (!response.ok) {
        if (response.status === 400 && state.inspectionInputToken) state.inspectionInputToken = null;
        state.inspectionRequestId = null;
        throw new Error(accepted.detail || "Không nhận được yêu cầu phân tích.");
      }
      const observed = await waitForCore(accepted.status_url, isCurrent);
      if (!observed || !isCurrent()) return;
      const data = observed.core.result, browserReceived = performance.now();
      data.client_timing = { browser_wait_ms: browserReceived - browserStarted };
      window.VisionResults.renderCore(data);
      window.VisionResults.renderTrace(data);
      window.VisionResults.renderAuxiliary(observed.auxiliary);
      state.activeInspectionId = data.inspection_id;
      const browserRendered = performance.now();
      data.client_timing.browser_render_ms = browserRendered - browserReceived;
      data.client_timing.browser_total_ms = browserRendered - browserStarted;
      fetch("/api/vision-setup/client-timing", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data.client_timing)}).catch(() => {});
      state.inspectionRequestId = null;
      pollAuxiliary(accepted.status_url, observed, isCurrent);
      const q = data.report.quality || {}, summary = data.report.summary || {};
      setStatus("inspect-status", `Đã phân tích · ${summary.needs_review ? "cần xem lại ảnh" : summary.has_known_defect ? "có bất thường" : "xem trạng thái theo hốc"} · chất lượng ${q.đạt === false ? "không đạt" : "đạt"}.`, q.đạt === false ? "error" : "ok");
      $("inspection-results-section").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) { if (isCurrent()) setStatus("inspect-status", error.message, "error"); }
    finally { if (version === state.inspectionRunVersion) state.inspectionBusy = false; refreshInspection(); }
  });
  async function waitForCore(url, isCurrent, onStatus = (text) => setStatus("inspect-status", text)) {
    for (let attempt = 0; attempt < 800 && isCurrent(); attempt++) {
      const response = await fetch(url, {cache: "no-store"});
      const observed = await readApiJson(response);
      if (!response.ok) throw new Error(observed.detail || "Không đọc được trạng thái lõi.");
      if (observed.core.status === "READY") return observed;
      if (["FAILED", "TIMED_OUT", "ABORTED_SHUTDOWN"].includes(observed.core.status)
          || observed.auxiliary.status === "RECOVERY_REQUIRED") {
        state.inspectionRequestId = null;
        throw new Error(observed.core.detail || observed.auxiliary.detail || observed.core.status);
      }
      onStatus(observed.core.status === "QUEUED" ? "Lõi đang chờ worker…" : "Lõi đang xử lý…");
      await new Promise((resolve) => setTimeout(resolve, 150));
    }
    if (isCurrent()) throw new Error("Chưa nhận được kết quả lõi; yêu cầu không bị hủy. Có thể thử lại cùng request.");
    return null;
  }

  async function waitForSetupAuxiliary(url, initial, isCurrent) {
    let observed = initial;
    for (let attempt = 0; attempt < 180 && isCurrent(); attempt++) {
      const aux = observed.auxiliary;
      $("setup-aux-status").textContent = `Profile / ảnh setup: ${aux.status} · ${aux.evidence_saved ? "đã lưu" : "chưa lưu xong"}`;
      if (aux.status === "COMPLETED") return aux;
      if (["FAILED", "ABORTED_SHUTDOWN"].includes(aux.status)) throw new Error(aux.detail || aux.status);
      await new Promise((resolve) => setTimeout(resolve, 1000));
      const response = await fetch(url + "?include_core=false", {cache: "no-store"});
      observed = await readApiJson(response);
      if (!response.ok) throw new Error(observed.detail || "Không đọc được tiến trình phụ setup.");
    }
    if (isCurrent()) throw new Error("Profile chưa lưu xong; yêu cầu setup vẫn chạy nền.");
    return null;
  }

  async function pollAuxiliary(url, initial, isCurrent) {
    let observed = initial;
    let previewDone = false, imagesDone = false, aiDone = false;
    const readStatus = async (statusUrl) => {
      if (!statusUrl) return null;
      try {
        const response = await fetch(statusUrl, {cache: "no-store"});
        return response.ok ? await readApiJson(response) : null;
      } catch { return null; }
    };
    for (let attempt = 0; attempt < 180 && isCurrent(); attempt++) {
      if (attempt) {
        const next = await readStatus(url + "?include_core=false");
        if (next) observed = next;
      }
      if (!isCurrent()) return;
      const aux = observed.auxiliary;
      window.VisionResults.renderAuxiliary(aux);
      if (["FAILED", "ABORTED_SHUTDOWN"].includes(aux.status)) return;
      if (aux.evidence_saved) {
        const [preview, images, ai] = await Promise.all([
          previewDone ? null : readStatus(aux.core_preview_url),
          imagesDone ? null : readStatus(aux.diagnostics_status_url),
          aiDone ? null : readStatus(aux.ai_shadow_url),
        ]);
        if (!isCurrent()) return;
        if (preview && preview.status !== "PENDING") {
          previewDone = true; window.VisionResults.renderPreview(preview);
        }
        if (images && images.status !== "PENDING") {
          imagesDone = true; window.VisionResults.renderDiagnostics(images);
        }
        if (ai && ai.status !== "PENDING") {
          aiDone = true; window.VisionResults.renderAI(ai);
        }
        if (imagesDone && aiDone && (previewDone || !aux.core_preview_url)) return;
      }
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
    if (isCurrent()) $("inspection-aux-status").textContent += " · hết thời gian quan sát; tác vụ nền không bị hủy";
  }
  async function refreshRuntimeMetrics() {
    const root = $("runtime-metrics");
    const button = $("refresh-runtime-metrics"); button.disabled = true;
    try {
      const response = await fetch("/api/vision-setup/runtime-metrics", {cache: "no-store"});
      const data = await readApiJson(response);
      if (!response.ok) throw new Error(data.detail || "Không đọc được metrics.");
      root.replaceChildren();
      root.append(tablePanel("RAM và dung lượng", [
        ["Cache profile · số profile", data.cache?.profiles ?? "—"],
        ["Cache hit / miss", `${data.cache?.hits ?? 0} / ${data.cache?.misses ?? 0}`],
        ["RAM mảng cache (không phải toàn RSS)", `${((data.cache?.retained_array_bytes ?? 0) / 1048576).toFixed(1)} MiB`],
         ["RAM cache định vị (mảng)", formatBytes(data.localization_cache?.retained_array_bytes || 0)],
         ["RSS server tại thời điểm đọc", data.rss_snapshot_bytes == null ? "Chưa đo" : formatBytes(data.rss_snapshot_bytes)],
         ["RSS worker cách ly tại thời điểm đọc", data.processing?.worker_rss_snapshot_bytes == null ? "Không chạy hoặc chưa đo" : formatBytes(data.processing.worker_rss_snapshot_bytes)],
         ["RAM lõi đặt trước (ước lượng)", formatBytes(data.processing?.estimated_active_work_bytes || 0)],
         ["Ngân sách đặt trước lõi (không phải giới hạn RSS)", formatBytes(data.processing?.max_estimated_work_bytes || 0)],
        ["Disk bằng chứng đã ghi nhận", `${((data.evidence_budget?.accounted_bytes ?? 0) / 1048576).toFixed(1)} MiB`],
        ["Disk đang đặt trước", `${((data.evidence_budget?.reserved_bytes ?? 0) / 1048576).toFixed(1)} MiB`],
        ["Giới hạn kho", `${((data.evidence_budget?.limit_bytes ?? 0) / 1048576).toFixed(1)} MiB`],
          ["Worker / hàng đợi xử lý", `${data.processing?.pending_jobs ?? 0} tác vụ · ${data.processing?.backend || "thread"}`],
          ["Hàng đợi ảnh chẩn đoán", `${data.diagnostics?.pending_jobs ?? 0} tác vụ · ${formatBytes(data.diagnostics?.retained_job_bytes || 0)}`],
      ]));
      root.append(tablePanel("p50 / p95 thời gian (không cộng các đoạn lồng nhau)",
        Object.entries(data.timing || {}).map(([name, row]) => [name,
          `${row.p50_ms.toFixed(1)} / ${row.p95_ms.toFixed(1)} ms · n=${row.samples}`])));
    } catch (error) { root.textContent = error.message; }
    finally { button.disabled = false; }
  }
  $("refresh-runtime-metrics").addEventListener("click", refreshRuntimeMetrics);
  loadSavedProfiles();
  function showLightbox(src, caption) { $("lightbox-image").src = src; $("lightbox-caption").textContent = caption; $("lightbox").classList.remove("hidden"); }
  document.addEventListener("vision:open-image", (event) => showLightbox(event.detail.url, event.detail.name));
  $("close-lightbox").addEventListener("click", () => $("lightbox").classList.add("hidden"));
  $("lightbox").addEventListener("click", (event) => { if (event.target.id === "lightbox") $("lightbox").classList.add("hidden"); });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") $("lightbox").classList.add("hidden"); });
})();
