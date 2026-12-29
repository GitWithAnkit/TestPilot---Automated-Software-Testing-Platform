from flask import Flask, request
from totals import charge

app = Flask(__name__)

@app.post("/checkout")
def checkout():
    cart = request.get_json()
    if "price" not in cart:
        return {"error": "missing price"}, 400
    return {"total": charge(cart["price"], cart.get("coupon", 0))}

@app.get("/currency")
def currency():
    return {"currency": "USD"}
