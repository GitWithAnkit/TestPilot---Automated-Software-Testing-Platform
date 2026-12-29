from fastapi import FastAPI
from stock import available
app = FastAPI()

@app.get("/inventory")
def inventory(quantity: int):
    return {"available": available(quantity)}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/locations/{site}")
def location(site: str):
    return {"location": site}
