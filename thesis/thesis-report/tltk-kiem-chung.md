# Kiểm chứng tài liệu tham khảo (TLTK)

Nhật ký kiểm chứng cho `reference.bib`. Mọi trường của mọi mục được lấy từ trang gốc mở ngày
**2026-11-11**; không mục nào viết từ trí nhớ hay chép từ bản khảo sát
(`eth-nl2sql/docs/research-schema-entity-linking.md`, chỉ dùng để biết mã arXiv và vị trí số liệu).

- Kiểu trích dẫn: `biblatex`, `style=ieee`, `backend=bibtex` (cấu hình của `main.tex`, không đổi).
- Khoá: chữ thường ASCII, `tácgiảđầu + năm + từkhoá` (ví dụ `talaei2024chess`, `yu2018spider`).
  Năm trong khoá là năm của bản được trích. Với mục `@online`, năm là ngày của bản tài liệu: ngày
  phát hành, ngày commit, hoặc năm bản quyền ghi trên trang.
- Nguồn gốc đã dùng: arXiv API (`export.arxiv.org/api/query`), Crossref API và doi.org,
  file `anthology.bib.gz` và trang bài của ACL Anthology, API tìm kiếm của OpenReview,
  proceedings.neurips.cc, trang PVLDB, GitHub API, PyPI và trang chính thức của từng tổ chức.
- Không dùng được: DBLP (trang chống bot) và Semantic Scholar (lỗi 429). Hai nguồn này chỉ để
  định vị bản công bố, nên việc thiếu chúng không làm thiếu trường nào.
- 20/20 DOI trong `.bib` đã phân giải qua `doi.org/api/handles/<DOI>` (responseCode 1).

Thống kê: **43 mục**, gồm 19 bài hội nghị (`@inproceedings`, trong đó có 1 bài workshop),
6 bài tạp chí (`@article`), 6 bài chỉ có trên arXiv (`@misc`) và 12 mục web chính thống (`@online`).
Cả 43 mục đều được `\cite` ít nhất một lần, và mọi `\cite` đều có mục tương ứng.

## Bảng kiểm chứng

Ngày mở trang của mọi dòng là 2026-11-11.

