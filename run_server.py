"""Entrypoint to run the Smart Tool Cabinet 4-layer FastAPI server."""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.layer4_interface.app:app", host="127.0.0.1", port=8000, reload=False)
