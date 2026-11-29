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
    """Visualizes live sample data for an approved relational table or an uploaded CSV/document dataset."""
    approved = get_approved_tables()
    clean_target = table_name.strip()

    # 1. Check if target is a core approved relational database table
    if clean_target.lower() in approved:
        tbl = clean_target.lower()
        sql = text(f"SELECT * FROM {tbl} LIMIT :limit")
        res = db.execute(sql, {"limit": limit})
        rows = [dict(row._mapping) for row in res.fetchall()]
        columns = list(rows[0].keys()) if rows else []

        count_sql = text(f"SELECT COUNT(*) FROM {tbl}")
        total_count = db.execute(count_sql).scalar() or 0

        return {
            "table_name": tbl,
            "total_rows": total_count,
            "sample_count": len(rows),
            "columns": columns,
            "rows": rows,
        }

    # 2. Check if target is an uploaded document / CSV dataset
    from src.app.models.document import Document, Chunk
    doc = db.query(Document).filter(
        (Document.id == clean_target) | (Document.title == clean_target)
    ).first()

    if doc:
        chunks = (
            db.query(Chunk)
            .filter(Chunk.document_id == doc.id)
            .order_by(Chunk.chunk_index.asc())
            .all()
        )

        parsed_cols = []
        parsed_rows = []

        # Extract markdown table rows if present (e.g. from CSV or table parsers)
        for c in chunks:
            lines = [l.strip() for l in c.content.split("\n") if l.strip()]
            for line in lines:
                if line.startswith("|") and line.endswith("|"):
                    parts = [p.strip() for p in line.split("|")[1:-1]]
                    if all(p == "---" or set(p) == {"-"} for p in parts):
                        continue
                    if not parsed_cols:
                        parsed_cols = parts
                    elif len(parts) == len(parsed_cols):
                        parsed_rows.append(dict(zip(parsed_cols, parts)))

        if not parsed_cols and chunks:
            # Fallback representation of document chunks
            parsed_cols = ["chunk_index", "section", "tokens", "preview"]
            for c in chunks:
                parsed_rows.append({
                    "chunk_index": c.chunk_index,
                    "section": c.section_title or "General",
                    "tokens": c.token_count or len(c.content.split()),
                    "preview": c.content[:200] + "..." if len(c.content) > 200 else c.content,
                })

        return {
            "table_name": doc.title,
            "total_rows": len(parsed_rows),
            "sample_count": len(parsed_rows[:limit]),
            "columns": parsed_cols,
            "rows": parsed_rows[:limit],
        }

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Dataset or table '{table_name}' was not found. Available tables: {list(approved.keys())}",
    )
