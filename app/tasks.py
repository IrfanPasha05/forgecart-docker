import time

from celery_app import celery_app
from database import SessionLocal
from models import Order, OrderStatus, Product


@celery_app.task(name="tasks.process_order", bind=True)
def process_order(self, order_id: int):
    """
    Simulates a real order pipeline:
      pending -> processing -> stock check -> confirmed / failed
    Each stage is persisted to Postgres so the frontend can poll live status.
    """
    db = SessionLocal()
    try:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return {"error": "order not found"}

        # Stage 1: mark as processing (simulates payment authorization)
        order.status = OrderStatus.PROCESSING
        db.commit()
        time.sleep(3)

        # Stage 2: verify and decrement stock for each line item
        for item in order.items:
            product = db.query(Product).filter(Product.id == item.product_id).first()
            if not product or product.stock < item.quantity:
                order.status = OrderStatus.FAILED
                order.failure_reason = f"Insufficient stock for {item.product_name}"
                db.commit()
                return {"status": "failed", "reason": order.failure_reason}
        time.sleep(2)

        for item in order.items:
            product = db.query(Product).filter(Product.id == item.product_id).first()
            product.stock -= item.quantity

        # Stage 3: confirm
        order.status = OrderStatus.CONFIRMED
        db.commit()
        time.sleep(1)

        return {"status": "confirmed", "order_number": order.order_number}
    finally:
        db.close()
