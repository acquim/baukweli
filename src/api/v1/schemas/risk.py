"""Risk prediction Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel


class RiskPredictionBuilding(BaseModel):
    building_id: UUID
    address: str | None = None
    erp_id: str | None = None
    current_risk: float
    predicted_risk: float
    trajectory: str  # rising, stable, declining
    confidence: float
    contributing_factors: list[str]
    factor_breakdown: dict[str, float] | None = None


class RiskPredictionResponse(BaseModel):
    buildings: list[RiskPredictionBuilding]
    portfolio_avg_predicted_risk: float
    buildings_rising: int
    buildings_declining: int
