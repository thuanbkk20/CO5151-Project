## Kết quả: ablation_rule_planner

**Hội thoại đạt:** 0.07 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.0667 ± 0.0471

Chi phí: $0.2826 cả lần chạy · $0.00152/lượt · $0.0047/hội thoại · token vào+ra theo vai: writer 347575+44152, judge 384139+25530

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.43 | 0 | 0.47 | 0.10 | 0.22 | 1.00 | 1.00 | 0.52 | – | 0.53 | 3 | 0 | 0 | 0.01 | 10.65 | 4308.60 | 45 | 14 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.13 | 45 | 0.36 | 0 |
| UC2 | 33 | 0.03 | 105 | 0.44 | 3 |
| UC3 | 24 | 0.00 | 78 | 0.47 | 3 |
| UC4 | 6 | 0.17 | 21 | 0.52 | 0 |
| UC5 | 9 | 0.00 | 30 | 0.53 | 0 |
| UC6 | 30 | 0.07 | 93 | 0.43 | 0 |
| UC7 | 9 | 0.00 | 27 | 0.33 | 0 |
| UC8 | 9 | 0.00 | 27 | 0.22 | 0 |
| UC9 | 3 | 0.33 | 6 | 0.67 | 0 |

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
| H08 | trượt | đạt | trượt |
| H09 | trượt | trượt | trượt |
| H10 | trượt | trượt | trượt |
| H11 | trượt | trượt | trượt |
| H12 | trượt | trượt | trượt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | trượt | trượt | trượt |
| H16 | trượt | trượt | trượt |
| H17 | trượt | đạt | đạt |
| H18 | trượt | trượt | đạt |
| H19 | trượt | trượt | trượt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"llm": {"provider": "azure", "model": "gpt-4.1-mini"}, "planner": "rule", "verifier": "llm", "verifier_model": "gpt-oss-120b", "name": "advisor[planner=rule,verifier=llm,judge=foundry/gpt-oss-120b]", "seed": 0, "verifier_provider": "foundry", "regulation_source": "graph (in-process)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
