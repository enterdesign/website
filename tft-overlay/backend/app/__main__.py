import uvicorn

from .config import HOST, PORT

if __name__ == "__main__":
    # Loopback only: the backend has nothing to share beyond this machine.
    uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="info")
