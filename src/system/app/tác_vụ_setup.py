"""Execute captured setup uploads outside the HTTP request lifetime."""

import asyncio
from io import BytesIO

from fastapi import HTTPException, Request, UploadFile


def chạy_tác_vụ_setup(source: bytes, empty_source: bytes, request_id: str, setup_id: str,
                     empty_corners_json: str, occupied_corners_json: str, pockets_json: str,
                     camera_id: str, frame_id: str | None, on_core_ready):
    from .vision_setup_routes import run_offline_setup

    request = Request({"type": "http", "method": "POST", "path": "/api/vision-setup/run"})
    request.state.on_setup_core_ready = on_core_ready
    request.state.setup_request_id = request_id
    empty = UploadFile(BytesIO(empty_source), filename="empty-source")
    occupied = UploadFile(BytesIO(source), filename="occupied-source")
    try:
        response = asyncio.run(run_offline_setup(request=request, empty_image=empty, occupied_image=occupied,
            setup_id=setup_id, empty_corners_json=empty_corners_json, occupied_corners_json=occupied_corners_json,
            pockets_json=pockets_json, camera_id=camera_id, frame_id=frame_id))
        return {**response, "inspection_id": response["run_id"], "request_id": request_id}
    except HTTPException as error:
        raise ValueError(str(error.detail)) from error
    finally:
        empty.file.close()
        occupied.file.close()
