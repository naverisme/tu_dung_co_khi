"""Transaction intent is separate from image measurements and PLC permissions."""


def đối_soát_giao_dịch(before: dict, after: dict, action: str, pocket_id: str) -> dict:
    if action not in ("BORROW", "RETURN"):
        raise ValueError("Hành động phải là BORROW hoặc RETURN.")
    identity = ("setup_run_id", "profile_revision", "tray_id", "camera_id")
    if any(before.get(key) != after.get(key) for key in identity):
        raise ValueError("Hai ảnh phải dùng cùng khay, revision và camera.")
    first = {row["pocket_id"]: row for row in before["pockets"]}
    second = {row["pocket_id"]: row for row in after["pockets"]}
    if pocket_id not in first or pocket_id not in second:
        raise ValueError("Hốc giao dịch không thuộc profile khay.")
    reasons = []
    if not before["quality"]["đạt"] or not after["quality"]["đạt"]:
        reasons.append("IMAGE_NOT_MEASURABLE")
    if before.get("unassigned_candidates") or after.get("unassigned_candidates"):
        reasons.append("UNASSIGNED_CANDIDATES")
    if before.get("source_image_sha256") == after.get("source_image_sha256"):
        reasons.append("SAME_SOURCE_IS_NOT_A_TRANSACTION")

    def occupied(row):
        return row.get("candidate_count") == 1 and row.get("state") not in (
            "CAN_XAC_NHAN_ANH", "CAN_XAC_NHAN_GAN_HOC", "CAN_XAC_NHAN_NHIEU_BIEN", "TRONG")

    def empty(row):
        return row.get("state") == "TRONG" and row.get("region_evidence", {}).get("raw_inside_pixels", 0) == 0

    expected = (occupied(first[pocket_id]) and empty(second[pocket_id]) if action == "BORROW"
                else empty(first[pocket_id]) and occupied(second[pocket_id]))
    if not expected:
        reasons.append("TARGET_TRANSITION_UNCONFIRMED")
    changes = [key for key in first if key != pocket_id and
               (first[key].get("state") == "TRONG", first[key].get("candidate_count")) !=
               (second[key].get("state") == "TRONG", second[key].get("candidate_count"))]
    if changes:
        reasons.append("OTHER_POCKETS_CHANGED")
    if any(row.get("state", "").startswith(("SAI_", "CAN_XAC_NHAN", "CHUA_"))
           for key, row in second.items() if key != pocket_id or action == "RETURN"):
        reasons.append("OBJECT_VERIFICATION_INCOMPLETE")
    return {"action": action, "target_pocket_id": pocket_id, "other_changed_pockets": changes,
            "observed_expected_transition": expected, "reasons": reasons,
            "state": "REVIEW_NOT_CALIBRATED", "transaction_applied": False,
            "plc_written": False, "production_ready": False,
            "note": "Measurements are reusable; inventory/safety permissions require validated policy and identity."}
