*Dữ liệu sử dụng trong dự án này là **Olist E-commerce Dataset (Brazil)** được lưu dưới dạng SQLite. Link tải dataset gốc: [Kaggle - Olist Store](https://www.kaggle.com/datasets/terencicp/e-commerce-dataset-by-olist-as-an-sqlite-database)*

# 🛒 Vanna AI E-commerce Data Agent 🤖📊

Dự án này là một Trợ lý ảo AI phân tích dữ liệu chuyên sâu dành cho cơ sở dữ liệu Olist. Hệ thống được xây dựng dựa trên framework **Vanna AI** cho phép người dùng truy vấn dữ liệu và vẽ biểu đồ tương tác hoàn toàn bằng ngôn ngữ tự nhiên.

---

## 🛠️ Cài đặt & Khởi chạy

### 1. Yêu cầu hệ thống
* Python 3.9+
* Tài khoản Google AI Studio để lấy API Key.

### 2. Cài đặt thư viện
Mở terminal và chạy lệnh sau để cài đặt các dependencies cần thiết:
```bash
pip install vanna[gemini,fastapi,sqlite] pandas plotly pydantic
