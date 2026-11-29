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
    import os
    import csv
    import io
    from sqlalchemy import func
    from src.app.models.document import Document, Chunk

    target_clean = clean_target.strip()
    target_lower = target_clean.lower()
    target_base = os.path.splitext(target_lower)[0]

    doc = db.query(Document).filter(
        (Document.id == target_clean)
        | (Document.title == target_clean)
        | (func.lower(Document.title) == target_lower)
        | (func.lower(Document.title) == target_base)
        | (func.lower(Document.title) == f"{target_base}.csv")
        | (func.lower(Document.title).like(f"%{target_base}%"))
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

        # Strategy A: Extract markdown table rows if present
        for c in chunks:
            lines = [l.strip() for l in c.content.split("\n") if l.strip()]
            for line in lines:
                if line.startswith("|") and line.endswith("|"):
                    parts = [p.strip() for p in line.split("|")[1:-1]]
                    # Skip markdown divider row like |---|---| or |:---|---:|
                    if all(p.replace("-", "").replace(":", "").strip() == "" for p in parts if p):
                        continue
                    if not parsed_cols:
                        parsed_cols = parts
                    elif parts == parsed_cols:
                        continue  # Skip repeated header row
                    elif len(parts) == len(parsed_cols):
                        parsed_rows.append(dict(zip(parsed_cols, parts)))

        # Strategy B: If no markdown table found, check if chunk lines are comma/tab separated
        if not parsed_cols and chunks:
            try:
                all_text = "\n".join(c.content for c in chunks[:5])
                csv_reader = csv.reader(io.StringIO(all_text))
                raw_lines = [r for r in csv_reader if len(r) > 1]
                if len(raw_lines) > 1:
                    parsed_cols = [str(col).strip() for col in raw_lines[0]]
                    for row_parts in raw_lines[1:]:
                        if len(row_parts) == len(parsed_cols):
                            parsed_rows.append(dict(zip(parsed_cols, [str(v).strip() for v in row_parts])))
            except Exception:
                pass

        # Strategy C: Chunk breakdown preview fallback
        if not parsed_cols and chunks:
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
        detail=f"Dataset or table '{table_name}' was not found. Available tables: {approved}",
    )
