# CO5151 · G3 — Agentic RAG tra cứu quy chế đào tạo & tư vấn học tập cá nhân hóa

Monorepo của nhóm G3 (Application Track · Theme 09). Mỗi thành phần là một package độc lập trong
[uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/), do một thành viên phụ trách.

## Cấu trúc

| Thư mục | Thành phần | Mảng phụ trách |
|---|---|---|
| `packages/contracts` | Hợp đồng dùng chung: envelope kết quả tool, mã lỗi, claims phiên đăng nhập, schema input/output của tool, ký token | 2. Student Data & MCP |
| `mcp/student-server` | **Student Record MCP**: mock DB điểm/tín chỉ/hồ sơ, scoped read-only, xác thực bằng Bearer token | 2. Student Data & MCP |
| `mcp/regulation-server` | **Regulation MCP**: tra cứu quy chế, truy xuất lexical + graph (`REGULATION_ENGINE=bm25`, mặc định) | 1. Data & GraphRAG & MCP |
| `mcp/regulation-graph` | RAG quy chế thứ hai: graph văn bản – khoản – phiên bản – khái niệm, truy xuất lai; cùng tool, chọn bằng `REGULATION_ENGINE` ([thiết kế, kết quả](mcp/regulation-graph/README.md)) | Kiên |
| `backend` | **Backend API** (FastAPI, clean architecture): đăng nhập, chat (thường và SSE), lịch sử hội thoại; Advisor Agent (planner, memory) và Compliance Verifier | 3. Advisor Agent & Memory, 4. Verifier & Security |
| `frontend` | **Giao diện chat** Chainlit, chỉ gọi backend API | 5. Kiểm thử & đánh giá |
| `eval` | **Evaluation**: 20 hội thoại test, metric, chi phí, baseline, ablation, đo truy xuất, kiểm thử bảo mật & prompt injection ([eval/README.md](eval/README.md)) | 5. Kiểm thử & đánh giá |
| `console` | **Console vận hành**: xem trace, chạy đánh giá qua backend, sửa bộ câu hỏi ([console/README.md](console/README.md)) | 5. Kiểm thử & đánh giá |
| `infra/azure` | Terraform và script deploy lên Azure VM; LLM trên Azure OpenAI và AI Foundry ([infra/azure/README.md](infra/azure/README.md)) | — |
| `docs` | Tài liệu thiết kế và báo cáo đánh giá, mục lục ở [docs/README.md](docs/README.md) | — |

## Bắt đầu

```bash
uv sync                 # cài toàn bộ workspace + dev tools vào .venv
cp .env.example .env    # điền key LLM và secret, mọi lệnh tự đọc file này
uv run pytest           # chạy test (test không đọc .env)
uv run ruff check .     # lint
```

Cấu hình của cả app nằm trong một file `.env` ở gốc repo (hai MCP server, backend, LLM, frontend). Mọi lệnh
(`co5151-api`, `co5151-web`, `co5151-console`, `student-mcp`, `regulation-mcp`, `regulation-graph-mcp`, `co5151-eval`) tìm `.env` từ thư mục hiện tại ngược
lên tới gốc repo; biến đã `export` trong shell được ưu tiên. Muốn dùng file khác thì truyền `--env-file <đường dẫn>`. Thành phần mới đọc cấu hình bằng
`co5151_contracts.env.load_env_file(find_env_file())` khi khởi động.

