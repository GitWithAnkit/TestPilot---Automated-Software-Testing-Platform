from flask import Flask
app = Flask(__name__)
@app.get("/")
def index():
    return "OK"
raise RuntimeError("Missing application configuration")
