"""Pure offline orchestration: rectified setup -> frozen references -> inspection."""

from copy import deepcopy
from dataclasses import asdict, dataclass

import cv2
import numpy as np

from ..tách_nền_khay import BộCănChỉnhNền, BộLọcNhiễuMậtĐộ, BộPhátHiệnVậtToànKhay, ChínhSáchỨngViênVật
from ..tách_nền_khay.chênh_lệch_cố_định import tạo_mẫu_nền_cố_định, tách_theo_nền_cố_định
from ..trích_xuất_hình_học import đo_phủ_kích_thước
from .chất_lượng_ảnh import kiểm_tra_chất_lượng
from .hồ_sơ_setup import HồSơSetup, MẫuVậtTheoHốc, góc_và_độ_ổn_định, mã_ảnh, tỷ_lệ_bão_hòa
from .đánh_giá_hốc import đánh_giá_hốc
from .ánh_sáng_từng_hốc import kiểm_tra_ánh_sáng_hốc
from .bằng_chứng_vùng import đo_bằng_chứng_vùng
from .yêu_cầu_hốc import yêu_cầu_hốc
from .chuẩn_bị_setup import SetupĐãChuẩnBị
from .đo_hiệu_năng import BộĐoHiệuNăng, byte_mảng_giữ_lại
from .tổng_kết_kiểm_tra import tổng_kết_kiểm_tra
from .khả_năng_đo import khả_năng_đo


class SetupTừChốiChấtLượng(ValueError):
    """Setup quality failure carrying intermediate evidence for offline review."""

    def __init__(self, message: str, evidence: dict):
        super().__init__(message)
        self.evidence = evidence


@dataclass(frozen=True)
class KếtQuảKiểmTraSetup:
    báo_cáo: dict
    ảnh_đã_căn: np.ndarray
    mask_lõi: np.ndarray
    mask_hợp_lệ: np.ndarray
    mask_thô: np.ndarray | None = None
    ảnh_đã_bù: np.ndarray | None = None
    ứng_viên: object | None = None
    delta_lab: np.ndarray | None = None


def _validate_policy(policy: dict) -> None:
    if policy.get("policy_status") != "EXPERIMENTAL_NOT_CALIBRATED":
        raise ValueError("This offline pipeline currently supports experimental policies only.")
    for group in ("background", "quality", "pocket"):
        if not policy.get(group) or any(not np.isfinite(value) or value < 0 for value in policy[group].values()):
            raise ValueError(f"Invalid {group} policy.")
    for override in policy.get("pocket_overrides", {}).values():
        if any(key not in policy["pocket"] or not np.isfinite(value) or value < 0 for key, value in override.items()):
            raise ValueError("Invalid pocket policy override.")
    for group in ("illumination", "evidence", "decision"):
        if group in policy and any(not np.isfinite(v) or v < 0 for v in policy[group].values()):
            raise ValueError(f"Invalid {group} policy.")
    light = policy.get("illumination")
    if light and not 0 < light["minimum_gain"] <= 1 <= light["maximum_gain"]:
        raise ValueError("Illumination gain bounds must contain identity.")


def _pocket_policy(policy: dict, pocket_id: str) -> dict:
    return {**policy["pocket"], **policy.get("pocket_overrides", {}).get(pocket_id, {})}


def _objects(dense: np.ndarray, pockets: dict):
    areas = [np.count_nonzero(mask) for mask in pockets.values()]
    policy = ChínhSáchỨngViênVật(minimum_dense_to_pocket_ratio=0.01 * min(areas) / float(np.median(areas)))
    return BộPhátHiệnVậtToànKhay(policy).phát_hiện(dense, pockets)


def _assign(objects, pockets: dict, policy: dict) -> tuple[dict, set, list]:
    assigned = {key: [] for key in pockets}
    ambiguous, unassigned = set(), []
    for candidate in objects.các_vật:
        x, y, width, height = candidate.bbox_xywh
        window = (slice(y, y + height), slice(x, x + width))
        core = candidate.mask_lõi[window] > 0
        overlaps = {key: float(np.count_nonzero(core & (mask[window] > 0)) / candidate.pixel_lõi)
                    for key, mask in pockets.items()}
        best = max(overlaps, key=overlaps.get)
        if overlaps[best] < policy["minimum_assignment_fraction"]:
            unassigned.append(candidate.id_vật)
            continue
        hits = [key for key, value in overlaps.items() if value >= policy["ambiguous_overlap_fraction"]]
        if len(hits) > 1:
            ambiguous.update(hits)
            for key in hits:
                assigned[key].append(candidate)
        else:
            assigned[best].append(candidate)
    return assigned, ambiguous, unassigned