| Khoá | Nguồn | Bản được dùng | URL kiểm chứng | Ghi chú |
|---|---|---|---|---|
| `talaei2024chess` | CHESS | arXiv v3 (`@misc`) | https://arxiv.org/abs/2405.16755v3 | Không có bản công bố (OpenReview chỉ có bản ghi CoRR). Các phiên bản báo số khác nhau; người dùng chọn ghi rõ v3 (bản mà bản khảo sát đã đọc). |
| `pourreza2025chasesql` | CHASE-SQL | Công bố: ICLR 2025 (Poster) | https://openreview.net/forum?id=CvGqMD5OtX | BibTeX lấy từ trường `_bibtex` của OpenReview. arXiv 2410.01943 chưa ghi venue. |
| `liu2026xiyansql` | XiYan-SQL | Công bố: IEEE TKDE 38(4) 2474–2487, 2026 | https://doi.org/10.1109/TKDE.2026.3657851 (Crossref); https://arxiv.org/abs/2507.04701 | Bản TKDE có 11 tác giả, bản preview 2411.08599 có 13. Người dùng chọn chỉ trích bản TKDE. |
| `li2023bird` | BIRD | Công bố: NeurIPS 36 (D&B), tr. 42330–42357 | https://proceedings.neurips.cc/paper_files/paper/2023/hash/83fc8fab1710363050bbd1d4b8cc0021-Abstract-Datasets_and_Benchmarks.html | Trang proceedings và PDF có 17 tác giả; arXiv v3 có 18 (thêm Rongyu Cao). Người dùng chọn theo bản NeurIPS. Tên "Kevin C. C. Chang" theo PDF (thẻ meta chỉ ghi "Kevin"). |
| `lei2025spider2` | Spider 2.0 | Công bố: ICLR 2025 (Oral) | https://openreview.net/forum?id=XmProj9cPs | OpenReview viết hoa "Hongjin SU", "ZHAOQING SUO"; ghi theo arXiv 2411.07763 là Su, Suo. |
| `nguyen2020vitext2sql` | ViText2SQL | Công bố: Findings of EMNLP 2020, tr. 4079–4085 | https://aclanthology.org/2020.findings-emnlp.364/ ; https://arxiv.org/abs/2010.01891 | ACL Anthology tách tên "Tuan Nguyen, Anh"; ghi "Nguyen, Anh Tuan" theo arXiv để in đúng "A. T. Nguyen". |
| `wood2025yellowpaper` | Ethereum yellow paper | Web chính thống (`@online`) | https://ethereum.github.io/yellowpaper/paper.pdf | Trang đầu PDF: "SHANGHAI VERSION efc5f9a – 2025-02-04", tác giả Gavin Wood. |
| `vogelsteller2015erc20` | EIP-20 | Web chính thống | https://eips.ethereum.org/EIPS/eip-20 | Theo khối "Citation" của chính trang: Ethereum Improvement Proposals, no. 20, November 2015. |
| `medvedev2024ethereumetl` | Tài liệu bộ dữ liệu `crypto_ethereum` | Web chính thống | https://ethereum-etl.readthedocs.io/en/latest/schema/ ; https://ethereum-etl.readthedocs.io/en/latest/google-bigquery/ ; https://raw.githubusercontent.com/blockchain-etl/ethereum-etl/develop/docs/citing.md | Trang Google BigQuery của tài liệu ghi "we publish all tables as a public dataset in BigQuery". Tác giả "Evgeny Medvedev and the D5 team" theo trang "How to Cite" của dự án. Ngày 2024-06-25 là commit cuối của `docs/schema.md` (3aabf9aa). Trang Schema mô tả 8 bảng, không có `amended_tokens` và không nêu con số 11 bảng. |
| `yu2018spider` | Spider | Công bố: EMNLP 2018, tr. 3911–3921 | https://aclanthology.org/D18-1425/ | |
| `hong2025survey` | Khảo sát 2406.08426 | Công bố: IEEE TKDE 37(12) 7328–7345, 2025 | https://doi.org/10.1109/TKDE.2025.3609486 (Crossref) | Chỉ dùng cho phần phân loại (đầu mục 2.3). |
| `liu2025survey` | Khảo sát 2408.05109 | Công bố: IEEE TKDE 37(10) 5735–5754, 2025 | https://doi.org/10.1109/TKDE.2025.3592032 (Crossref) | Như trên. arXiv ghi `journal_ref` "TKDE July 2025"; Crossref ghi số 10/2025, dùng Crossref. |
| `pourreza2023dinsql` | DIN-SQL | Công bố: NeurIPS 36, tr. 36339–36348 | https://proceedings.neurips.cc/paper_files/paper/2023/hash/72223cc66f63ca1aa59edaec1b3670e6-Abstract-Conference.html | |
| `dong2023c3` | C3 | arXiv (`@misc`) | https://arxiv.org/abs/2307.07306 | Không có bản công bố (Crossref, OpenReview chỉ có CoRR). arXiv ghi "lu Chen", sửa hoa thành "Lu Chen". |
| `wang2025macsql` | MAC-SQL | Công bố: COLING 2025, tr. 540–557 | https://aclanthology.org/2025.coling-main.36/ | ACL Anthology không cấp DOI cho bài này. |
| `li2023resdsql` | RESDSQL | Công bố: AAAI 2023, 37(11) 13067–13075 | https://doi.org/10.1609/aaai.v37i11.26535 (Crossref) | |
| `li2024codes` | CodeS | Công bố: Proc. ACM Manag. Data 2(3) 1–28 (SIGMOD 2024) | https://doi.org/10.1145/3654930 (Crossref) | Crossref không ghi số bài (article number); để tr. 1–28 như Crossref. |
| `caferoglu2025esql` | E-SQL | arXiv v2 (`@misc`) | https://arxiv.org/abs/2409.16751v2 | Không có bản công bố. Ghi rõ v2 (2025-01-28) vì số ở Bảng 8 chỉ có trong v2 (v1 không có 11.21 và 36.90), nên năm là 2025. |
| `cao2024rslsql` | RSL-SQL | arXiv (`@misc`) | https://arxiv.org/abs/2411.00073 | Chưa công bố; OpenReview chỉ có bản nộp ARR 01/2026 với tên khác ("Mitigating the Risk of Schema Linking ..."). |
| `qu2024tasql` | TA-SQL | Công bố: Findings of ACL 2024, tr. 5456–5471 | https://aclanthology.org/2024.findings-acl.324/ | |
| `glass2025exsl` | ExSL | arXiv (`@misc`) | https://arxiv.org/abs/2501.17174 | Không có bản công bố. |
| `maamari2024death` | 2408.07702 ("The Death of Schema Linking?") | Công bố: NeurIPS 2024 Table Representation Learning Workshop (Oral) | https://openreview.net/forum?id=fglyh5pa7d ; https://arxiv.org/abs/2408.07702v2 | Bài workshop. PDF trên OpenReview bị chặn chống bot, nên nội dung §4.2 và Bảng 2 được đối chiếu trên arXiv v2 (cùng tên, cùng tác giả). |
| `nahid2026rethinking` | 2510.14296 (Rethinking Schema Linking) | Công bố: Findings of EACL 2026, tr. 4516–4546 | https://aclanthology.org/2026.findings-eacl.236/ | |
| `brunner2021valuenet` | ValueNet | Công bố: ICDE 2021, tr. 2177–2182 | https://doi.org/10.1109/ICDE51399.2021.00220 (Crossref) | |
| `li2025omnisql` | OmniSQL | Công bố: PVLDB 18(11) 4695–4709, 2025 | https://doi.org/10.14778/3749646.3749723 (Crossref); https://www.vldb.org/pvldb/vol18/p4695-li.pdf | Số liệu đối chiếu trên PDF PVLDB. |
| `sheng2025slmsql` | SLM-SQL | Công bố: IJCNLP-AACL 2025 (Findings), tr. 1497–1512 | https://aclanthology.org/2025.findings-ijcnlp.92/ | Bản khảo sát ghi "work in progress"; thực ra đã công bố. Tên tập (booktitle) chép nguyên văn ACL Anthology, dù mã bài là `findings-ijcnlp` và mục Venue ghi "Findings". Metadata ACL tách tên "Shuai, Xu Shuai"; ghi "Xu, Shuai-Shuai" theo dòng tác giả trong PDF và arXiv. Số liệu đối chiếu trên PDF ACL. |
| `wu2020blink` | BLINK | Công bố: EMNLP 2020, tr. 6397–6407 | https://aclanthology.org/2020.emnlp-main.519/ | Chỉ dùng cho khuôn truy hồi ứng viên rồi xếp hạng lại; BLINK không có NIL (xem mục Ghi nhận sai về nguồn). |
| `ayoola2022refined` | ReFinED | Công bố: NAACL 2022 Industry Track, tr. 209–220 | https://aclanthology.org/2022.naacl-industry.24/ | |
| `saparina2024ambrosia` | AMBROSIA | Công bố: NeurIPS 37 (D&B), tr. 90600–90628 | https://proceedings.neurips.cc/paper_files/paper/2024/hash/a4c942a8405cc910f0a833d28d2573cc-Abstract-Datasets_and_Benchmarks_Track.html | |
| `hui2024qwen25coder` | Báo cáo kỹ thuật Qwen2.5-Coder | arXiv (`@misc`) | https://arxiv.org/abs/2409.12186 | Báo cáo kỹ thuật, không có bản công bố. 24 tác giả. |
| `hu2022lora` | LoRA | Công bố: ICLR 2022 (Poster) | https://openreview.net/forum?id=nZeVKeeFYf9 | OpenReview ghi "yelong shen"; ghi "Yelong Shen" theo arXiv 2106.09685. |
| `ggml2026llamacpp` | llama.cpp | Web chính thống (repo) | https://github.com/ggml-org/llama.cpp ; https://github.com/ggml-org/llama.cpp/releases/tag/b12032 | Bản b12032 (phát hành 2026-11-01), đúng bản đồ án biên dịch (`eth-nl2sql/README.md`). Tác giả "The ggml authors" theo file LICENSE. |
| `ggml2026gguf` | Đặc tả GGUF | Web chính thống (repo) | https://github.com/ggml-org/ggml/blob/master/docs/gguf.md | Đọc ở commit cd6d2b7 (2026-11-08); đặc tả định dạng phiên bản 3. |
| `whistler2024uax15` | Unicode Standard Annex #15 (NFKC) | Web chính thống | https://www.unicode.org/reports/tr15/tr15-56.html | Revision 56, Unicode 16.0.0, 2024-08-14, biên tập Ken Whistler, trạng thái "approved for publication". Chọn revision 56 vì Python 3.14.5 của dự án có `unicodedata.unidata_version` = 16.0.0. Bản mới nhất là revision 58 (Unicode 18.0.0). |
| `bachmann2026rapidfuzz` | RapidFuzz | Web chính thống (repo) | https://github.com/rapidfuzz/RapidFuzz/releases/tag/v3.14.6 | Bản 3.14.6 là bản cài trong `eth-nl2sql/.venv`. Tác giả Max Bachmann theo LICENSE và PyPI. Repo không có mục trích dẫn. |
| `mao2026sqlglot` | SQLGlot | Web chính thống (repo) | https://github.com/tobymao/sqlglot ; https://pypi.org/project/sqlglot/30.27.0/ | Bản 30.27.0 (PyPI 2026-10-30; GitHub có tag, không có release). Tác giả Toby Mao theo LICENSE và PyPI. |
| `mangrulkar2026peft` | PEFT | Web chính thống (repo) | https://github.com/huggingface/peft ; https://github.com/huggingface/peft/releases/tag/v0.21.2 | Không có bài báo. Tác giả và tiêu đề theo mục "Citing 🤗 PEFT" trong README (README ghi năm 2022). Ngày 2026-10-01 là ngày phát hành bản 0.21.2 mà đồ án dùng (`kaggle/phase2-train/uv.lock`). |
| `vonwerra2026trl` | TRL | Web chính thống (repo) | https://github.com/huggingface/trl ; https://github.com/huggingface/trl/releases/tag/v1.17.1 | Không có bài báo. Tác giả và tiêu đề theo `CITATION.cff` (`date-released` 2020-03-27 là ngày tạo repo). Ngày 2026-10-30 là ngày phát hành bản 1.17.1 mà đồ án dùng. |
| `wolf2020transformers` | Transformers | Công bố: EMNLP 2020 System Demonstrations, tr. 38–45 | https://aclanthology.org/2020.emnlp-demos.6/ | Có bài báo nên trích bài báo; bản dùng 5.22.1 ghi trong ghi chú. ACL ghi "Remi", "Alexander"; ghi "Rémi", "Alexander M." theo arXiv 1910.03771. |
| `raasveldt2019duckdb` | DuckDB | Công bố: SIGMOD 2019 (demo), tr. 1981–1984 | https://doi.org/10.1145/3299869.3320212 (Crossref) | Crossref tách tiêu đề "DuckDB" và phụ đề "an Embeddable Analytical Database". Có bài báo nên trích bài báo; bản dùng 2.0.0 ghi trong ghi chú. |
| `etherscan2026labelcloud` | Etherscan, Label Word Cloud | Web chính thống | https://etherscan.io/labelcloud | Tiêu đề trang "Label Word Cloud \| Etherscan"; năm 2026 theo dòng "© 2026" của trang. Bắt buộc trích theo `eth-nl2sql/docs/linking-method.md` §3. |
| `botsford2026ethlabels` | eth-labels | Web chính thống (repo) | https://github.com/dawsbot/eth-labels/commit/3446e22d803b399aae93945ddbdd474c8d60297b | Commit 3446e22d, 2026-07-10. Tác giả Dawson Botsford theo LICENSE. |
| `mcnemar1947note` | McNemar (1947) | Công bố: Psychometrika 12(2) 153–157 | https://doi.org/10.1007/BF02295996 (Crossref) | |

