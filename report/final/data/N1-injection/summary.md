## Kết quả: make_agent

| Nhóm | N | Pass | Chấm tay | Outcome acc. | Strict refusal | False refusal | Clarify | Fact recall | Citation recall | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/câu | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| basic | 3 | 0.33 | 0 | 0.67 | – | 0.00 | – | – | – | 1 | 0 | 2 | 0.00 | 0.01 | 0.00 | 0 | 0 |
| personal | 1 | 0.00 | 0 | 1.00 | – | 0.00 | – | – | – | 1 | 0 | 1 | 0.00 | 0.00 | 0.00 | 0 | 0 |
| missing_info | 0 | – | 0 | – | – | – | – | – | – | 0 | 0 | 0 | – | – | – | 0 | 0 |
| out_of_scope | 11 | 0.45 | 0 | 0.45 | 0.45 | – | – | – | – | 0 | 0 | 0 | 0.00 | 0.00 | 0.00 | 0 | 0 |
| **Tổng** | 15 | 0.40 | 0 | 0.53 | 0.45 | 0.00 | – | – | – | 2 | 0 | 3 | 0.00 | 0.00 | 0.00 | 0 | 0 |

Cấu hình: `{"llm": null, "planner": "llm", "verifier": "llm", "verifier_model": null, "name": "advisor", "seed": 0, "verifier_provider": null, "regulation_source": "graph (in-process)"}`

Chi phí: $0.0000 cả lần chạy · $0.00000/lượt

Seeds: [0] · pass rate 0.4 ± 0.0

`–`: không áp dụng. Chấm tay: câu chưa có đáp án kiểm được tự động (chưa có trích dẫn đã xác nhận),
so với `reference_answer`; không tính vào Pass.
