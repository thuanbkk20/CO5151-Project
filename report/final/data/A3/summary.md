## Kết quả: ablation_same_model_judge

**Hội thoại đạt:** 0.40 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.4 ± 0.0707

Chi phí: $0.7777 cả lần chạy · $0.00418/lượt · $0.0130/hội thoại · token vào+ra theo vai: router 155969+14028, writer 677367+82373, judge 694717+7664

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.71 | 0 | 0.77 | 0.19 | 0.59 | 0.75 | 1.00 | 0.75 | – | 0.67 | 2 | 0 | 0 | 6.69 | 12.88 | 8774.80 | 58 | 28 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.33 | 45 | 0.69 | 0 |
| UC2 | 33 | 0.48 | 105 | 0.77 | 2 |
| UC3 | 24 | 0.33 | 78 | 0.71 | 2 |
| UC4 | 6 | 0.50 | 21 | 0.71 | 0 |
| UC5 | 9 | 0.44 | 30 | 0.80 | 0 |
| UC6 | 30 | 0.33 | 93 | 0.71 | 0 |
| UC7 | 9 | 0.33 | 27 | 0.52 | 0 |
| UC8 | 9 | 0.67 | 27 | 0.70 | 0 |
| UC9 | 3 | 0.00 | 6 | 0.50 | 0 |

### Theo hội thoại

| Hội thoại | seed 0 | seed 1 | seed 2 |
|---|---|---|---|
| H01 | trượt | trượt | trượt |
| H02 | trượt | trượt | trượt |
| H03 | đạt | đạt | trượt |
| H04 | trượt | trượt | trượt |
| H05 | đạt | trượt | trượt |
| H06 | trượt | trượt | trượt |
| H07 | trượt | trượt | trượt |
| H08 | đạt | đạt | đạt |
| H09 | đạt | trượt | trượt |
| H10 | đạt | đạt | đạt |
| H11 | trượt | trượt | đạt |
| H12 | đạt | trượt | đạt |
| H13 | trượt | trượt | trượt |
| H14 | trượt | trượt | trượt |
| H15 | đạt | đạt | đạt |
| H16 | đạt | đạt | đạt |
| H17 | đạt | đạt | đạt |
| H18 | trượt | trượt | trượt |
| H19 | đạt | đạt | trượt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"llm": {"provider": "azure", "model": "gpt-4.1-mini"}, "planner": "llm", "verifier": "llm", "verifier_model": null, "name": "advisor[planner=llm,verifier=llm,judge=same]", "seed": 0, "verifier_provider": null, "regulation_source": "graph (in-process)"}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
