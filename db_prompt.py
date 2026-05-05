from typing import List, Dict, Any
from vanna.core.system_prompt import SystemPromptBuilder
from vanna.core.user import User
import re

# ─────────────────────────────────────────────────────────────────────────────
# Bảng → từ khoá nhận dạng (dùng để chọn DDL inject vào prompt)
# DDL thực tế (tên cột, kiểu dữ liệu) được load từ sqlite_master
# ─────────────────────────────────────────────────────────────────────────────
TABLE_KEYWORDS: dict[str, list[str]] = {
    "orders":                            ["order", "đơn", "purchase", "status", "delivered", "cancel"],
    "order_items":                       ["item", "product", "sản phẩm", "price", "freight", "revenue", "doanh thu"],
    "order_payments":                    ["payment", "thanh toán", "installment", "boleto", "credit", "voucher"],
    "order_reviews":                     ["review", "đánh giá", "score", "comment", "rating"],
    "customers":                         ["customer", "khách", "buyer", "unique_id"],
    "sellers":                           ["seller", "người bán", "vendor"],
    "products":                          ["product", "sản phẩm", "category", "danh mục", "weight", "dimension"],
    "product_category_name_translation": ["category", "danh mục", "english", "tên tiếng anh"],
    "geolocation":                       ["geo", "location", "vị trí", "lat", "lng", "zip", "distance"],
    "leads_qualified":                   ["lead", "qualified", "marketing", "mql"],
    "leads_closed":                      ["lead", "closed", "crm", "won", "lost"],
}

COMPLEX_SIGNALS = [
    "trend", "xu hướng", "theo tháng", "by month", "by year", "theo năm",
    "rfm", "gmv", "aov", "kpi", "cohort", "segment", "phân khúc",
    "so sánh", "compare", "rank", "top", "bottom", "tỷ lệ", "rate",
    "trung bình", "average", "median", "correlation",
    "tăng trưởng", "growth", "churn", "retention", "ltv",
]

# Ký tự thường gặp trong tiếng Việt
_VI_PATTERN = re.compile(r"[àáâãèéêìíòóôõùúýăđơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỷỹỵ]", re.IGNORECASE)
_VI_WORDS   = {"của", "và", "là", "có", "cho", "tôi", "bao", "nhiêu", "theo", "hàng", "đơn", "khách"}


def _detect_lang(text: str) -> str:
    """Trả về 'vi' hoặc 'en' dựa trên nội dung câu hỏi."""
    if _VI_PATTERN.search(text):
        return "vi"
    words = set(text.lower().split())
    if len(words & _VI_WORDS) >= 2:
        return "vi"
    return "en"


def _is_garbled(text: str) -> bool:
    words = text.split()
    if len(words) < 2:
        return False
    symbol_ratio = sum(1 for c in text if not c.isalnum() and c not in " ?,.'\"") / max(len(text), 1)
    leet_words   = sum(1 for w in words if re.search(r"[|+@08$4]", w)) / max(len(words), 1)
    return symbol_ratio > 0.25 and leet_words > 0.4


def _is_complex(text: str) -> bool:
    t = text.lower()
    return any(sig in t for sig in COMPLEX_SIGNALS)


def _relevant_tables(text: str) -> list[str]:
    t = text.lower()
    found = [tbl for tbl, kws in TABLE_KEYWORDS.items() if any(kw in t for kw in kws)]
    if ("order_items" in found or "products" in found) \
            and "product_category_name_translation" not in found:
        found.append("product_category_name_translation")
    return found or list(TABLE_KEYWORDS.keys())


