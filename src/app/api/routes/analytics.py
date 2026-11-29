from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.app.api.deps import get_db
from src.app.core.database import engine
from src.app.schemas.analytics import (
    AnalyticsQueryRequest,
    AnalyticsQueryResponse,
    SchemaOverviewResponse,
)
from src.app.services.analytics.analytics_service import BusinessAnalyticsService
from src.app.services.analytics.schema_inspector import (
    SCHEMA_DOCUMENTATION,
    get_approved_tables,
)

router = APIRouter(prefix="/analytics", tags=["Business Data Analytics"])


@router.post("/query", response_model=AnalyticsQueryResponse, status_code=status.HTTP_200_OK)
def query_business_analytics(
    payload: AnalyticsQueryRequest,
    db: Session = Depends(get_db),
) -> AnalyticsQueryResponse:
    """Translates a natural language business question into validated read-only SQL, executes it, and returns results with insights."""
    service = BusinessAnalyticsService(db)
    result = service.query(
        question=payload.question,
        max_rows=payload.max_rows or 50,
    )
    return AnalyticsQueryResponse.model_validate(result)


@router.get("/schema", response_model=SchemaOverviewResponse)
def get_analytics_schema() -> SchemaOverviewResponse:
    """Returns approved analytics tables and schema context."""
    return SchemaOverviewResponse(
        dialect=engine.dialect.name,
        approved_tables=get_approved_tables(),
        schema_documentation=SCHEMA_DOCUMENTATION.strip(),
    )


@router.get("/preview/{table_name}", status_code=status.HTTP_200_OK)
def preview_table_dataset(
    table_name: str,
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """Visualizes live sample data for an approved relational analytics table."""
    approved = get_approved_tables()
    if table_name.lower() not in approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Table '{table_name}' is not in approved analytics whitelist ({list(approved.keys())})",
        )

    # Safely select rows from approved table name
    sql = text(f"SELECT * FROM {table_name.lower()} LIMIT :limit")
    res = db.execute(sql, {"limit": limit})
    rows = [dict(row._mapping) for row in res.fetchall()]
    columns = list(rows[0].keys()) if rows else []

    # Get total count
    count_sql = text(f"SELECT COUNT(*) FROM {table_name.lower()}")
    total_count = db.execute(count_sql).scalar() or 0

    return {
        "table_name": table_name.lower(),
        "total_rows": total_count,
        "sample_count": len(rows),
        "columns": columns,
        "rows": rows,
    }
