# Console vận hành (`co5151-console`)

Web app cho nhóm (không phải cho sinh viên): xem trace (graph đường đi qua các agent), sửa prompt, chạy đánh giá,
sửa bộ câu hỏi. FastAPI + Jinja2,
HTML render phía server. Đánh giá chạy end-to-end qua API backend như người dùng thật (đăng nhập bằng tài khoản demo
của câu hỏi, hỏi, nhận câu trả lời + trace) rồi chấm bằng `co5151_eval.scoring`.

## Chạy

```bash
# .env: BACKEND_ADMIN_TOKEN giống bên backend (để đọc trace), CONSOLE_PASSWORD (mật khẩu đăng nhập),
#       BACKEND_URL nếu backend không ở :8100
uv run co5151-console          # http://127.0.0.1:8200
```

Trang: Tổng quan (số liệu 100 câu trả lời gần nhất), Sessions (các lượt của một hội thoại), Traces (bấm một trace →
panel bên phải, `static/panel.js`: graph đường đi, các bước theo thời gian, bấm một node để lọc bước của nó), Prompts,
Đánh giá, Bộ câu hỏi (câu đơn và bộ hội thoại). Cần backend bật API admin.

**Prompts.** Prompt của Advisor (system, chỉ dẫn khi có / không có quy chế, chỉ dẫn viết lại), Router và Verifier do
backend giữ trong bảng `prompt_versions` (API `/admin/prompts`). Lưu trên console tạo một phiên bản mới và dùng ngay
từ lượt chat sau; bản cũ giữ lại để so với mặc định và dùng lại; "Về mặc định" dùng lại text trong code. Canary do
code thêm, không sửa được. Span của writer, planner (router LLM) và Verifier ghi `prompt_versions` (`v3` /
`default`) để biết câu trả lời dùng bản nào. Eval chạy trong process luôn dùng prompt mặc định.

**Bộ hội thoại.** Bộ câu hỏi → "Nhập bộ hội thoại" chép 20 hội thoại test của `co5151_eval`
(`eval/src/co5151_eval/data/conversations.json`, bản trong code console đang chạy) vào SQLite của console. Bộ này chỉ
xem trên console; sửa câu thì sửa file JSON rồi nhập lại. Đánh giá → chọn bộ và số lần (1–3). Mỗi hội thoại test là
một hội thoại backend thật của đúng người dùng đó, tiêu đề `[eval #<lần chạy> s<lần>] H05` (thấy ở Sessions); các lượt
hỏi lần lượt trong cùng hội thoại, lượt `new_conversation` mở hội thoại mới. Câu dựng sẵn (H18) được hỏi thật vì API
không chèn lượt cũ, và không chấm. Mỗi lượt chấm bằng `turn_record` / `summarize_conversations` của `co5151_eval`
nên số liệu giống `co5151-eval run`; chi phí theo vai đọc từ span. Trang lần chạy có link trace từng lượt và nút tải
`results.jsonl` (thêm `trace_id`, `chat_id`), `summary.json`, `summary.md`: chép vào một thư mục là
`co5151-eval table / report / rescore` đọc được. Backend không nhận seed theo request nên các "seed" là các lần chạy lại.

**Sau reverse proxy.** `CONSOLE_ROOT_PATH=/console` (deploy.sh đặt trên VM): mọi link, redirect, cookie mang tiền tố;
Caddy không cắt tiền tố. Cookie có cờ `Secure` khi proxy báo HTTPS. Đăng nhập sai 5 lần trong 15 phút thì địa chỉ đó
phải chờ.

Đăng nhập bằng tài khoản vận hành `CONSOLE_USERNAME` (mặc định `admin`) / `CONSOLE_PASSWORD` trong `.env`; mật
khẩu trống thì chưa ai đăng nhập được. Phiên giữ 12 giờ, khởi động lại console thì đăng nhập lại. Chạy HTTP thường
nên chỉ nghe ở `127.0.0.1`. Chạy đánh giá tốn lời gọi LLM thật (trang xác nhận ghi số tối đa);
trace của từng câu xem ở trang Traces.

## Cấu trúc

| File | Vai trò |
|---|---|
| `src/co5151_console/config.py` | `Settings` đọc từ biến môi trường |
| `src/co5151_console/ports.py`, `models.py` | Port (Protocol) và dữ liệu mà service dùng |
| `src/co5151_console/services/` | Use case: `sessions`, `traces`, `flow` (graph đường đi), `prompts`, `question_sets`, `evaluation` (không import FastAPI, httpx, sqlite3) |
| `src/co5151_console/adapters/` | `backend_http` (API admin), `backend_agent` (hỏi như người dùng), `sqlite_store` |
| `src/co5151_console/container.py` | Chỗ duy nhất chọn adapter cho từng port |
| `src/co5151_console/web/auth.py` | Đăng nhập: cookie phiên ký HMAC, middleware chặn trang khi chưa đăng nhập |
| `src/co5151_console/web/` | Mỗi trang một router (`sessions`, `traces`, `prompts`, `question_sets`, `evaluation`), `templates/` (Jinja2), `static/style.css` |
| `src/co5151_console/cli.py` | Lệnh `co5151-console`: nạp `.env`, chạy uvicorn |
