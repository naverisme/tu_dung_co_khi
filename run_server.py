"""Entrypoint to run the Smart Vision Carousel FastAPI web server."""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.system.app.main:app", host="127.0.0.1", port=8000, reload=False)