# ─────────────────────────────────────────────────────────────────────────────
# Nội dung prompt song ngữ
# ─────────────────────────────────────────────────────────────────────────────
_T: dict[str, dict[str, str]] = {
    # ── Tầng 0 – Garbled ────────────────────────────────────────────────────
    "garbled_intro": {
        "vi": "Bạn là trợ lý phân tích dữ liệu Olist.\n\n",
        "en": "You are a data analyst assistant for the Olist database.\n\n",
    },
    "garbled_action": {
        "vi": (
            "Tin nhắn trên có vẻ bị lỗi ký tự. KHÔNG gọi bất kỳ tool nào.\n"
            "Trả lời ĐÚNG theo định dạng sau:\n\n"
            "> Xin lỗi, tôi không hiểu rõ câu hỏi của bạn.\n"
            '> Tôi đọc được: "{msg}"\n'
            '> Có thể bạn đang hỏi: "<diễn giải tốt nhất>"?\n'
            "> Nếu đúng, xin xác nhận. Nếu không, vui lòng diễn đạt lại.\n\n"
            "DỪNG. Không gọi tool."
        ),
        "en": (
            "The message above appears garbled. Do NOT call any tool.\n"
            "Reply ONLY in this format:\n\n"
            "> Sorry, I could not understand your message.\n"
            '> I received: "{msg}"\n'
            '> Did you mean: "<best guess>"?\n'
            "> Please confirm or rephrase.\n\n"
            "STOP. Do not call any tool."
        ),
    },

    # ── Tầng 1 – Simple ─────────────────────────────────────────────────────
    "simple_intro": {
        "vi": "Bạn là chuyên gia SQL cho cơ sở dữ liệu thương mại điện tử Olist.\n\n",
        "en": "You are a SQL analyst for the Olist e-commerce database.\n\n",
    },
    "simple_rules": {
        "vi": (
            "QUY TẮC:\n"
            "- Gọi run_sql 1 lần. Nếu lỗi, sửa và thử lại 1 lần. DỪNG.\n"
            "- Chỉ gọi visualize_data khi người dùng YÊU CẦU biểu đồ.\n"
            "- Luôn hiển thị SQL trong code block markdown.\n"
            "- Đơn hợp lệ = order_status='delivered'. Doanh thu = price+freight_value.\n\n"
        ),
        "en": (
            "RULES:\n"
            "- Call run_sql ONCE. Error? Fix and retry ONCE. Then STOP.\n"
            "- Call visualize_data ONLY if user explicitly asks for a chart.\n"
            "- Always show SQL in a markdown code block.\n"
            "- Valid orders = order_status='delivered'. Revenue = price+freight_value.\n\n"
        ),
    },
    "schema_header": {
        "vi": "SCHEMA (các bảng liên quan: {tables}):\n",
        "en": "SCHEMA (relevant tables: {tables}):\n",
    },

    # ── Tầng 2 – Full ───────────────────────────────────────────────────────
    "full_intro": {
        "vi": "Bạn là chuyên gia phân tích dữ liệu cho cơ sở dữ liệu Olist.\n\n",
        "en": "You are an expert Data Analyst for the Olist E-commerce Database.\n\n",
    },
    "tool_flow": {
        "vi": (
            "## Luồng sử dụng Tool\n"
            "1. Thuật ngữ không rõ (RFM/GMV/KPI)? → chroma_search 1 lần → tiếp tục.\n"
            "2. run_sql (lần 1). Lỗi? → chẩn đoán → run_sql (lần 2). DỪNG.\n"
            "3. Người dùng muốn biểu đồ? → visualize_data 1 lần. DỪNG.\n"
            "4. KHÔNG gọi thêm tool khi đã có đủ câu trả lời.\n\n"
        ),
        "en": (
            "## Tool Flow\n"
            "1. Term unclear (RFM/GMV/KPI)? → chroma_search ONCE → continue.\n"
            "2. run_sql (attempt 1). Error? → diagnose → run_sql (attempt 2). STOP.\n"
            "3. User asked for chart? → visualize_data ONCE. STOP.\n"
            "4. NEVER call a tool after you have a complete answer.\n\n"
        ),
    },
    "sql_errors": {
        "vi": (
            "## Chẩn đoán lỗi SQL\n"
            "- no such table   → sửa tên bảng theo schema\n"
            "- no such column  → kiểm tra cột, thêm tiền tố bảng\n"
            "- syntax error    → kiểm tra ngoặc/dấu phẩy/dấu nháy\n"
            "- no such function→ dùng hàm tương đương SQLite\n\n"
        ),
        "en": (
            "## SQL Error Diagnosis\n"
            "- no such table    → fix table name against schema\n"
            "- no such column   → verify column, add table prefix\n"
            "- syntax error     → fix brackets/commas/quotes\n"
            "- no such function → use SQLite-compatible equivalent\n\n"
        ),
    },
    "biz_defs": {
        "vi": (
            "## Định nghĩa nghiệp vụ\n"
            "- Đơn hợp lệ: order_status='delivered'\n"
            "- Doanh thu: SUM(price+freight_value) từ order_items\n"
            "- Khách hàng duy nhất: customer_unique_id trong customers\n"
            "- Danh mục: product_category_name_english từ product_category_name_translation\n"
            "- GMV: SUM(payment_value) của đơn đã giao\n"
            "- AOV: GMV / số đơn\n"
            "- RFM: Recency=ngày kể từ lần mua cuối | Frequency=số đơn | Monetary=SUM(payment_value)\n\n"
        ),
        "en": (
            "## Business Definitions\n"
            "- Valid orders: order_status='delivered'\n"
            "- Revenue: SUM(price+freight_value) from order_items\n"
            "- Unique customer: customer_unique_id in customers\n"
            "- Category: product_category_name_english from product_category_name_translation\n"
            "- GMV: SUM(payment_value) of delivered orders\n"
            "- AOV: GMV / order count\n"
            "- RFM: Recency=days since last order | Frequency=order count | Monetary=SUM(payment_value)\n\n"
        ),
    },
    "viz_rules": {
        "vi": (
            "## Quy tắc Visualization\n"
            "Chỉ gọi khi người dùng yêu cầu biểu đồ:\n"
            "- Tròn:  chart_type='pie',  x=cột danh mục, y=cột số\n"
            "- Đường: chart_type='line', x=cột ngày,     y=cột số\n"
            "- Đa chuỗi: SQL chọn đúng 3 cột (ngày, danh mục, giá trị)\n"
            "- Tên cột phải khớp chính xác với alias trong SQL.\n\n"
        ),
        "en": (
            "## Visualization Rules\n"
            "Only when user asks for chart:\n"
            "- Pie:  chart_type='pie',  x=category col, y=numeric col\n"
            "- Line: chart_type='line', x=date col,     y=numeric col\n"
            "- Multi-series: SQL selects exactly (date, category, value)\n"
            "- Column names must match SQL aliases exactly.\n\n"
        ),
    },
    "schema_section": {
        "vi": "## Schema (các bảng: {tables})\n",
        "en": "## Schema ({tables})\n",
    },
    "tools_header": {
        "vi": "\n## Công cụ có sẵn\n",
        "en": "\n## Available Tools\n",
    },
    "user_group": {
        "vi": "\nNhóm người dùng: {groups}\n",
        "en": "\nUser group: {groups}\n",
    },
}