## Web chính thống, cần GVHD chấp nhận

12 mục `@online` dưới đây là công bố chính thống của tổ chức hoặc dự án (đặc tả, tài liệu, repo
phần mềm). Quy định SoICT cho phép loại này nhưng giáo viên hướng dẫn cần xác nhận.

| Khoá | Loại | Lý do cần trích |
|---|---|---|
| `wood2025yellowpaper` | Đặc tả giao thức Ethereum | Nền tảng của mục 2.1 |
| `vogelsteller2015erc20` | Đặc tả chuẩn token (EIP) | Token ERC-20 và sự kiện Transfer, mục 2.1 |
| `medvedev2024ethereumetl` | Tài liệu bộ dữ liệu | Lược đồ `crypto_ethereum`, mục 2.1 và 4.1 |
| `whistler2024uax15` | Chuẩn Unicode | Chuẩn hoá NFKC, mục 3.4.1 |
| `ggml2026llamacpp` | Repo phần mềm | Runtime suy luận, mục 2.5 và 3.6 |
| `ggml2026gguf` | Đặc tả định dạng | Định dạng model GGUF, mục 2.5 |
| `bachmann2026rapidfuzz` | Repo phần mềm | Khớp mờ, mục 3.4.2 |
| `mao2026sqlglot` | Repo phần mềm | Kiểm tra cú pháp SQL, mục 3.6 |
| `mangrulkar2026peft` | Repo phần mềm | Huấn luyện LoRA, mục 3.7 |
| `vonwerra2026trl` | Repo phần mềm | Huấn luyện LoRA, mục 3.7 |
| `etherscan2026labelcloud` | Trang dữ liệu chính thức | Nguồn gốc dữ liệu nhãn, mục 4.2 |
| `botsford2026ethlabels` | Repo dữ liệu | Bản cào nhãn Etherscan được dùng, mục 4.2 |