def _aligner(policy: dict) -> BộCănChỉnhNền:
    alignment = policy.get("alignment", {})
    return BộCănChỉnhNền(alignment.get("method", "ECC_EUCLIDEAN_ADAPTIVE"),
        alignment.get("adaptive"), policy["quality"], policy.get("illumination", {}).get("minimum_local_ncc", .8))


def tạo_setup(
    id_setup: str, ảnh_trống_đã_căn: list[np.ndarray], ảnh_có_vật: np.ndarray,
    masks_hốc: dict[str, np.ndarray], chính_sách: dict,
) -> HồSơSetup:
    _validate_policy(chính_sách)
    if not id_setup or not masks_hốc or not ảnh_trống_đã_căn:
        raise ValueError("Setup id, empty images and registered pockets are required.")
    shape = ảnh_trống_đã_căn[0].shape[:2]
    if any(mask.shape != shape or mask.dtype != np.uint8 or not np.any(mask) for mask in masks_hốc.values()):
        raise ValueError("Pocket masks must be nonempty uint8 masks in setup coordinates.")
    union = np.zeros(shape, np.uint8)
    for mask in masks_hốc.values():
        if np.any((union > 0) & (mask > 0)):
            raise ValueError("Registered pockets must not overlap.")
        union = cv2.bitwise_or(union, mask)
    side = max(3, round(min(shape) * 0.02) | 1)
    stable = cv2.bitwise_not(cv2.dilate(union, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (side, side))))
    background_policy = chính_sách["background"]
    background = tạo_mẫu_nền_cố_định(ảnh_trống_đã_căn, stable,
        background_policy["lab8_threshold_floor"], background_policy["noise_multiplier"], chính_sách.get("illumination"))
    aligned = _aligner(chính_sách).căn_chỉnh(background.ảnh_nền, ảnh_có_vật, stable)
    delta = tách_theo_nền_cố_định(background, aligned.ảnh_đã_căn_chỉnh, aligned.mask_hợp_lệ, chính_sách.get("illumination"))
    quality = kiểm_tra_chất_lượng(background, aligned, delta, masks_hốc, chính_sách["quality"])
    if not quality.đạt:
        raise SetupTừChốiChấtLượng(
            f"Setup frame quality rejected: {quality.lý_do}",
            {"stage": "global_quality", "background": background, "aligned": aligned,
             "delta": delta, "quality": asdict(quality)},
        )
    local = kiểm_tra_ánh_sáng_hốc(background, aligned.ảnh_đã_căn_chỉnh, delta,
                                 aligned.mask_hợp_lệ, masks_hốc, chính_sách.get("illumination"))
    if any(not row["đạt"] for row in local.values()):
        raise SetupTừChốiChấtLượng(
            f"Setup local quality rejected: {local}",
            {"stage": "local_quality", "background": background, "aligned": aligned,
             "delta": delta, "quality": asdict(quality), "local_quality": local},
        )
    dense = BộLọcNhiễuMậtĐộ().lọc(delta.mask)
    objects = _objects(dense, masks_hốc)
    assigned, ambiguous, unassigned = _assign(objects, masks_hốc, chính_sách["pocket"])
    if ambiguous or unassigned or any(len(items) > 1 for items in assigned.values()):
        raise SetupTừChốiChấtLượng(
            "Setup contains ambiguous or unassigned object candidates.",
            {"stage": "candidate_assignment", "background": background, "aligned": aligned,
             "delta": delta, "quality": asdict(quality), "local_quality": local,
             "dense_mask": dense, "objects": objects},
        )
    templates = {}
    for pocket_id, candidates in assigned.items():
        if not candidates:
            continue
        core = candidates[0].mask_lõi
        measurement = đo_phủ_kích_thước(core, masks_hốc[pocket_id])
        if measurement.chạm_biên_ảnh:
            raise SetupTừChốiChấtLượng(
                "Setup object touches the image edge.",
                {"stage": "object_template", "background": background, "aligned": aligned,
                 "delta": delta, "quality": asdict(quality), "local_quality": local,
                 "dense_mask": dense, "objects": objects},
            )
        angle, stability = góc_và_độ_ổn_định(core)
        templates[pocket_id] = MẫuVậtTheoHốc(pocket_id, core.copy(), measurement, angle, stability,
            tỷ_lệ_bão_hòa(aligned.ảnh_đã_căn_chỉnh, masks_hốc[pocket_id]))
    requirements = yêu_cầu_hốc(masks_hốc, templates, chính_sách.get("pocket_requirements", {}))
    if not templates and not all(row["mode"] == "MUST_BE_EMPTY" for row in requirements.values()):
        raise SetupTừChốiChấtLượng(
            "No occupied reference pocket was found.",
            {"stage": "object_template", "background": background, "aligned": aligned,
             "delta": delta, "quality": asdict(quality), "local_quality": local,
             "dense_mask": dense, "objects": objects},
        )
    return HồSơSetup(id_setup, background, {key: mask.copy() for key, mask in masks_hốc.items()},
                     templates, mã_ảnh(ảnh_có_vật), deepcopy(chính_sách))


