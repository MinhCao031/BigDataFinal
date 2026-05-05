"""
chroma_knowledge.py
===================
Chứa dữ liệu kiến thức (knowledge base) cho ChromaDB
Được import trong main_origin.py để khởi tạo collection

Các tài liệu này được nhúng (embed) và lưu trữ trong ChromaDB
để hỗ trợ tìm kiếm ngữ nghĩa (semantic search) trong Vanna AI Agent
"""

# ==========================================
# OLIST KNOWLEDGE BASE
# ==========================================

OLIST_KNOWLEDGE_DOCS = [
    # --- Tổng quan ---
    "Olist là một nền tảng thương mại điện tử của Brazil kết nối người bán nhỏ "
    "với các marketplace lớn. Dữ liệu bao gồm đơn hàng, sản phẩm, người mua, "
    "người bán, thanh toán và đánh giá từ năm 2016 đến 2018.",

    # --- Trạng thái đơn hàng ---
    "Các trạng thái đơn hàng trong Olist: "
    "'created' – vừa tạo, 'approved' – đã duyệt thanh toán, "
    "'processing' – đang xử lý, 'shipped' – đã giao cho vận chuyển, "
    "'delivered' – đã giao tới khách, 'canceled' – đã huỷ, "
    "'unavailable' – không còn hàng.",

    # --- Chỉ số RFM ---
    "RFM (Recency, Frequency, Monetary) là phương pháp phân khúc khách hàng: "
    "Recency = số ngày kể từ lần mua gần nhất; "
    "Frequency = tổng số đơn hàng đã hoàn thành; "
    "Monetary = tổng giá trị thanh toán (payment_value).",

    # --- Đánh giá sản phẩm ---
    "Điểm đánh giá (review_score) từ 1 đến 5. "
    "Score >= 4 được coi là tích cực, score <= 2 là tiêu cực. "
    "Bảng order_reviews chứa comment_title và comment_message do khách để lại.",

    # --- Thanh toán ---
    "Các phương thức thanh toán: 'credit_card', 'boleto' (tiền mặt tại ngân hàng), "
    "'voucher', 'debit_card'. "
    "Một đơn hàng có thể chia thành nhiều kỳ trả góp (payment_installments).",

    # --- Vận chuyển ---
    "Thời gian giao hàng = order_delivered_customer_date - order_purchase_timestamp. "
    "Giao hàng trễ khi order_delivered_customer_date > order_estimated_delivery_date. "
    "Tỷ lệ giao trễ ảnh hưởng trực tiếp đến review_score.",

    # --- Danh mục sản phẩm ---
    "Các danh mục sản phẩm phổ biến nhất: cama_mesa_banho (đồ giường), "
    "beleza_saude (làm đẹp & sức khoẻ), esporte_lazer (thể thao), "
    "informatica_acessorios (phụ kiện IT), moveis_decoracao (nội thất).",

    # --- Seller & Geolocation ---
    "Người bán (sellers) phân bổ chủ yếu ở bang São Paulo (SP). "
    "Bảng geolocation cho phép tính khoảng cách giữa seller và customer "
    "dựa trên geolocation_zip_code_prefix.",

    # --- KPI thường dùng ---
    "KPI thường gặp trong phân tích Olist: "
    "GMV (Gross Merchandise Value) = tổng payment_value của đơn 'delivered'; "
    "AOV (Average Order Value) = GMV / số đơn; "
    "Tỷ lệ huỷ = đơn 'canceled' / tổng đơn; "
    "NPS proxy = % đánh giá 4-5 sao trừ % đánh giá 1-2 sao.",

    # --- Lưu ý kỹ thuật ---
    "Bảng order_items có thể có nhiều dòng cho một order_id (nhiều sản phẩm). "
    "Khi tính doanh thu theo đơn hàng, nên dùng bảng order_payments thay vì "
    "sum(price + freight_value) từ order_items để tránh tính trùng.",
]

OLIST_KNOWLEDGE_METADATAS = [
    {"source": "olist_overview",        "category": "general"},
    {"source": "olist_order_status",    "category": "orders"},
    {"source": "olist_rfm",             "category": "analytics"},
    {"source": "olist_reviews",         "category": "reviews"},
    {"source": "olist_payments",        "category": "payments"},
    {"source": "olist_shipping",        "category": "logistics"},
    {"source": "olist_categories",      "category": "products"},
    {"source": "olist_geolocation",     "category": "geography"},
    {"source": "olist_kpis",            "category": "analytics"},
    {"source": "olist_technical_notes", "category": "technical"},
]