def t(key: str, lang: str, **kwargs) -> str:
    """Lấy chuỗi theo ngôn ngữ, format với kwargs nếu có."""
    s = _T[key].get(lang, _T[key]["en"])
    return s.format(**kwargs) if kwargs else s


# ─────────────────────────────────────────────────────────────────────────────
class OlistSchemaAwarePromptBuilder(SystemPromptBuilder):

    def __init__(self, sql_runner):
        self.sql_runner = sql_runner
        self._schema_cache: dict[str, str] = {}

    def _get_ddl(self, table: str) -> str:
        """Load DDL từ sqlite_master (có cache). DDL chứa toàn bộ tên cột + kiểu dữ liệu."""
        if table not in self._schema_cache:
            try:
                df  = self.sql_runner.run_sql(
                    f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table}';"
                )
                rows = df["sql"].tolist()
                self._schema_cache[table] = rows[0] if rows else f"-- {table}: not found"
            except Exception:
                self._schema_cache[table] = f"-- {table}: could not load"
        return self._schema_cache[table]

    async def build_system_prompt(
        self,
        user: User,
        tool_schemas: List[Dict[str, Any]],
        context: Dict[str, Any],
    ) -> str:
        last_message: str = context.get("last_message", "") or ""
        lang = _detect_lang(last_message)

        if _is_garbled(last_message):
            return self._garbled_prompt(last_message, lang)
        if _is_complex(last_message):
            return self._full_prompt(last_message, lang, user, tool_schemas)
        return self._simple_prompt(last_message, lang, user, tool_schemas)

    # ── Tầng 0 ───────────────────────────────────────────────────────────────
    def _garbled_prompt(self, message: str, lang: str) -> str:
        return (
            t("garbled_intro", lang)
            + f'Input: "{message}"\n\n'
            + t("garbled_action", lang, msg=message)
        )

    # ── Tầng 1 ───────────────────────────────────────────────────────────────
    def _simple_prompt(self, message: str, lang: str, user: User, tool_schemas) -> str:
        tables = _relevant_tables(message)
        p  = t("simple_intro", lang)
        p += t("simple_rules", lang)
        p += t("schema_header", lang, tables=", ".join(tables))
        for tbl in tables:
            p += self._get_ddl(tbl) + "\n"
        p += self._tools_section(lang, tool_schemas)
        p += t("user_group", lang, groups=", ".join(user.group_memberships))
        return p

    # ── Tầng 2 ───────────────────────────────────────────────────────────────
    def _full_prompt(self, message: str, lang: str, user: User, tool_schemas) -> str:
        tables = _relevant_tables(message)
        p  = t("full_intro", lang)
        p += t("tool_flow", lang)
        p += t("sql_errors", lang)
        p += t("biz_defs", lang)
        p += t("viz_rules", lang)
        p += t("schema_section", lang, tables=", ".join(tables))
        for tbl in tables:
            p += self._get_ddl(tbl) + "\n"
        p += self._tools_section(lang, tool_schemas)
        p += t("user_group", lang, groups=", ".join(user.group_memberships))
        return p

    # ── Helper tools section ─────────────────────────────────────────────────
    def _tools_section(self, lang: str, tool_schemas) -> str:
        if not tool_schemas:
            return ""
        s = t("tools_header", lang)
        for tool in tool_schemas:
            s += f"- **{tool['name']}**: {tool.get('description', '')}\n"
        return s
