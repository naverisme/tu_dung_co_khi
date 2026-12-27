"""Diem khoi chay may chu FastAPI doc lap cho tu dung cu co khi (4 tang)."""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.tang_4_giao_dien.app:app", host="127.0.0.1", port=8000, reload=False)