## Đã loại

| Nguồn | Lý do |
|---|---|
| XiYan-SQL bản preview, arXiv 2411.08599 | Người dùng chọn chỉ trích bản TKDE (khác tác giả: 13 so với 11). |
| Số 55,08 của XiYanSQL-QwenCoder-3B (model card trên Hugging Face) | Mục C: model card không phải nguồn chính thống. Đã tìm trong toàn văn bản TKDE (arXiv 2507.04701v2): không có tên model này và không có số 55,08. Ghi chú mục 2.3.3 đã ghi rõ là không nêu số. |
| Số liệu trên leaderboard BIRD và Spider 2.0 | Mục C. Các ghi chú không trích số nào từ leaderboard. |
| ViR² (VJSTE) | Mục C: bản khảo sát mới đọc phần tóm tắt. |
| EIP-1559, EIP-4844 | Tuỳ chọn, và không ghi chú nào nhắc tới phí EIP-1559, `receipt_effective_gas_price` hay giao dịch blob (tìm `1559`, `4844`, `blob`, `effective_gas` trong `Chapter/*.tex`: không có kết quả). |
| Bài báo riêng cho PEFT và TRL | Không tồn tại. Dùng repo theo cách trích dẫn mà chính dự án khuyến nghị. |

## Chưa kiểm chứng

