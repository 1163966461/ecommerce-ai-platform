"""投放计划接口。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Campaign
from app.serializers import campaign_public

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


@router.get("")
def list_campaigns(id: str = Query(None), db: Session = Depends(get_db)):
    if id:
        campaign = db.query(Campaign).filter(Campaign.id == id).first()
        if not campaign:
            return {"success": False, "error": "投放计划不存在"}
        return {"success": True, "data": campaign_public(campaign)}

    campaigns = db.query(Campaign).all()
    return {"success": True, "data": [campaign_public(c) for c in campaigns]}
