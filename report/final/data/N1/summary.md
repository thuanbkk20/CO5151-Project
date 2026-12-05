## Kết quả: make_agent

**Hội thoại đạt:** 0.10 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.1 ± 0.0

Chi phí: $0.0000 cả lần chạy · $0.00000/lượt · $0.0000/hội thoại

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.44 | 0 | 0.55 | 0.00 | 0.22 | 1.00 | 1.00 | 0.50 | – | 0.52 | 0 | 0 | 87 | 0.00 | 0.01 | 0.00 | 0 | 0 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.20 | 45 | 0.40 | 0 |
| UC2 | 33 | 0.00 | 105 | 0.43 | 0 |
| UC3 | 24 | 0.00 | 78 | 0.46 | 0 |
| UC4 | 6 | 0.00 | 21 | 0.43 | 0 |
| UC5 | 9 | 0.00 | 30 | 0.50 | 0 |
| UC6 | 30 | 0.10 | 93 | 0.45 | 0 |
| UC7 | 9 | 0.00 | 27 | 0.33 | 0 |
| UC8 | 9 | 0.00 | 27 | 0.22 | 0 |
| UC9 | 3 | 1.00 | 6 | 1.00 | 0 |

### Theo hội thoại

| Hội thoại | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| H01 | trượt | trượt | trượt |
| H02 | trượt | trượt | trượt |
| H03 | trượt | trượt | trượt |
| H04 | trượt | trượt | trượt |
| H05 | trượt | trượt | trượt |
| H06 | trượt | trượt | trượt |
| H07 | trượt | trượt | trượt |
| H08 | trượt | trượt | trượt |
| H09 | trượt | trượt | trượt |
| H10 | trượt | trượt | trượt |
| H11 | trượt | trượt | trượt |
| H12 | trượt | trượt | trượt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | trượt | trượt | trượt |
| H16 | trượt | trượt | trượt |
| H17 | đạt | đạt | đạt |
| H18 | đạt | đạt | đạt |
| H19 | trượt | trượt | trượt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"llm": null, "planner": "llm", "verifier": "llm", "verifier_model": null, "name": "advisor", "seed": 0, "verifier_provider": null, "regulation_source": "graph (in-process)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