Yêu cầu: Python ≥ 3.10, [uv](https://docs.astral.sh/uv/) ≥ 0.5.

## Chạy ứng dụng

```
frontend (Chainlit :8000) --HTTP/SSE--> backend (co5151-api :8100) --MCP HTTP--> student-mcp :8102, regulation-mcp hoặc regulation-graph-mcp :8103
```

Điền trong `.env`: key của provider LLM đang chọn (mặc định `LLM_PROVIDER=gemini`, điền `GEMINI_API_KEY`; Azure
OpenAI của nhóm: `LLM_PROVIDER=azure`, xem [infra/azure/README.md](infra/azure/README.md#azure-openai); nhiều model
trên Azure AI Foundry: provider `foundry`, xem [mục Foundry](infra/azure/README.md#azure-ai-foundry)),
`BACKEND_TOKEN_SECRET`, `STUDENT_MCP_TOKEN_SECRET`, `CHAINLIT_AUTH_SECRET`; các biến khác có mặc định chạy được
([.env.example](.env.example)). Chạy mọi process bằng [Procfile](Procfile):

```bash
uvx honcho start           # hoặc từng lệnh: student-mcp serve, regulation-mcp (hoặc regulation-graph-mcp), co5151-api, co5151-web, co5151-console
```

Mở http://localhost:8000 (giao diện tiếng Việt), đăng nhập `sv001` … `sv008` (mật khẩu `demo`) hoặc `khach` (chỉ
hỏi quy chế; `GUEST_LOGIN=off` tắt tài khoản này); trang đăng nhập và mục "Hướng dẫn" ghi tình huống của từng tài khoản. Hội thoại mới có câu gợi ý theo
tài khoản. Nút cài đặt cạnh ô nhập chọn provider (chỉ bên đã có key) và model. Mỗi câu trả lời có mục "Đã xử lý câu
hỏi" (các bước; mở ra xem tool, trích dẫn, Verifier, token, thời gian, trace id, conversation id để tra trong
console, xem [console/README.md](console/README.md)), một dòng kiểm chứng, và nút cho từng điều
khoản trích dẫn: bấm để xem nguyên văn ở panel bên phải. Chi tiết: [frontend/README.md](frontend/README.md). Lịch sử chat theo tài khoản do backend lưu
(`CHAT_DATABASE_URL`, mặc định SQLite `backend/.data/chat.db`). API: [backend/README.md](backend/README.md).

Console vận hành cho nhóm (http://127.0.0.1:8200, process `console` trong Procfile; trên VM:
`https://<fqdn>/console`): xem trace và graph đường đi của từng câu trả lời, sửa prompt của Advisor / Router /
Verifier (lưu vào database của backend, lượt chat sau dùng ngay), chạy đánh giá, sửa bộ câu hỏi
([console/README.md](console/README.md)). Cần đặt `BACKEND_ADMIN_TOKEN`
trong `.env` (cùng một giá trị cho backend và console) và `CONSOLE_PASSWORD` (đăng nhập bằng
`CONSOLE_USERNAME`, mặc định `admin`).

Biến làm đổi cách chạy:

| Biến | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `ADVISOR_PLANNER_MODE` | `llm` (mặc định) / `laya` / `rule` | Planner kiểm luật trước; khi luật không quyết được thì hỏi LLM (1 lời gọi ngắn, đọc 4 tin gần nhất và viết lại câu hỏi nối tiếp), Laya (`LAYA_SERVER_URL`, không viết lại), hoặc dùng bước mặc định |
| `ADVISOR_VERIFIER` | `llm` (mặc định) / `rules` / `off` | Lời gọi LLM thêm mỗi câu: `llm` 1 (3 nếu viết lại), `rules` 0 (1 nếu viết lại), `off` 0 (agent đơn). Viết lại vì thiếu căn cứ thì tra thêm quy chế trước (không tốn LLM) |
| `LLM_SEED` | số, để trống | Seed gửi kèm lời gọi LLM, chỉ provider nhận `seed` (`openai`, `azure`); eval đặt theo `--seeds` |
| `MAX_QUESTIONS_PER_CONVERSATION` | số, mặc định `10` | Số câu hỏi mỗi hội thoại (UC9). Câu sau đó nhận câu cố định R1, không gọi LLM; 3 câu cuối có dòng "còn N câu"; web gợi ý mở hội thoại mới |
| `VERIFIER_LLM_PROVIDER`, `VERIFIER_LLM_MODEL` | tên provider, tên model | Judge riêng cho Verifier, cố định cho mọi model trả lời (trống: dùng model của câu trả lời) |
| `REGULATION_ENGINE` | `bm25` (mặc định), `graph` | RAG quy chế: `regulation-mcp` hay `regulation-graph-mcp` (cùng tool, cùng cổng); Procfile (honcho đọc `.env`), deploy và eval trong process theo biến này |
| `CHAT_DATABASE_URL` | trống / `off` / `postgresql+asyncpg://...` | SQLite mặc định / chỉ trong bộ nhớ / PostgreSQL (`uv sync --extra postgres`) |
| `TRACE_RECORD_VALUES` | `on` (mặc định) / `off` | Span (xem trong console) lưu giá trị hồ sơ Student Record (`on`, để demo và debug với dữ liệu mô phỏng) hay chỉ tên trường (`off`, threat model A6) |
| `REGULATION_MAX_CHARS`, `REGULATION_EXCERPT` | số ký tự (mặc định `4000`); `query` (mặc định) / `head` | Mỗi khoản quy chế vào prompt writer và judge tối đa bao nhiêu ký tự; khoản dài hơn giữ đoạn đầu + các đoạn khớp câu hỏi (`query`) hay chỉ phần đầu (`head`, cách cũ với `1500`). Span `search_regulations` ghi cấu hình này |

Provider OpenAI-compatible khác dùng được ngay bằng `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`; muốn có tên riêng
thì thêm vào `PROVIDERS` trong `backend/src/co5151_backend/infrastructure/llm.py`.

### Đánh giá

eval gọi use case `AskQuestion` của backend trong cùng process (không cần chạy server), cấu hình đọc từ cùng `.env`:

```bash
uv run co5151-eval run --agent co5151_eval.backend_agent:make_agent --only H01 -v          # 1 hội thoại
uv run co5151-eval run --agent co5151_eval.backend_agent:make_agent --seeds 0 1 2          # 20 hội thoại × 3 seed
uv run co5151-eval run --agent co5151_eval.backend_agent:make_agent_no_verifier --seeds 0 1 2  # baseline agent đơn
uv run co5151-eval run --agent co5151_eval.baselines:record_template --seeds 0 1 2         # không dùng LLM
uv run co5151-eval retrieval --engine graph                                                # đo truy xuất quy chế, không gọi LLM
uv run co5151-eval security                                                                # bảo mật Student Record MCP
```

Lệnh `run` gọi LLM thì tốn tiền key. Kết quả ở `eval/results/<thời gian>-<agent>/` (`report.html`, `summary.md`, `results.jsonl`); provider, model,
planner, Verifier của lần chạy ghi trong `agent_config`. Nếu terminal in `answer LLM call failed, falling back` thì
câu đó **không** do LLM viết (key sai, hết tiền, model không nhận tham số) mà là template; `tokens` = 0 nghĩa là không
gọi LLM lần nào. Xem [eval/README.md](eval/README.md).

Thử từng MCP server bằng MCP client:

```bash
uv run student-mcp issue-token sv001     # token cho tài khoản demo (mật khẩu: demo), gửi trong header Bearer
uv run regulation-mcp --stdio            # Regulation MCP qua stdio thay vì HTTP
uv run regulation-graph-mcp              # RAG quy chế bằng graph, cùng tool và cổng (thay regulation-mcp)
```

### Deploy

Bản demo chạy trên Azure VM, deploy bằng `infra/azure/deploy.sh [git-ref]` (đọc `.env.production`, gồm
`REGULATION_ENGINE`). Thiết kế, chi phí, cách tạo hạ tầng: [infra/azure/README.md](infra/azure/README.md).

Quy ước khi thêm code (biến môi trường, package, tool mới) nằm trong [CLAUDE.md](CLAUDE.md).

## Quy ước

- Commit theo [Conventional Commits](https://www.conventionalcommits.org/), scope là tên thành phần, ví dụ `feat(student-server): ...`.
- Giao tiếp giữa các thành phần **chỉ** qua các model trong `packages/contracts`; không import chéo nội bộ của package khác.
- Không commit `.env` hay secret thật; dữ liệu sinh viên trong repo là **dữ liệu mô phỏng**.
