from pydantic import BaseModel, ConfigDict, Field, JsonValue

from app.config import settings


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    sub: str
    role: str = "customer"


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class HealthResponse(BaseModel):
    status: str


class InfoResponse(BaseModel):
    app_name: str
    version: str
    description: str
    default_model_name: str
    available_models: list[str]


class ForwardRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    top_k: int = Field(default=5, ge=1, le=100)
    model_name: str = Field(default=settings.DEFAULT_MODEL_NAME, min_length=1)


class ForwardResponse(BaseModel):
    user_id: int
    model_name: str
    recommendations: list[str]


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    model_name: str
    item_id: str
    position: int


class HistoryListResponse(BaseModel):
    items: list[HistoryItem]
    total: int
    limit: int
    offset: int


class DeleteResponse(BaseModel):
    deleted: bool
    detail: str


class StatsResponse(BaseModel):
    total_requests: int
    unique_users: int
    total_recommendations: int
    unique_items: int
    avg_inference_ms: float | None
    p50_inference_ms: float | None
    p90_inference_ms: float | None
    avg_response_ms: float | None
    p50_response_ms: float | None
    p90_response_ms: float | None


class ExperimentResponse(BaseModel):
    model_name: str
    model_version: str
    parameters: dict[str, JsonValue]
    metrics: dict[str, float]