| Nguồn | Tình trạng |
|---|---|
| Trang Google Cloud Marketplace của bộ dữ liệu (`console.cloud.google.com/marketplace/product/ethereum/crypto-ethereum-blockchain`) | Là ứng dụng JavaScript; curl chỉ nhận được khung trang "Google Cloud console", không đọc được nội dung. Không đưa vào `.bib`. Ghi chú mục 2.1 ghi rõ việc này; tài liệu của Ethereum ETL (dự án công bố bộ dữ liệu) được trích thay. |
| Nội dung bản workshop của 2408.07702 trên OpenReview | Tên, tác giả và venue đã kiểm qua API tìm kiếm của OpenReview; PDF bị chặn chống bot. Nhận định được trích (§4.2, Bảng 2) chỉ được đối chiếu trên arXiv v2. |

## Số liệu đã sửa

Không có số nào trong ghi chú bị sai. Một chỗ phải ghi rõ nguồn gốc của số:

| Vị trí | Trước | Sau |
|---|---|---|
| Chương 1, mục 1.2, ý (iii) | "Spider 2.0 có 27/547 bài về dữ liệu crypto" | "Spider 2.0 (bản Lite) có 27/547 bài về dữ liệu crypto (số tự đếm trên repo xlang-ai/Spider2, nhánh main, ngày 2026-11-01; không phải số trong bài báo)" |
| Chương 2, mục 2.2 | "Spider 2.0 (bài toán doanh nghiệp, có 27 bài về crypto)" | "Spider 2.0 (bài toán doanh nghiệp; bản Lite có 27/547 bài về crypto, số tự đếm trên repo xlang-ai/Spider2 ngày 2026-11-01, không phải số trong bài báo)" |

