"""ORM 对象 -> 前端驼峰 JSON 的序列化工具。"""
from typing import Any, Dict, List

from app.models import Agent, Campaign, PriceAlert, Product, PromoteTask, Review


def _camelize(snake: str) -> str:
    parts = snake.split("_")
    return parts[0] + "".join(p.title() for p in parts[1:])


def _row(obj) -> Dict[str, Any]:
    """列名转驼峰的原始字典。"""
    return {_camelize(c.name): getattr(obj, c.name) for c in obj.__table__.columns}


def product_public(p: Product) -> Dict[str, Any]:
    d = _row(p)
    return {
        "id": d["id"],
        "name": d["name"],
        "image": d["image"],
        "price": d["price"],
        "originalPrice": d["originalPrice"],
        "category": d["category"],
        "brand": d["brand"],
        "rating": d["rating"],
        "reviewCount": d["reviewCount"],
        "salesCount": d["salesCount"],
        "specs": d["specs"] or {},
        "tags": d["tags"] or [],
        "shop": d["shop"],
    }


def review_public(r: Review) -> Dict[str, Any]:
    d = _row(r)
    return {
        "id": d["id"],
        "productId": d["productId"],
        "userName": d["userName"],
        "avatar": d["avatar"],
        "rating": d["rating"],
        "content": d["content"],
        "images": d["images"] or [],
        "createdAt": d["createdAt"],
        "sentiment": d["sentiment"],
        "aspects": d["aspects"] or [],
    }


def price_alert_public(pa: PriceAlert) -> Dict[str, Any]:
    d = _row(pa)
    return {
        "id": d["id"],
        "productId": d["productId"],
        "productName": d["productName"],
        "productImage": d["productImage"],
        "currentPrice": d["currentPrice"],
        "targetPrice": d["targetPrice"],
        "lowestPrice": d["lowestPrice"],
        "historyPrices": d["historyPrices"] or [],
        "status": d["status"],
        "createdAt": d["createdAt"],
    }


def agent_public(a: Agent) -> Dict[str, Any]:
    d = _row(a)
    return {
        "id": d["id"],
        "name": d["name"],
        "type": d["type"],
        "status": d["status"],
        "description": d["description"],
        "icon": d["icon"],
        "metrics": d["metrics"] or [],
        "logs": d["logs"] or [],
    }


def campaign_public(c: Campaign) -> Dict[str, Any]:
    d = _row(c)
    return {
        "id": d["id"],
        "name": d["name"],
        "status": d["status"],
        "budget": d["budget"],
        "spent": d["spent"],
        "startDate": d["startDate"],
        "endDate": d["endDate"],
        "targetAudience": d["targetAudience"] or {},
        "products": d["products"] or [],
        "metrics": d["metrics"] or {},
        "agentResults": d["agentResults"] or [],
    }


def promote_task_public(t: PromoteTask) -> Dict[str, Any]:
    d = _row(t)
    return {
        "id": d["id"],
        "status": d["status"],
        "currentStep": d["currentStep"],
        "totalSteps": d["totalSteps"],
        "steps": d["steps"] or [],
        "result": d["result"],
        "createdAt": d["createdAt"],
    }
