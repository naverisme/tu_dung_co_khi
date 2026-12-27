"""Known defects and unresolved evidence remain separate at tray level."""


def tổng_kết_kiểm_tra(report: dict) -> None:
    defects = [{"pocket_id": row["pocket_id"], "state": row["state"],
                "occupancy_requirement": row.get("occupancy_requirement")}
               for row in report["pockets"]
               if row["state"].startswith("SAI_") or row.get("occupancy_requirement") == "THIEU_VAT"]
    review = [row["pocket_id"] for row in report["pockets"]
              if row["state"].startswith(("CAN_XAC_NHAN", "CHUA_CO_MAU"))]
    needs_review = bool(review or report.get("unassigned_candidates"))
    report["defects"] = defects
    report["summary"] = {"has_known_defect": bool(defects), "needs_review": needs_review,
                         "review_pocket_ids": review, "setup_complete": report["setup_complete"],
                         "production_ready": False}
    if report.get("setup_replay"):
        report["tray_state"] = "TU_SO_SETUP_KHONG_PHAI_KIEM_CHUNG"
    elif defects and needs_review:
        report["tray_state"] = "CO_LOI_VA_CAN_XAC_NHAN"
    elif needs_review:
        report["tray_state"] = "CAN_XAC_NHAN"
    elif any(row.get("occupancy_requirement") == "THIEU_VAT" for row in report["pockets"]):
        report["tray_state"] = "THIEU_VAT_THU_NGHIEM"
    elif defects:
        report["tray_state"] = "SAI_VI_TRI_HOAC_DO_PHU_THU_NGHIEM"
    elif not report["setup_complete"]:
        report["tray_state"] = "CHUA_HOAN_TAT_SETUP"
    else:
        report["tray_state"] = "DAT_CAC_HOC_DA_DANG_KY_THU_NGHIEM"
