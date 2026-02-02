import logging
from fastapi import FastAPI
from app.config import VERSION, BUILD_TIME
from app.routers import webhook

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

app = FastAPI()

@app.get("/")
async def health():
    return {"status": "ok", "version": VERSION, "build_time": BUILD_TIME}

app.include_router(webhook.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
