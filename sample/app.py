from fastapi import FastAPI, Depends

app = FastAPI()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/products")
def list_products():
    return []


@app.post("/orders")
def create_order():
    return {}


@app.delete("/admin/users/{user_id}")
def delete_user(user_id: int):
    return {}


@app.post("/payments/refund")
def refund_payment():
    return {}


@app.get("/admin/stats", dependencies=[Depends(lambda: None)])
def admin_stats():
    return {}
