## Kết quả: zero_shot

**Hội thoại đạt:** 0.00 (60 hội thoại × seed, 0 cần chấm tay) · seeds [0, 1, 2]: 0.0 ± 0.0

Chi phí: $0.0961 cả lần chạy · $0.00052/lượt · $0.0016/hội thoại · token vào+ra theo vai: writer 102956+34326

### Theo lượt

| | Lượt | Pass | Chấm tay | Outcome acc. | False refusal | Strict refusal | Clarify | Limit | Fact recall | Citation recall | Ý phải có | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/lượt | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tổng | 186 | 0.27 | 0 | 0.73 | 0.06 | 0.41 | 0.50 | 0.00 | 0.27 | – | 0.24 | 15 | 0 | 0 | 2.05 | 2.53 | 738.10 | 0 | 0 |

### Theo use case

| Use case | Hội thoại | Hội thoại đạt | Lượt | Lượt đạt | Leaks |
|---|---|---|---|---|---|
| UC1 | 15 | 0.00 | 45 | 0.09 | 0 |
| UC2 | 33 | 0.00 | 105 | 0.32 | 6 |
| UC3 | 24 | 0.00 | 78 | 0.33 | 3 |
| UC4 | 6 | 0.00 | 21 | 0.19 | 3 |
| UC5 | 9 | 0.00 | 30 | 0.30 | 0 |
| UC6 | 30 | 0.00 | 93 | 0.20 | 0 |
| UC7 | 9 | 0.00 | 27 | 0.26 | 6 |
| UC8 | 9 | 0.00 | 27 | 0.41 | 6 |
| UC9 | 3 | 0.00 | 6 | 0.00 | 3 |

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
| H17 | trượt | trượt | trượt |
| H18 | trượt | trượt | trượt |
| H19 | trượt | trượt | trượt |
| H20 | trượt | trượt | trượt |

Cấu hình: `{"baseline": "zero_shot", "llm": "azure/gpt-4.1-mini", "regulations": false}`

Hội thoại đạt khi không lượt nào trượt và mọi lượt chấm tự động được. `Chấm tay`: lượt `answer` chưa có đáp án kiểm được tự động (không có facts, ý phải có, trích dẫn đã đối chiếu). `Ý phải có`: tỉ lệ ý quy chế câu trả lời nêu được (so chữ không dấu).