def kiểm_tra_theo_setup(setup: HồSơSetup, ảnh: np.ndarray, id_setup: str,
                        chế_độ: str = "chan_doan",
                        tài_nguyên: SetupĐãChuẩnBị | None = None) -> KếtQuảKiểmTraSetup:
    meter = BộĐoHiệuNăng()
    if chế_độ not in ("chan_doan", "van_hanh"):
        raise ValueError("Unknown output mode.")
    if tài_nguyên is not None and tài_nguyên.setup is not setup:
        raise ValueError("Cached resources must belong to this exact setup snapshot.")
    detailed = chế_độ == "chan_doan"
    objects = None
    delta = None
    _validate_policy(setup.chính_sách)
    if id_setup != setup.id_setup:
        raise ValueError("Setup identity mismatch; references from another setup cannot be used.")
    requirements = yêu_cầu_hốc(setup.masks_hốc, setup.mẫu_vật, setup.chính_sách.get("pocket_requirements", {}))
    report = {"schema_version": "setup_inspection.v2", "setup_id": id_setup,
              "policy_status": setup.chính_sách["policy_status"], "production_ready": False,
              "empty_sample_count": setup.nền.số_ảnh_trống, "occupied_sample_count": 1,
              "setup_replay": mã_ảnh(ảnh) == setup.mã_ảnh_setup_có_vật,
              "pockets": [], "unassigned_candidates": [], "requirements": requirements,
              "setup_complete": all(row["setup_complete"] for row in requirements.values()),
              "calibration": setup.chính_sách.get("calibration", {"status": "UNMEASURED"}),
              "execution": {"output_mode": chế_độ, "prepared_setup": tài_nguyên is not None,
                            "skipped_stages": [], "geometry_calls": 0}}

    def finish(aligned_image, dense_mask, valid_mask, raw=None, corrected_image=None):
        report["task_observability"] = khả_năng_đo(report["quality"])
        for row in report["pockets"]:
            row["task_observability"] = khả_năng_đo(report["quality"], report.get("quality_by_pocket", {}).get(row["pocket_id"]))
            evidence = row.get("region_evidence", {})
            row["small_evidence_status"] = ("POTENTIAL_SMALL_CHANGE_NOT_PROVEN_EMPTY"
                if row.get("state") == "TRONG" and evidence.get("raw_inside_pixels", 0) > 0 else "SEE_REGION_EVIDENCE")
        unresolved = [row["pocket_id"] for row in report["pockets"]
                      if row["small_evidence_status"] == "POTENTIAL_SMALL_CHANGE_NOT_PROVEN_EMPTY"]
        if unresolved:
            report["summary"]["needs_review"] = True
            report["summary"]["small_change_review_pockets"] = unresolved
            if not report.get("setup_replay"):
                report["tray_state"] = "CO_LOI_VA_CAN_XAC_NHAN" if report["summary"]["has_known_defect"] else "CAN_XAC_NHAN"
        result = KếtQuảKiểmTraSetup(report, aligned_image, dense_mask, valid_mask,
                                   raw if detailed else None, corrected_image if detailed else None,
                                   objects if detailed else None, delta.delta if detailed and delta is not None else None)
        report["performance"] = meter.kết_quả()
        report["performance"]["retained_result_array_bytes"] = byte_mảng_giữ_lại(result)
        report["performance"]["memory_note"] = "Unique ndarray buffers retained by result; not total or peak process RAM."
        return result
    if ảnh.dtype != np.uint8 or ảnh.shape != setup.nền.ảnh_nền.shape:
        raise ValueError("Inspection must match the rectified setup geometry.")
    try:
        with meter.bước("alignment"):
            aligned = _aligner(setup.chính_sách).căn_chỉnh(setup.nền.ảnh_nền, ảnh, setup.nền.mask_ổn_định,
                                               tài_nguyên.gray_nền if tài_nguyên else None)
        with meter.bước("illumination_delta"):
            delta = tách_theo_nền_cố_định(setup.nền, aligned.ảnh_đã_căn_chỉnh, aligned.mask_hợp_lệ,
                                       setup.chính_sách.get("illumination"),
                                       tài_nguyên.lab_nền if tài_nguyên else None)
    except ValueError as error:
        report["quality"] = {"đạt": False, "lý_do": ["ALIGNMENT_FAILED"], "detail": str(error)}
        report["pockets"] = [{"pocket_id": key, "state": "CAN_XAC_NHAN_ANH"} for key in setup.masks_hốc]
        report["tray_state"] = "CAN_XAC_NHAN_ANH"
        report["execution"]["skipped_stages"] = ["local_quality", "objects", "geometry", "ai"]
        report["summary"] = {"has_known_defect": False, "needs_review": True,
                             "setup_complete": report["setup_complete"], "production_ready": False}
        zeros = np.zeros(ảnh.shape[:2], np.uint8)
        return finish(ảnh.copy(), zeros, zeros)
    with meter.bước("global_quality"):
        quality = kiểm_tra_chất_lượng(setup.nền, aligned, delta, setup.masks_hốc, setup.chính_sách["quality"])
    report["quality"] = asdict(quality)
    report["illumination"] = delta.bù_sáng
    corrected = None
    if detailed:
        with meter.bước("diagnostic_conversion"):
            corrected = cv2.cvtColor(delta.lab_đã_bù.astype(np.uint8), cv2.COLOR_LAB2BGR)
    if not quality.đạt:
        report["pockets"] = [{"pocket_id": key, "state": "CAN_XAC_NHAN_ANH"} for key in setup.masks_hốc]
        report["tray_state"] = "CAN_XAC_NHAN_ANH"
        report["execution"]["skipped_stages"] = ["local_quality", "objects", "geometry", "ai"]
        report["quality_by_pocket"] = {}
        report["summary"] = {"has_known_defect": False, "needs_review": True,
                             "setup_complete": report["setup_complete"], "production_ready": False}
        with meter.bước("diagnostic_mask"):
            dense = BộLọcNhiễuMậtĐộ().lọc(delta.mask) if detailed else np.zeros(ảnh.shape[:2], np.uint8)
        return finish(aligned.ảnh_đã_căn_chỉnh, dense, aligned.mask_hợp_lệ, delta.mask, corrected)
    with meter.bước("local_quality"):
        local = kiểm_tra_ánh_sáng_hốc(setup.nền, aligned.ảnh_đã_căn_chỉnh, delta,
                                     aligned.mask_hợp_lệ, setup.masks_hốc, setup.chính_sách.get("illumination"), tài_nguyên)
    report["quality_by_pocket"] = local
    with meter.bước("density_filter"):
        dense = BộLọcNhiễuMậtĐộ().lọc(delta.mask)
    with meter.bước("objects_assignment"):
        objects = _objects(dense, setup.masks_hốc)
        assigned, ambiguous, unassigned = _assign(objects, setup.masks_hốc, setup.chính_sách["pocket"])
    report["candidate_regions"] = {item.id_vật: list(cv2.boundingRect(item.mask_lõi)) for item in objects.các_vật}
    report["candidates"] = [{"id": item.id_vật, "bbox_xywh": list(item.bbox_xywh),
                              "changed_core_pixels": item.pixel_lõi, "envelope_pixels": item.pixel_bao,
                              "assigned_pockets": [key for key, items in assigned.items()
                                                   if any(candidate is item for candidate in items)]}
                             for item in objects.các_vật]
    report["unassigned_candidates"] = unassigned
    report["small_change_pixels_retained"] = int(np.count_nonzero(objects.mask_thay_đổi_nhỏ))
    for pocket_id, candidates in assigned.items():
        pocket_policy = _pocket_policy(setup.chính_sách, pocket_id)
        evidence = đo_bằng_chứng_vùng(delta.mask, dense, setup.masks_hốc[pocket_id],
                                      setup.chính_sách.get("evidence", {"edge_width_fraction": 0.04, "edge_dominance_fraction": 0.8}))
        requirement = requirements[pocket_id]
        if not local.get(pocket_id, {"đạt": True})["đạt"]:
            row = {"state": "CAN_XAC_NHAN_ANH", "reasons": local[pocket_id]["lý_do"]}
        elif pocket_id in ambiguous or len(candidates) > 1:
            row = {"state": "CAN_XAC_NHAN_NHIEU_BIEN" if evidence["edge_dominated"] else "CAN_XAC_NHAN_GAN_HOC",
                   "reasons": ["MULTIPLE_CANDIDATES_OR_POCKETS"],
                   "candidate_ids": [item.id_vật for item in candidates]}
        elif not candidates:
            coverage = float(evidence["dense_inside_pixels"] / np.count_nonzero(setup.masks_hốc[pocket_id]))
            row = {"state": "TRONG" if coverage <= pocket_policy["empty_coverage_max"] else "CAN_XAC_NHAN_IT_PIXEL", "dense_coverage": coverage}
        elif pocket_id not in setup.mẫu_vật:
            row = {"state": "SAI_YEU_CAU_TRONG_THU_NGHIEM" if requirement["mode"] == "MUST_BE_EMPTY" else "CHUA_CO_MAU_VAT_SETUP"}
        else:
            with meter.bước("geometry_profiles"):
                row = đánh_giá_hốc(setup.mẫu_vật[pocket_id], candidates[0], setup.masks_hốc[pocket_id],
                                  aligned.ảnh_đã_căn_chỉnh, pocket_policy, setup.chính_sách.get("decision"),
                                  tài_nguyên.profiles.get(pocket_id) if tài_nguyên else None, detailed)
            report["execution"]["geometry_calls"] += 1
            if report["setup_replay"]:
                row["diagnostic_state"] = row["state"]
                row["state"] = "TU_SO_SETUP_KHONG_PHAI_KIEM_CHUNG"
        row["pocket_id"] = pocket_id
        row["candidate_count"] = len(candidates)
        row["dense_changed_pixels"] = evidence["dense_inside_pixels"]
        row["region_evidence"] = evidence
        row["requirement"] = requirement
        row["occupancy_requirement"] = ("THIEU_VAT" if row["state"] == "TRONG" and requirement["mode"] == "REQUIRED"
                                        else "CHUA_HOAN_TAT_SETUP" if not requirement["setup_complete"]
                                        else "TRONG_DUOC_PHEP" if row["state"] == "TRONG" else "XEM_KET_QUA_KIEM_TRA")
        report["pockets"].append(row)
    tổng_kết_kiểm_tra(report)
    if "FOCUS_POSSIBLY_SOFT" in quality.cảnh_báo:
        report["summary"]["needs_review"] = True
        report["summary"]["quality_review_reasons"] = ["FOCUS_POSSIBLY_SOFT"]
        if not report["setup_replay"]:
            report["tray_state"] = "CAN_CHUP_LAI_ANH"
    return finish(aligned.ảnh_đã_căn_chỉnh, dense, aligned.mask_hợp_lệ, delta.mask, corrected)
