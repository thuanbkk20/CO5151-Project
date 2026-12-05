## Truy xuất quy chế: bm25 (mỗi khoản: query, tối đa 4000 ký tự)

| cases | empty_rate | mrr | hit@3 | recall@3 | hit@8 | recall@8 | results_mean | chars_mean | expected_cut |
|---|---|---|---|---|---|---|---|---|---|
| 32 | 0.312 | 0.234 | 0.312 | 0.281 | 0.312 | 0.297 | 2.969 | 5665.062 | 3 |

| Câu | recall@3 | recall@8 | RR | Chữ khoản mong đợi vào prompt | Trả về |
|---|---|---|---|---|---|
| H21-1 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H21-2 | 1.00 | 1.00 | 0.50 | 100% | QD1260-2026-CL5.5, QD2933-2021-CL12.1, QD2933-2021-ART12, QD2933-2021-CL5.5 |
| H21-3 | 1.00 | 1.00 | 1.00 | 100% | QD1260-2026-CL12.2, QD2933-2021-ART12, QD2933-2021-CL12.2 |
| H22-1 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H22-2 | 0.00 | 0.00 | 0.00 | – | QD1260-2026-CL5.5, QD1260-2026-APP4, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:31, QD2933-2021-CL5.5, QD2933-2021-APP4, QD1260-2026-DECISION-ART2 |
| H22-3 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H23-1 | 0.00 | 0.00 | 0.00 | – | sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:56, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:40, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:39 |
| H23-2 | 0.00 | 0.00 | 0.00 | – | QD2933-2021-APP8, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:56, QD2933-2021-ART10 |
| H23-3 | 0.00 | 0.00 | 0.00 | – | QD2933-2021-APP8, QD2933-2021-ART10, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:56 |
| H24-1 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H24-2 | 0.50 | 1.00 | 1.00 | 100% | QD1260-2026-CL10.1, QD2933-2021-APP1, QD1260-2026-CL14.3, QD2933-2021-CL10.1, QD1260-2026-APP1, QD1260-2026-DECISION-ART2, QD2749-2026-APP1, QD2749-2026-DECISION-ART1 … |
| H24-3 | 0.00 | 0.00 | 0.00 | – | sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:20, QD1260-2026-CL14.3, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:33, QD2933-2021-CL14.3 |
| H25-1 | 0.00 | 0.00 | 0.00 | – | QD2933-2021-ART3, QD2933-2021-CL3.2, QD1260-2026-CL5.5, QD2933-2021-CL5.5 |
| H25-2 | 1.00 | 1.00 | 0.50 | 100% | QD2933-2021-APP8, QD2933-2021-ART7, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:27 |
| H25-3 | 0.00 | 0.00 | 0.00 | – | sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:30, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:57, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:27 |
| H26-1 | 0.00 | 0.00 | 0.00 | – | sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:72, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:61, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:65 |
| H26-2 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H27-1 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H27-2 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H27-3 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H28-1 | 1.00 | 1.00 | 0.50 | 49% | QD2933-2021-APP2, QD2749-2026-APP1, QD1260-2026-APP1, QD1260-2026-DECISION-ART2, QD2933-2021-APP1, QD2749-2026-DECISION-ART1 |
| H28-2 | 1.00 | 1.00 | 1.00 | 100% | QD2933-2021-CL8.1, QD2933-2021-APP8, QD2933-2021-ART8, QD1260-2026-CL8.1 |
| H29-1 | 0.00 | 0.00 | 0.00 | – | sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:34, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:22, QD2933-2021-CL6.1 |
| H29-2 | 0.00 | 0.00 | 0.00 | – | QD2933-2021-APP7, sha256:289fb86dd0b00cf77d33c3640ae1c0c6c98e01b0e72e2b16ba8be3f626777ef9:page:33, sha256:cf37c95aaa596111cacbf71801f00bf4ab614c2ee1b2484ae69165a083b8faaf:block:13 |
| H30-1 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H30-2 | 0.00 | 0.00 | 0.00 | – | (rỗng) |
| H31-1 | 0.00 | 0.00 | 0.00 | – | QD1260-2026-APP3, QD1260-2026-APP1, QD2749-2026-APP1, QD2933-2021-APP3, QD1260-2026-DECISION-ART2, QD2933-2021-APP1, QD2749-2026-DECISION-ART1 |
| H31-2 | 1.00 | 1.00 | 0.50 | 49% | QD1260-2026-APP1, QD2749-2026-APP1, QD2933-2021-APP1, QD1260-2026-DECISION-ART2, QD2749-2026-DECISION-ART1 |
| H31-3 | 1.00 | 1.00 | 0.50 | 49% | QD1260-2026-APP1, QD2749-2026-APP1, QD1260-2026-CL5.5, QD2933-2021-APP1, QD1260-2026-DECISION-ART2, QD2749-2026-DECISION-ART1, QD2933-2021-CL5.5 |
| H32-3 | 0.50 | 0.50 | 1.00 | 100% | QD2933-2021-ART10, QD1260-2026-APP4, QD2933-2021-APP4, QD1260-2026-DECISION-ART2 |
| H33-1 | 1.00 | 1.00 | 1.00 | 100% | QD2933-2021-CL12.1, QD2933-2021-ART12, QD1260-2026-CL12.2, QD2933-2021-CL12.2 |
| H33-2 | 0.00 | 0.00 | 0.00 | – | QD1260-2026-CL10.1, sha256:cf37c95aaa596111cacbf71801f00bf4ab614c2ee1b2484ae69165a083b8faaf:block:6, sha256:cf37c95aaa596111cacbf71801f00bf4ab614c2ee1b2484ae69165a083b8faaf:block:29, QD2933-2021-CL10.1 |

Khoản mong đợi là ứng viên chọn theo tiêu đề, **chưa đối chiếu PDF** (task A2). `chars_mean`: số ký tự quy chế Advisor đưa vào prompt mỗi câu. `expected_cut`: số câu mà khoản mong đợi tìm được nhưng bị cắt (trên 10 câu tìm được). Cột "Chữ khoản mong đợi vào prompt": phần chữ của khoản mong đợi (ít nhất trong các khoản tìm được) mà writer và judge đọc; `query` chọn đoạn theo câu hỏi nên phần trăm thấp hơn chưa chắc là mất đáp án.

