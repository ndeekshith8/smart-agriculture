from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.db import get_db
from app.market.schemas import (
    MarketPriceResponse, ProfitEstimateRequest, ProfitEstimateResponse,
)
from app.models import MarketPrice, User

router = APIRouter(prefix="/market", tags=["Market information"])


def _price_response(record: MarketPrice) -> MarketPriceResponse:
    return MarketPriceResponse(
        id=record.id,
        crop_name=record.crop_name,
        variety=record.variety,
        grade=record.grade,
        market_name=record.market_name,
        district=record.district,
        state=record.state,
        min_price=record.min_price,
        max_price=record.max_price,
        modal_price=record.modal_price,
        price_unit="quintal",
        published_on=record.published_on,
        source_name=record.source_name,
        source_url=record.source_url,
        is_stale=record.published_on < date.today() - timedelta(days=7),
    )


@router.get("/prices", response_model=list[MarketPriceResponse])
def search_market_prices(
    crop_name: str | None = Query(default=None, min_length=2, max_length=100),
    district: str | None = Query(default=None, min_length=2, max_length=120),
    state: str | None = Query(default=None, min_length=2, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("farmer")),
):
    query = select(MarketPrice)
    if crop_name:
        query = query.where(func.lower(MarketPrice.crop_name) == crop_name.strip().lower())
    if district:
        query = query.where(func.lower(MarketPrice.district) == district.strip().lower())
    if state:
        query = query.where(func.lower(MarketPrice.state) == state.strip().lower())
    records = db.scalars(
        query.order_by(MarketPrice.published_on.desc(), MarketPrice.created_at.desc()).limit(100)
    ).all()
    return [_price_response(record) for record in records]


@router.post("/profit-estimate", response_model=ProfitEstimateResponse)
def estimate_profit(
    payload: ProfitEstimateRequest,
    current_user: User = Depends(require_roles("farmer")),
):
    cents = Decimal("0.01")
    quantity = payload.quantity_quintals
    gross = (quantity * payload.selling_price_per_quintal).quantize(cents, rounding=ROUND_HALF_UP)
    cost_fields = (
        payload.transport_cost,
        payload.loading_unloading_cost,
        payload.mandi_fees,
        payload.weighing_cost,
        payload.toll_cost,
        payload.spoilage_cost,
        payload.other_costs,
    )
    total_costs = sum(cost_fields, Decimal("0")).quantize(cents, rounding=ROUND_HALF_UP)
    net_profit = (gross - total_costs).quantize(cents, rounding=ROUND_HALF_UP)
    breakeven = (total_costs / quantity).quantize(cents, rounding=ROUND_HALF_UP)
    return ProfitEstimateResponse(
        crop_name=payload.crop_name,
        quantity_quintals=quantity,
        selling_price_per_quintal=payload.selling_price_per_quintal,
        gross_revenue=gross,
        transport_cost=payload.transport_cost,
        loading_unloading_cost=payload.loading_unloading_cost,
        mandi_fees=payload.mandi_fees,
        weighing_cost=payload.weighing_cost,
        toll_cost=payload.toll_cost,
        spoilage_cost=payload.spoilage_cost,
        other_costs=payload.other_costs,
        total_costs=total_costs,
        estimated_net_profit=net_profit,
        breakeven_price_per_quintal=breakeven,
        estimate_note="This is an estimate based on the values entered. Confirm the final market price and all charges before selling.",
    )
