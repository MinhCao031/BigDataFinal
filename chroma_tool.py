"""
chroma_tool.py
--------------
Tool tìm kiếm ngữ nghĩa (semantic search) qua ChromaDB.
Kế thừa đúng interface Tool[Args] từ vanna.core.tool.
"""

from __future__ import annotations

import uuid
from typing import Any, Type, List

import chromadb
from chromadb.utils import embedding_functions

from vanna.core.tool import Tool, ToolContext, ToolResult          # ✅ import đúng
from vanna.components import UiComponent, SimpleTextComponent
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Argument schema
# ---------------------------------------------------------------------------
class ChromaSearchArgs(BaseModel):
    query: str = Field(..., description="Câu hỏi hoặc từ khoá cần tìm kiếm trong knowledge base.")
    n_results: int = Field(default=5, ge=1, le=20, description="Số lượng kết quả trả về (mặc định 5).")


# ---------------------------------------------------------------------------
# Tool chính
# ---------------------------------------------------------------------------
class ChromaSearchTool(Tool[ChromaSearchArgs]):
    """Tìm kiếm ngữ nghĩa trong ChromaDB knowledge base."""

    def __init__(self, collection: Any):
        self._collection = collection

    @property
    def name(self) -> str:
        return "search_knowledge_base"

    @property
    def description(self) -> str:
        return (
            "Tìm kiếm thông tin nghiệp vụ, chính sách, mô tả quy trình hoặc "
            "tài liệu bổ sung từ knowledge base nội bộ (ChromaDB). "
            "Dùng khi câu hỏi cần ngữ cảnh ngoài dữ liệu SQL, "
            "ví dụ: định nghĩa chỉ số KPI, quy trình xử lý đơn hàng, FAQ."
        )

    @property
    def access_groups(self) -> List[str]:
        return []  # rỗng = tất cả user đều dùng được

    def get_args_schema(self) -> Type[ChromaSearchArgs]:
        return ChromaSearchArgs

    async def execute(self, context: ToolContext, args: ChromaSearchArgs) -> ToolResult:
        try:
            results = self._collection.query(
                query_texts=[args.query],
                n_results=args.n_results,
                include=["documents", "metadatas", "distances"],
            )

            docs      = results.get("documents", [[]])[0]
            metas     = results.get("metadatas",  [[]])[0]
            distances = results.get("distances",  [[]])[0]

            if not docs:
                return ToolResult(
                    success=True,
                    result_for_llm="Không tìm thấy thông tin liên quan trong knowledge base.",
                )

            lines: list[str] = ["📚 Kết quả từ Knowledge Base:\n"]
            for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances), start=1):
                score  = round(1 - dist, 4)
                source = (meta or {}).get("source", "unknown")
                lines.append(f"[{i}] (độ liên quan: {score:.2%}, nguồn: {source})")
                lines.append(doc.strip())
                lines.append("")

            text_result = "\n".join(lines)

            return ToolResult(
                success=True,
                result_for_llm=text_result,
                ui_component=UiComponent(
                    simple_component=SimpleTextComponent(text=text_result)
                ),
            )

        except Exception as e:
            return ToolResult(
                success=False,
                result_for_llm=f"Lỗi khi tìm kiếm knowledge base: {e}",
                error=str(e),
            )


# ---------------------------------------------------------------------------
# Helper: tạo / load ChromaDB collection
# ---------------------------------------------------------------------------
def build_chroma_collection(
    docs: list[str],
    metadatas: list[dict] | None = None,
    ids: list[str] | None = None,
    collection_name: str = "knowledge_base",
    persist_directory: str = "./chroma_db",
    embedding_model: str = "all-MiniLM-L6-v2",
) -> chromadb.Collection:
    client = chromadb.PersistentClient(path=persist_directory)

    ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=embedding_model
    )

    collection = client.get_or_create_collection(
        name=collection_name,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

    if docs:
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in docs]
        if metadatas is None:
            metadatas = [{"source": "manual"} for _ in docs]

        collection.upsert(documents=docs, metadatas=metadatas, ids=ids)
        print(f"✅ ChromaDB: upsert {len(docs)} tài liệu vào '{collection_name}'.")
    else:
        print(f"ℹ️  ChromaDB: load collection '{collection_name}' hiện có.")

    return collection


def load_chroma_collection(
    collection_name: str = "knowledge_base",
    persist_directory: str = "./chroma_db",
    embedding_model: str = "all-MiniLM-L6-v2",
) -> chromadb.Collection:
    """Load collection đã có, không thêm doc mới."""
    return build_chroma_collection(
        docs=[],
        collection_name=collection_name,
        persist_directory=persist_directory,
        embedding_model=embedding_model,
    )
