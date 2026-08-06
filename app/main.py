import json
from decimal import Decimal

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

import cart
from database import get_db
from models import Order, OrderItem, OrderStatus, Product
from seed_data import seed
from tasks import process_order

app = FastAPI(title="ForgeCart")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

PRODUCTS_CACHE_KEY = "cache:products:all"
PRODUCTS_CACHE_TTL = 30  # seconds — short TTL so stock changes show up quickly


@app.on_event("startup")
def on_startup():
    seed()


@app.get("/health")
def health():
    return {"status": "ok"}


def _get_or_set_cart_id(request: Request, response) -> str:
    cart_id = request.cookies.get(cart.CART_COOKIE_NAME)
    if not cart_id:
        cart_id = cart.new_cart_id()
        response.set_cookie(cart.CART_COOKIE_NAME, cart_id, max_age=cart.CART_TTL_SECONDS)
    return cart_id


def _cached_products(db: Session):
    """Cache-aside pattern: read from Redis first, fall back to Postgres."""
    raw = cart.r.get(PRODUCTS_CACHE_KEY)
    if raw:
        return json.loads(raw), True

    products = db.query(Product).order_by(Product.category, Product.name).all()
    payload = [
        {
            "id": p.id, "sku": p.sku, "name": p.name, "category": p.category,
            "description": p.description, "price": float(p.price),
            "stock": p.stock, "icon": p.icon,
        }
        for p in products
    ]
    cart.r.setex(PRODUCTS_CACHE_KEY, PRODUCTS_CACHE_TTL, json.dumps(payload))
    return payload, False


@app.get("/")
def index(request: Request, db: Session = Depends(get_db)):
    products, from_cache = _cached_products(db)
    categories = sorted({p["category"] for p in products})
    response = templates.TemplateResponse(
        "index.html",
        {
            "request": request, "products": products,
            "categories": categories, "from_cache": from_cache,
        },
    )
    _get_or_set_cart_id(request, response)
    return response


@app.get("/product/{product_id}")
def product_detail(product_id: int, request: Request, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    response = templates.TemplateResponse(
        "product_detail.html", {"request": request, "product": product}
    )
    _get_or_set_cart_id(request, response)
    return response


@app.post("/cart/add/{product_id}")
def add_to_cart(product_id: int, request: Request, qty: int = Form(1)):
    response = RedirectResponse(url="/cart", status_code=303)
    cart_id = _get_or_set_cart_id(request, response)
    cart.add_item(cart_id, product_id, qty)
    return response


@app.post("/cart/update/{product_id}")
def update_cart(product_id: int, request: Request, qty: int = Form(...)):
    response = RedirectResponse(url="/cart", status_code=303)
    cart_id = _get_or_set_cart_id(request, response)
    cart.set_item(cart_id, product_id, qty)
    return response


@app.post("/cart/remove/{product_id}")
def remove_from_cart(product_id: int, request: Request):
    response = RedirectResponse(url="/cart", status_code=303)
    cart_id = _get_or_set_cart_id(request, response)
    cart.remove_item(cart_id, product_id)
    return response


@app.get("/cart")
def view_cart(request: Request, db: Session = Depends(get_db)):
    response = templates.TemplateResponse("cart.html", {"request": request, "lines": [], "total": 0})
    cart_id = _get_or_set_cart_id(request, response)
    items = cart.get_items(cart_id)

    lines = []
    total = Decimal("0.00")
    for product_id, qty in items.items():
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            continue
        subtotal = product.price * qty
        total += subtotal
        lines.append({"product": product, "qty": qty, "subtotal": subtotal})

    response = templates.TemplateResponse(
        "cart.html", {"request": request, "lines": lines, "total": total}
    )
    response.set_cookie(cart.CART_COOKIE_NAME, cart_id, max_age=cart.CART_TTL_SECONDS)
    return response


@app.post("/checkout")
def checkout(request: Request, db: Session = Depends(get_db)):
    cart_id = request.cookies.get(cart.CART_COOKIE_NAME)
    if not cart_id:
        return RedirectResponse(url="/cart", status_code=303)

    items = cart.get_items(cart_id)
    if not items:
        return RedirectResponse(url="/cart", status_code=303)

    order_lines = []
    total = Decimal("0.00")
    for product_id, qty in items.items():
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            continue
        total += product.price * qty
        order_lines.append((product, qty))

    order = Order(status=OrderStatus.PENDING, total=total)
    db.add(order)
    db.flush()  # get order.id before commit

    for product, qty in order_lines:
        db.add(OrderItem(
            order_id=order.id, product_id=product.id,
            product_name=product.name, unit_price=product.price, quantity=qty,
        ))
    db.commit()
    db.refresh(order)

    cart.clear(cart_id)
    process_order.delay(order.id)  # hand off to Celery worker

    return RedirectResponse(url=f"/order/{order.id}", status_code=303)


@app.get("/order/{order_id}")
def order_status_page(order_id: int, request: Request, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    return templates.TemplateResponse("order_status.html", {"request": request, "order": order})


@app.get("/api/order/{order_id}/status")
def order_status_api(order_id: int, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return JSONResponse({"error": "not found"}, status_code=404)
    return {
        "status": order.status.value,
        "order_number": order.order_number,
        "failure_reason": order.failure_reason,
    }
