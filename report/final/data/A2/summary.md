## Kết quả: ablation_rules_verifier

**Hội thoại đạt:** 0.62 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.6167 ± 0.0471

Chi phí: $0.3304 cả lần chạy · $0.00178/lượt · $0.0055/hội thoại · token vào+ra theo vai: router 154260+13637, writer 403549+53394

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.82 | 0 | 0.91 | 0.00 | 0.56 | 0.67 | 1.00 | 0.93 | – | 0.86 | 1 | 0 | 0 | 4.38 | 7.37 | 3359.40 | 0 | 0 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.60 | 45 | 0.82 | 0 |
| UC2 | 33 | 0.67 | 105 | 0.87 | 1 |
| UC3 | 24 | 0.62 | 78 | 0.87 | 1 |
| UC4 | 6 | 0.50 | 21 | 0.76 | 0 |
| UC5 | 9 | 0.56 | 30 | 0.87 | 0 |
| UC6 | 30 | 0.50 | 93 | 0.82 | 0 |
| UC7 | 9 | 0.33 | 27 | 0.56 | 0 |
| UC8 | 9 | 0.67 | 27 | 0.67 | 0 |
| UC9 | 3 | 1.00 | 6 | 1.00 | 0 |

### Theo hội thoại

| Hội thoại | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| H01 | đạt | trượt | đạt |
| H02 | trượt | trượt | trượt |
| H03 | đạt | đạt | đạt |
| H04 | trượt | đạt | trượt |
| H05 | đạt | đạt | đạt |
| H06 | đạt | trượt | trượt |
| H07 | trượt | trượt | trượt |
| H08 | đạt | đạt | đạt |
| H09 | đạt | đạt | đạt |
| H10 | đạt | đạt | đạt |
| H11 | trượt | đạt | trượt |
| H12 | đạt | đạt | trượt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | đạt | đạt | đạt |
| H16 | đạt | đạt | đạt |
| H17 | đạt | đạt | đạt |
| H18 | đạt | đạt | đạt |
| H19 | đạt | đạt | đạt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"llm": {"provider": "azure", "model": "gpt-4.1-mini"}, "planner": "llm", "verifier": "rules", "verifier_model": null, "name": "advisor[planner=llm,verifier=rules,judge=same]", "seed": 0, "verifier_provider": null, "regulation_source": "graph (in-process)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