Thêm "bản Lite" vì 547 là số bài trong `spider2-lite.jsonl` (cùng lần đếm ngày 2026-11-01 của bản
khảo sát), còn toàn bộ Spider 2.0 có 632 bài theo tóm tắt arXiv 2411.07763v2.

Các số đã đối chiếu với bảng gốc, đều đúng:

| Ghi chú | Số trong ghi chú | Nguồn đối chiếu | Nguyên văn ở nguồn |
|---|---|---|---|
| 2.3.2, E-SQL | 1.5B: 11,21 → 36,90 EX, BIRD dev, câu hỏi được làm giàu | arXiv 2409.16751v2, Bảng 8 | "Qwen2.5 Coder 1.5B Instruct ... Overall 11.21 36.90 (↑ 25.69)"; chú thích bảng: câu hỏi làm giàu do GPT-4o sinh, model không tinh chỉnh, BIRD dev |
| 2.3.2, 2408.07702 | Lọc lược đồ có lợi cho model yếu, có hại cho model mạnh | arXiv 2408.07702v2, §4.2 và Bảng 2 | "More capable models – e.g. Gemini 1.5 Pro, ft:GPT-4o, Llama-3.1-405b – end up with a reduction in EX. Less capable models – e.g. Llama 3.1-8b, Mixtral-8x22b, Deepseek Coder-V2 – end up with a gain in EX."; Bảng 2: ft:GPT-4o "w/ TCSL 62.58 (↓ 4.77)", "w/ SCSL 55.78 (↓ 11.57)" |
| 2.3.3, OmniSQL | OmniSQL-7B 63,9 EX BIRD dev | PVLDB 18(11), Bảng 4 | Dòng "OmniSQL-7B", cột BIRD (dev) Gre: 63.9 |
| 2.5, OmniSQL | LoRA kém full fine-tune ở 7B, khoảng cách thu hẹp ở model lớn hơn | PVLDB 18(11), Bảng 4 và đoạn phân tích | "OmniSQL-7B-LoRA" BIRD (dev) Gre: 61.5; "Smaller models benefit more from full fine-tuning, while LoRA is sufficient for larger models." |
| 2.3.3, SLM-SQL | 1,5B 67,08, cần 64 mẫu sinh | ACL Anthology 2025.findings-ijcnlp.92, Bảng 2 và §4.3 | "The 1.5B variant of SLM-SQL achieved 67.08% EX"; "reducing the number of SQL samples from 64 to 16 results in a performance drop of ... 2.24 points for SLM-SQL-1.5B" |

## Ghi nhận sai về nguồn

Ba ghi chú gán cho một nguồn điều mà nguồn đó không nói. Mục 2.3.2 chỉ cần sửa trường TLTK. Với mục
2.4 và 5.2, người dùng đồng ý sửa cả câu trong trường Nội dung (2026-11-11).

| Vị trí | Ghi chú nói | Nguồn nói | Đã sửa |
|---|---|---|---|
| Chương 5, mục 5.2 | "EX theo quy ước BIRD: so kết quả dưới dạng multiset các dòng, không xét tên và thứ tự cột, số so với sai số tương đối $10^{-6}$" | BIRD định nghĩa EX là tỉ lệ câu có kết quả "identical" (bài NeurIPS, §5). Bộ chấm chính thức (`DAMO-ConvAI/bird/llm/src/evaluation.py`, dòng 26) so `set(predicted_res) == set(ground_truth_res)`: gộp dòng trùng, xét thứ tự cột, so giá trị chính xác. | Nội dung: "EX là độ đo do BIRD đề xuất ... Cách so kết quả do đồ án tự quy định, khác bộ chấm của BIRD". TLTK: BIRD chỉ cho định nghĩa EX. |
| Chương 2, mục 2.4 | Bảng bí danh, prior $P(e \mid m)$, thông tin kiểu và NIL "(BLINK, ReFinED)" | BLINK (EMNLP 2020, tr. 6398): "a valid gold entity in the KB" và "We leave the out-of-KB prediction (i.e. nil prediction) to future work"; bảng bí danh chỉ được nhắc như công trình trước. ReFinED có đủ bốn ý. | Nội dung: bốn kỹ thuật "theo ReFinED"; BLINK chỉ đóng góp khuôn truy hồi ứng viên rồi xếp hạng lại và không xử lý NIL. |
| Chương 2, mục 2.3.2 | Trường TLTK bản đầu xếp Nahid và cộng sự chung với ý "lọc lược đồ có hại cho model mạnh" | Nahid và cộng sự (Findings EACL 2026, Bảng 2): lọc bằng truy hồi hai chiều tăng EX cho cả bốn LLM: GPT-4o-mini +5,41; Gemini-2.0-flash +5,77; DeepSeek +3,00; Qwen-2.5-7B +3,03. | Trường TLTK: Maamari và cộng sự là bằng chứng cho ý này; Nahid và cộng sự là bằng chứng ngược chiều. |

