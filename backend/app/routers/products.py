"""商品与对比接口。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.schemas import CompareRequest
from app.serializers import product_public

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("")
def list_products(
    category: str = Query(None, description="按类目筛选"),
    id: str = Query(None, description="按 ID 查询"),
    db: Session = Depends(get_db),
):
    if id:
        product = db.query(Product).filter(Product.id == id).first()
        if not product:
            return {"success": False, "error": "商品不存在"}
        return {"success": True, "data": product_public(product)}

    query = db.query(Product)
    if category:
        query = query.filter(Product.category == category)
    return {"success": True, "data": [product_public(p) for p in query.all()]}


@router.post("")
def compare_products(body: CompareRequest, db: Session = Depends(get_db)):
    if len(body.ids) < 2:
        return {"success": False, "error": "至少选择2件商品进行对比"}

    products = db.query(Product).filter(Product.id.in_(body.ids)).all()
    products = [p for p in products if p.id in body.ids]
    if len(products) < 2:
        return {"success": False, "error": "至少选择2件商品进行对比"}
    # 保持请求顺序
    products.sort(key=lambda p: body.ids.index(p.id))

    dimensions = ["性价比", "品质", "口碑", "销量", "售后"]
    scores = {}
    for p in products:
        review_count = p.review_count or 0
        scores[p.id] = {
            "性价比": min(100, round((p.original_price / p.price) * 50)),
            "品质": min(100, round(p.rating * 20)),
            "口碑": min(100, round((review_count / 1000) * 7)),
            "销量": min(100, round((p.sales_count or 0) / 10000 * 10)),
            # 售后得分由评分与评价量确定性推导（不再使用随机数）
            "售后": min(100, round(p.rating * 19 + min(5, review_count / 3000))),
        }

    totals = {p.id: sum(scores[p.id].values()) for p in products}
    ranked = sorted(products, key=lambda p: totals[p.id], reverse=True)
    best = ranked[0]
    top_dims = sorted(scores[best.id].items(), key=lambda kv: kv[1], reverse=True)[:2]
    parts = [
        f"{best.name} 综合得分 {totals[best.id]} 分（满分 500），"
        f"在{'、'.join(name for name, _ in top_dims)}维度领先"
    ]
    if len(ranked) > 1:
        second = ranked[1]
        gap = totals[best.id] - totals[second.id]
        if gap <= 6:
            parts.append(
                f"与 {second.name}（{totals[second.id]} 分）差距较小，建议结合价格与库存进一步权衡"
            )
        else:
            parts.append(f"领先 {second.name} {gap} 分")

    return {
        "success": True,
        "data": {
            "products": [product_public(p) for p in products],
            "dimensions": dimensions,
            "scores": scores,
            "recommendation": "；".join(parts) + "。",
        },
    }
