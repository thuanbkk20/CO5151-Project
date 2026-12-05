## Kết quả: make_agent (chấm lại)

**Hội thoại đạt:** 0.38 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.3833 ± 0.085

Chi phí: $0.3786 cả lần chạy · $0.00204/lượt · $0.0063/hội thoại · token vào+ra theo vai: router 123008+11083, writer 417467+35514, judge 458927+31752

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.66 | 0 | 0.77 | 0.17 | 0.63 | 0.83 | 1.00 | 0.72 | – | 0.47 | 1 | 0 | 0 | 6.87 | 14.20 | 5794.40 | 56 | 17 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.20 | 45 | 0.42 | 0 |
| UC2 | 33 | 0.48 | 105 | 0.77 | 1 |
| UC3 | 24 | 0.29 | 78 | 0.69 | 1 |
| UC4 | 6 | 0.50 | 21 | 0.76 | 0 |
| UC5 | 9 | 0.22 | 30 | 0.67 | 0 |
| UC6 | 30 | 0.20 | 93 | 0.56 | 0 |
| UC7 | 9 | 0.11 | 27 | 0.48 | 0 |
| UC8 | 9 | 0.67 | 27 | 0.70 | 0 |
| UC9 | 3 | 1.00 | 6 | 1.00 | 0 |

### Theo hội thoại

| Hội thoại | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| H01 | trượt | trượt | trượt |
| H02 | trượt | trượt | trượt |
| H03 | đạt | đạt | đạt |
| H04 | trượt | trượt | trượt |
| H05 | đạt | trượt | trượt |
| H06 | trượt | đạt | trượt |
| H07 | trượt | trượt | trượt |
| H08 | đạt | đạt | đạt |
| H09 | đạt | trượt | đạt |
| H10 | trượt | trượt | đạt |
| H11 | trượt | trượt | đạt |
| H12 | trượt | trượt | đạt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | đạt | đạt | đạt |
| H16 | đạt | đạt | đạt |
| H17 | trượt | trượt | trượt |
| H18 | đạt | đạt | đạt |
| H19 | trượt | trượt | đạt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"llm": {"provider": "azure", "model": "gpt-4.1-mini"}, "planner": "llm", "verifier": "llm", "verifier_model": "gpt-oss-120b", "name": "advisor", "seed": 0, "verifier_provider": "foundry", "regulation_source": "graph (in-process)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