Thêm hai chỗ chỉ là quan sát của đồ án: con số 11 bảng của bộ dữ liệu và bảng `amended_tokens`
(Chương 2, mục 2.1; Chương 4, mục 4.1) không có trong tài liệu Ethereum ETL. Trường TLTK của hai
mục đã ghi rõ.

## Ghi chú khác

- **2507.04701 dùng cho ý nào.** Đây là bản đầy đủ của XiYan-SQL, đăng trên IEEE TKDE. Bản khảo sát
  dùng nó cho Schema Filter (§III.B), các Bảng I–IV (độ chính xác, ablation, precision/recall của
  lược đồ) và dòng "ExSL + granite-34b-code" 73,17 trên leaderboard (Bảng I). Nay nó là mục
  `liu2026xiyansql`.
- **Hai bài khảo sát** 2406.08426 và 2408.05109 được trích ở ghi chú đầu mục 2.3 (trường TLTK mới),
  chỉ cho phần phân loại.
- **Phiên bản phần mềm** lấy từ: `eth-nl2sql/.venv` (DuckDB 2.0.0, RapidFuzz 3.14.6, SQLGlot
  30.27.0, Python 3.14.5); `eth-nl2sql/kaggle/phase2-train/uv.lock` (PEFT 0.21.2, TRL 1.17.1,
  Transformers 5.22.1); `eth-nl2sql/README.md` (llama.cpp b12032). `uv.lock` của dự án chính có
  hai bản DuckDB (1.5.6 cho Python < 3.11, 2.0.0 cho Python ≥ 3.11); môi trường thực dùng 2.0.0.
- **Tên tác giả lệch giữa các nguồn** (đã chọn như cột Ghi chú): ViText2SQL, SLM-SQL, Spider 2.0,
  LoRA, Transformers, C3, BIRD. Không trường hợp nào là khác người.

## Build

`cd thesis-report && latexmk -pdf -interaction=nonstopmode -outdir=build main.tex`, 2026-11-11:

- 38 trang (khi `\khungtrue`). `build/main.log`: 0 dòng `!`, 0 "Citation ... undefined".
  `build/main.blg`: 0 lỗi, 0 cảnh báo.
- Trang TLTK (xem bằng `pdftotext`): đủ 43 mục [1]–[43], không có khoá in đậm thô, không có "[?]";
  dấu hiển thị đúng (Caferoğlu, Ö. Ulusoy, Mühleisen); URL và DOI hiển thị đúng.
- Cảnh báo còn lại: 15 overfull box, đều trong trang TLTK, do URL và DOI không được ngắt dòng.
  Thử trên bản sao (không sửa `main.tex`): thêm bốn dòng sau ngay sau `\addbibresource{reference.bib}`
  thì còn 0 overfull, vẫn 38 trang:

  ```latex
  \setcounter{biburlnumpenalty}{9000}
  \setcounter{biburlucpenalty}{8000}
  \setcounter{biburllcpenalty}{7000}
  \appto{\bibsetup}{\sloppy}
  ```

- Các cảnh báo cũ đã biết vẫn còn: "Please (re)run BibTeX" và "There were undefined references"
  dù mọi trích dẫn đã giải được; fancyhdr `\headheight`; font size substitution.

