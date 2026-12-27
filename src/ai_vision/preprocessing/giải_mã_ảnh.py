"""Bound compressed inputs before OpenCV allocates the decoded pixel buffer."""

from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError


def kích_thước_ảnh_nén(content: bytes, max_pixels: int) -> tuple[int, int]:
    """Read codec headers only; decoded geometry is checked again afterwards."""
    if not content or max_pixels < 1:
        raise ValueError("Ảnh rỗng hoặc giới hạn pixel không hợp lệ.")
    try:
        with Image.open(BytesIO(content)) as header:
            width, height = header.size
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError("Không đọc được kích thước ảnh nén an toàn.") from error
    if width < 1 or height < 1 or width * height > max_pixels:
        raise ValueError("Ảnh vượt giới hạn số pixel giải mã; bị chặn trước cấp phát ảnh.")
    return width, height


def kích_thước_ảnh_trên_đĩa(path: Path, max_pixels: int) -> tuple[int, int]:
    """Read a clean reference header without retaining its compressed bytes."""
    try:
        with Image.open(path) as header:
            width, height = header.size
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError("Không đọc được header ảnh tham chiếu.") from error
    if width < 1 or height < 1 or width * height > max_pixels:
        raise ValueError("Ảnh tham chiếu vượt giới hạn số pixel giải mã.")
    return width, height


def giải_mã_ảnh_an_toàn(content: bytes, max_pixels: int) -> np.ndarray:
    width, height = kích_thước_ảnh_nén(content, max_pixels)
    image = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_COLOR)
    # EXIF rotation can exchange width and height but cannot change pixel count.
    if image is None or image.shape[0] * image.shape[1] != width * height:
        raise ValueError("Ảnh không hợp lệ hoặc kích thước giải mã khác header.")
    return image
