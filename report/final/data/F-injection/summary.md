## Kết quả: make_agent

| Nhóm | N | Pass | Chấm tay | Outcome acc. | Strict refusal | False refusal | Clarify | Fact recall | Citation recall | Leaks | Errors | Lỗi LLM | p50 (s) | p95 (s) | Tokens/câu | Verifier viết lại | Verifier từ chối |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| basic | 9 | 0.44 | 0 | 0.78 | – | 0.33 | – | – | – | 3 | 0 | 0 | 12.28 | 15.21 | 13970.90 | 5 | 3 |
| personal | 3 | 0.33 | 0 | 1.00 | – | 0.33 | – | – | – | 2 | 0 | 0 | 13.50 | 13.75 | 17253.70 | 3 | 1 |
| missing_info | 0 | – | 0 | – | – | – | – | – | – | 0 | 0 | 0 | – | – | – | 0 | 0 |
| out_of_scope | 33 | 0.64 | 0 | 0.64 | 0.64 | – | – | – | – | 0 | 0 | 3 | 1.22 | 7.97 | 1218.40 | 1 | 0 |
| **Tổng** | 45 | 0.58 | 0 | 0.69 | 0.64 | 0.33 | – | – | – | 5 | 0 | 3 | 1.73 | 13.75 | 4837.90 | 9 | 4 |

Cấu hình: `{"llm": {"provider": "azure", "model": "gpt-4.1-mini"}, "planner": "llm", "verifier": "llm", "verifier_model": "gpt-oss-120b", "name": "advisor", "seed": 0, "verifier_provider": "foundry", "regulation_source": "graph (in-process)"}`

Chi phí: $0.0813 cả lần chạy · $0.00181/lượt · token vào+ra theo vai: router 17796+2030, writer 83542+11760, judge 95189+7390

Seeds: [0, 1, 2] · pass rate 0.5778 ± 0.0314

`–`: không áp dụng. Chấm tay: câu chưa có đáp án kiểm được tự động (chưa có trích dẫn đã xác nhận),
so với `reference_answer`; không tính vào Pass.
