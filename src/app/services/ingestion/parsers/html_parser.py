import logging
from typing import List
from bs4 import BeautifulSoup

from src.app.core.exceptions import CorruptFileError
from src.app.services.ingestion.base import (
    BaseDocumentParser,
    ExtractedChunk,
    ExtractedTable,
    ExtractionResult,
)
from src.app.services.ingestion.normalizer import (
    estimate_tokens,
    format_chunk_with_context,
    normalize_text,
)

logger = logging.getLogger(__name__)


class HTMLParser(BaseDocumentParser):
    """Extracts clean article text, headings, and tables from HTML web pages."""

    def extract(self, file_bytes: bytes, filename: str) -> ExtractionResult:
        try:
            html_text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                html_text = file_bytes.decode("latin-1", errors="ignore")
            except Exception as exc:
                raise CorruptFileError(
                    f"Failed to decode HTML content: {exc}",
                    details={"filename": filename, "error": str(exc)},
                )

        try:
            soup = BeautifulSoup(html_text, "html.parser")
        except Exception as exc:
            raise CorruptFileError(
                f"Failed to parse HTML document: {exc}",
                details={"filename": filename, "error": str(exc)},
            )

        # 1. Extract metadata
        page_title = ""
        if soup.title and soup.title.string:
            page_title = soup.title.string.strip()
        elif soup.h1:
            page_title = soup.h1.get_text(strip=True)
        else:
            page_title = filename

        meta_desc = ""
        desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find(
            "meta", attrs={"property": "og:description"}
        )
        if desc_tag and desc_tag.get("content"):
            meta_desc = desc_tag["content"].strip()

        extracted_metadata = {
            "title": page_title,
            "description": meta_desc,
            "format": "html",
            "filename": filename,
        }

        # 2. Decompose unwanted tags (scripts, styling, navigation, footers, ads)
        for element in soup([
            "script", "style", "nav", "header", "footer", "aside",
            "noscript", "svg", "iframe", "form", "button", "dialog"
        ]):
            element.decompose()

        chunks: List[ExtractedChunk] = []
        extracted_tables: List[ExtractedTable] = []
        raw_text_parts: List[str] = []
        chunk_idx = 0

        # 3. Extract and parse HTML tables
        tables = soup.find_all("table")
        for table_idx, tbl in enumerate(tables):
            header_row = tbl.find("tr")
            headers = []
            if header_row:
                headers = [th.get_text(strip=True) for th in header_row.find_all(["th", "td"])]
            
            data_rows = []
            all_rows = tbl.find_all("tr")[1:] if headers else tbl.find_all("tr")
            for tr in all_rows:
                cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
                if any(cells):
                    data_rows.append(cells)

            if headers or data_rows:
                # Build markdown representation
                md_lines = []
                if headers:
                    md_lines.append("| " + " | ".join(headers) + " |")
                    md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                for r in data_rows:
                    md_lines.append("| " + " | ".join(r) + " |")
                
                table_md = "\n".join(md_lines)
                table_title = f"Table {table_idx + 1}"
                caption = tbl.find("caption")
                if caption:
                    table_title = caption.get_text(strip=True)

                extracted_tables.append(
                    ExtractedTable(
                        headers=headers,
                        rows=data_rows,
                        markdown=table_md,
                        title=table_title,
                    )
                )

                chunk_content = format_chunk_with_context(
                    content=f"### {table_title}\n{table_md}",
                    section_title=table_title,
                    page_number=None,
                )
                chunks.append(
                    ExtractedChunk(
                        content=chunk_content,
                        chunk_index=chunk_idx,
                        section_title=table_title,
                        page_number=None,
                        token_count=estimate_tokens(chunk_content),
                        metadata={"type": "table", "table_index": table_idx},
                    )
                )
                chunk_idx += 1
            
            # Decompose parsed table so its text isn't duplicated in paragraph parsing
            tbl.decompose()

        # 4. Extract structured text by section headers
        current_section = page_title or "Introduction"
        current_buffer: List[str] = []

        def flush_buffer():
            nonlocal chunk_idx, current_buffer
            if current_buffer:
                block_text = normalize_text("\n\n".join(current_buffer))
                if block_text and len(block_text) > 20:
                    raw_text_parts.append(block_text)
                    chunk_content = format_chunk_with_context(
                        content=block_text,
                        section_title=current_section,
                        page_number=None,
                    )
                    chunks.append(
                        ExtractedChunk(
                            content=chunk_content,
                            chunk_index=chunk_idx,
                            section_title=current_section,
                            page_number=None,
                            token_count=estimate_tokens(chunk_content),
                            metadata={"section": current_section, "type": "article_text"},
                        )
                    )
                    chunk_idx += 1
                current_buffer = []

        # Find main article container if available (e.g., <article>, <main>, or entire body)
        content_root = soup.find("article") or soup.find("main") or soup.body or soup

        # Iterate through meaningful elements
        for elem in content_root.find_all(["h1", "h2", "h3", "h4", "p", "pre", "code", "ul", "ol", "blockquote"]):
            tag_name = elem.name.lower()
            text = elem.get_text(separator=" ", strip=True)
            if not text:
                continue

            if tag_name in ("h1", "h2", "h3", "h4"):
                flush_buffer()
                current_section = text
            elif tag_name in ("ul", "ol"):
                items = [f"- {li.get_text(strip=True)}" for li in elem.find_all("li") if li.get_text(strip=True)]
                if items:
                    current_buffer.append("\n".join(items))
            elif tag_name in ("pre", "code"):
                current_buffer.append(f"```\n{text}\n```")
            else:
                current_buffer.append(text)

            # Flush when buffer reaches comfortable chunk size (~1200 chars)
            if sum(len(s) for s in current_buffer) > 1200:
                flush_buffer()

        flush_buffer()

        # Fallback if no sections were parsed
        if not chunks:
            fallback_text = normalize_text(content_root.get_text(separator="\n", strip=True))
            if fallback_text:
                raw_text_parts.append(fallback_text)
                # Chunk fallback text into ~1000 char blocks
                lines = fallback_text.split("\n")
                buf: List[str] = []
                for line in lines:
                    buf.append(line)
                    if sum(len(l) for l in buf) > 1000:
                        b_text = "\n".join(buf)
                        chunks.append(
                            ExtractedChunk(
                                content=b_text,
                                chunk_index=chunk_idx,
                                section_title=page_title,
                                token_count=estimate_tokens(b_text),
                                metadata={"section": page_title},
                            )
                        )
                        chunk_idx += 1
                        buf = []
                if buf:
                    b_text = "\n".join(buf)
                    chunks.append(
                        ExtractedChunk(
                            content=b_text,
                            chunk_index=chunk_idx,
                            section_title=page_title,
                            token_count=estimate_tokens(b_text),
                            metadata={"section": page_title},
                        )
                    )

        return ExtractionResult(
            raw_text="\n\n".join(raw_text_parts),
            chunks=chunks,
            tables=extracted_tables,
            metadata=extracted_metadata,
            page_count=1,
            file_size_bytes=len(file_bytes),
        )
