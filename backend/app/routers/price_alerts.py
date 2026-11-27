"""降价提醒接口。"""

import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import PriceAlert, Product
from app.schemas import PriceAlertRequest
from app.serializers import price_alert_public

router = APIRouter(prefix="/api/price-alerts", tags=["price-alerts"])


@router.get("")
def list_alerts(db: Session = Depends(get_db)):
    alerts = db.query(PriceAlert).all()
    return {"success": True, "data": [price_alert_public(a) for a in alerts]}


@router.post("")
def create_alert(body: PriceAlertRequest, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == body.productId).first()
    if not product:
        return {"success": False, "error": "商品不存在"}

    from datetime import date

    alert = PriceAlert(
        id=f"pa-{int(time.time() * 1000)}",
        product_id=product.id,
        product_name=product.name,
        product_image=product.image,
        current_price=product.price,
        target_price=body.targetPrice,
        lowest_price=round(body.targetPrice * 0.9),
        history_prices=[],
        status="active",
        created_at=date.today().isoformat(),
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return {"success": True, "data": price_alert_public(alert)}