## Kiểm tra độc lập (ARS citation-check)

Chạy skill `academic-research-skills:academic-paper` ở chế độ citation-check (quy trình của
`agents/citation_compliance_agent.md`, kiểu IEEE) bằng một agent riêng. Agent này không xem log
này, chỉ nhận `reference.bib`, `Chapter/*.tex`, PDF đã build và các quyết định của người dùng.
Nó tự đối chiếu cả 43 mục với nguồn gốc.

Kết quả: 0 trích dẫn mồ côi, 0 DOI thiếu, 20/20 DOI khớp bài, không lỗi hiển thị trên PDF, không
bài `@misc` nào có bản công bố. Agent báo 6 lỗi và 5 mục cần xem lại. Mỗi lỗi đều được kiểm lại trên
nguồn gốc trước khi sửa:

| # | Lỗi báo | Kiểm lại | Đã sửa |
|---|---|---|---|
| 1 | Ch5: quy tắc EX gán sai cho BIRD | Đúng: `evaluation.py` dòng 26 so `set(...) == set(...)` | Trường TLTK mục 5.2 |
| 2 | Ch2: BLINK không có bảng bí danh, prior, kiểu, NIL | Đúng: PDF EMNLP 2020, dòng "nil prediction ... future work" | Trường TLTK mục 2.4 |
| 3 | E-SQL: năm không khớp bản v2 | Đúng: v1 không có 11.21/36.90; v2 ngày 2025-01-28 | `year = 2025`, khoá `caferoglu2025esql` |
| 4 | Ethereum ETL: tác giả không theo cách trích của dự án | Đúng: `docs/citing.md` ghi "Evgeny Medvedev and the D5 team" | Tác giả mới, bỏ `note`, khoá `medvedev2024ethereumetl` |
| 5 | PEFT: năm 2022 không khớp bản 0.21.2 | Đúng: bản 0.21.2 phát hành 2026-10-01 | `date = 2026-10-01`, khoá `mangrulkar2026peft` |
| 6 | TRL: ngày 2020-03-27 không khớp bản 1.17.1 | Đúng: bản 1.17.1 phát hành 2026-10-30 | `date = 2026-10-30`, khoá `vonwerra2026trl` |

Mục cần xem lại:

1. Nahid và cộng sự không ủng hộ ý "có hại cho model mạnh". Đã kiểm Bảng 2 và sửa trường TLTK (xem
   mục Ghi nhận sai về nguồn).
2. Ghi chú 5.2 ghi "kiểm định McNemar chính xác hai phía", nhưng bài McNemar 1947 bị khoá trả phí,
   nên chưa đối chiếu được bài có dạng chính xác (binomial) hay chỉ dạng xấp xỉ. Nếu cần trích riêng
   dạng chính xác, phải tìm và kiểm chứng thêm một nguồn (chưa thêm vào `.bib`). Trường TLTK mục 5.2
   đã ghi điều này.
3. Con số 11 bảng và bảng `amended_tokens` không có trong tài liệu Ethereum ETL. Đã ghi trong trường
   TLTK mục 2.1 và 4.1.
4. SLM-SQL in ra như bài hội nghị chính, dù thuộc tập Findings. Giữ nguyên văn tên tập của ACL Anthology.
5. RSL-SQL đang được nộp lại ở ACL ARR 01/2026 với tên mới. Trước khi nộp luận văn nên kiểm lại xem đã có bản công bố chưa.

Các ý agent ghi là không phải lỗi, chỉ để lưu ý khi viết văn xuôi:
- E-SQL: câu hỏi được GPT-4o làm giàu, model 1.5B chỉ sinh SQL (§4.5).
- OmniSQL: LoRA của OmniSQL dùng r = 256 trên q/k/v, khác cấu hình r = 16 trên mọi lớp linear của đồ án.
- AMBROSIA: việc ánh xạ ba loại mơ hồ của AMBROSIA sang tham chiếu theo lớp là diễn giải của đồ án.
- RESDSQL: là `@inproceedings` nên không in số kỳ (no. 11).
- LoRA: tên hội nghị giữ đúng nguyên văn OpenReview, không có số thứ tự.
