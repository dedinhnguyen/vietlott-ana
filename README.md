# Vietlott Analytics — Mega 6/45 & Lotto 5/35

Ứng dụng web fullstack phục vụ **lưu trữ dữ liệu lịch sử, phân tích thống kê chuyên sâu và gợi ý bộ số tham khảo** cho hai loại hình xổ số Vietlott: **Mega 6/45** và **Lotto 5/35**.

> **Miễn trừ trách nhiệm:** Kết quả xổ số là hoàn toàn ngẫu nhiên và độc lập giữa các kỳ quay. Công cụ này chỉ phục vụ mục đích thống kê tham khảo, không làm tăng xác suất trúng thưởng.

---

## 1. Cấu trúc thư mục

```text
e:\Random-Vietlot\
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, lifespan auto-seed, CORS
│   │   ├── database.py            # SQLAlchemy engine & SessionLocal (SQLite mặc định)
│   │   ├── games.py               # Cấu hình luật chơi Mega 6/45 & Lotto 5/35
│   │   ├── models.py              # ORM: mega_645_results & lotto_535_results
│   │   ├── schemas.py             # Pydantic request/response schemas
│   │   ├── seed.py                # Seed 50 kỳ quay mẫu cho mỗi loại hình
│   │   ├── routers/
│   │   │   ├── results.py         # CRUD, tìm kiếm/phân trang, import text/file, export CSV
│   │   │   └── insights.py        # /analytics và /predict
│   │   └── services/
│   │       ├── validation.py      # Kiểm tra trùng số, khoảng giá trị, số đặc biệt
│   │       ├── repository.py      # Truy vấn DB, upsert hàng loạt, load DataFrame
│   │       ├── importer.py        # Parser dữ liệu thô & CSV/Excel
│   │       ├── analytics.py       # Tần suất, độ trễ/gan, cấu trúc, ma trận cặp số
│   │       └── prediction.py      # 3 chế độ: Weighted, Balanced Filter, Random Forest + Markov
│   ├── seed_data/
│   │   ├── mega_645_seed.csv      # 50 kỳ quay mẫu Mega 6/45
│   │   └── lotto_535_seed.csv     # 50 kỳ quay mẫu Lotto 5/35
│   ├── tests/
│   │   ├── conftest.py
│   │   └── test_api.py
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── App.tsx                # Layout, chuyển Tab Mega 6/45 / Lotto 5/35, Dark Mode
    │   ├── api.ts                 # Fetch client cho REST API
    │   ├── types.ts               # TypeScript interfaces
    │   ├── hooks.ts               # useAsync, useTheme, useChartTheme
    │   ├── components/ui.tsx      # Ball, BallSet, Card, Stat, Segmented, Alert
    │   └── features/
    │       ├── dashboard/         # Biểu đồ tần suất, độ trễ, Chẵn/Lẻ, Cao/Thấp, tổng & heatmap
    │       ├── predict/           # 3 thuật toán dự đoán + giải thích lý do chọn
    │       └── data/              # Nhập tay, Import CSV/Excel/Paste, bảng lịch sử phân trang
    ├── index.html
    ├── package.json
    └── vite.config.ts
```

---

## 2. Thiết kế Cơ sở dữ liệu (Database Schema)

Hai bảng độc lập với ràng buộc toàn vẹn ở cả tầng ứng dụng và tầng SQL (`CHECK` constraint):

- **`mega_645_results`**:
  - `id` (PK), `draw_id` (`VARCHAR(10)`, unique, indexed), `draw_date` (`DATE`, indexed)
  - `num_1` .. `num_6` (`SMALLINT`, `1 <= num_1 < num_2 < ... < num_6 <= 45`)
  - `jackpot_value` (`BIGINT`, nullable), `created_at`
- **`lotto_535_results`**:
  - `id` (PK), `draw_id` (`VARCHAR(10)`, unique, indexed), `draw_date` (`DATE`, indexed)
  - `num_1` .. `num_5` (`SMALLINT`, `1 <= num_1 < num_2 < ... < num_5 <= 35`)
  - `special_num` (`SMALLINT`, `1..12` — tách riêng vì tập giá trị độc lập với 5 số chính)
  - `created_at`

Mặc định sử dụng SQLite (`backend/vietlott.db`). Có thể đổi sang PostgreSQL bằng biến môi trường `DATABASE_URL`.

---

## 3. Hướng dẫn Cài đặt & Chạy ứng dụng

### Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\activate
pip install -r requirements.txt

# Tự động tạo bảng & seed 50 kỳ mẫu khi khởi động
uvicorn app.main:app --reload --port 8000
```

Chạy lại seed thủ công (nếu muốn reset):
```powershell
python -m app.seed --reset
```

Chạy unit/API tests:
```powershell
pytest -v
```

### Frontend (React + TypeScript + Tailwind CSS + Recharts)

```powershell
cd frontend
npm install
npm run dev
```

Mở trình duyệt tại `http://localhost:5173` (Vite tự động proxy `/api` sang `http://127.0.0.1:8000`).
