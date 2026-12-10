import uvicorn

from .config import HOST, PORT

if __name__ == "__main__":
    # Tylko loopback: backend nie ma nic do udostępniania poza tą maszyną.
    uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="info")
