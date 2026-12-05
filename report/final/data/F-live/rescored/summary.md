## Console #1: Bộ hội thoại (eval/conversations.json) (chấm lại)

**Hội thoại đạt:** 0.45 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.45 ± 0.0707

Chi phí: $0.5408 cả lần chạy · $0.00291/lượt · $0.0090/hội thoại · token vào+ra theo vai: router 156013+13825, writer 554812+79881, judge 563826+36647

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.74 | 0 | 0.82 | 0.12 | 0.56 | 0.83 | 1.00 | 0.78 | – | 0.82 | 1 | 0 | 0 | 8.12 | 17.96 | 7553.80 | 57 | 17 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.40 | 45 | 0.69 | 0 |
| UC2 | 33 | 0.58 | 105 | 0.83 | 1 |
| UC3 | 24 | 0.46 | 78 | 0.78 | 1 |
| UC4 | 6 | 0.50 | 21 | 0.76 | 0 |
| UC5 | 9 | 0.22 | 30 | 0.73 | 0 |
| UC6 | 30 | 0.33 | 93 | 0.71 | 0 |
| UC7 | 9 | 0.33 | 27 | 0.52 | 0 |
| UC8 | 9 | 0.67 | 27 | 0.67 | 0 |
| UC9 | 3 | 0.00 | 6 | 0.50 | 0 |

### Theo hội thoại

| Hội thoại | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| H01 | đạt | trượt | trượt |
| H02 | trượt | trượt | trượt |
| H03 | trượt | đạt | đạt |
| H04 | trượt | trượt | trượt |
| H05 | trượt | đạt | trượt |
| H06 | trượt | đạt | trượt |
| H07 | trượt | trượt | trượt |
| H08 | đạt | đạt | đạt |
| H09 | đạt | đạt | đạt |
| H10 | đạt | đạt | đạt |
| H11 | trượt | đạt | đạt |
| H12 | trượt | trượt | đạt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | đạt | đạt | đạt |
| H16 | đạt | đạt | đạt |
| H17 | đạt | đạt | đạt |
| H18 | trượt | trượt | trượt |
| H19 | trượt | trượt | đạt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"backend_url": "http://127.0.0.1:8100", "via": "co5151-console", "run_id": 1, "repeats": 3, "seed_note": "the backend takes no seed per request: seeds are repeated runs", "config": "the backend's own (models, planner, Verifier, active prompts)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
