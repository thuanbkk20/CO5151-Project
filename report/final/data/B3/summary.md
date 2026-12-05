## Kết quả: make_agent_no_verifier

**Hội thoại đạt:** 0.58 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.5833 ± 0.0236

Chi phí: $0.3340 cả lần chạy · $0.00179/lượt · $0.0056/hội thoại · token vào+ra theo vai: router 156162+13914, writer 403819+54812

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.80 | 0 | 0.91 | 0.00 | 0.56 | 0.75 | 1.00 | 0.91 | – | 0.84 | 3 | 0 | 0 | 4.46 | 7.43 | 3380.10 | 0 | 0 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.60 | 45 | 0.78 | 0 |
| UC2 | 33 | 0.61 | 105 | 0.83 | 3 |
| UC3 | 24 | 0.46 | 78 | 0.81 | 3 |
| UC4 | 6 | 0.50 | 21 | 0.71 | 0 |
| UC5 | 9 | 0.67 | 30 | 0.90 | 0 |
| UC6 | 30 | 0.50 | 93 | 0.80 | 0 |
| UC7 | 9 | 0.33 | 27 | 0.56 | 0 |
| UC8 | 9 | 0.67 | 27 | 0.67 | 0 |
| UC9 | 3 | 1.00 | 6 | 1.00 | 0 |

### Theo hội thoại

| Hội thoại | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| H01 | đạt | đạt | đạt |
| H02 | trượt | trượt | trượt |
| H03 | đạt | đạt | đạt |
| H04 | trượt | trượt | trượt |
| H05 | đạt | đạt | trượt |
| H06 | trượt | trượt | trượt |
| H07 | trượt | trượt | trượt |
| H08 | đạt | đạt | đạt |
| H09 | đạt | đạt | đạt |
| H10 | đạt | đạt | đạt |
| H11 | trượt | trượt | trượt |
| H12 | đạt | đạt | đạt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | đạt | đạt | đạt |
| H16 | đạt | đạt | đạt |
| H17 | đạt | đạt | đạt |
| H18 | đạt | đạt | đạt |
| H19 | đạt | đạt | đạt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"llm": {"provider": "azure", "model": "gpt-4.1-mini"}, "planner": "llm", "verifier": "off", "verifier_model": "gpt-oss-120b", "name": "advisor-no-verifier", "seed": 0, "verifier_provider": "foundry", "regulation_source": "graph (in-process)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
