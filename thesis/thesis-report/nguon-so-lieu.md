# Nguồn số liệu

Mỗi con số trong luận văn có một dòng ở đây: vị trí, con số, file hoặc lệnh nguồn. Đường dẫn
`data/...` tính từ `eth-nl2sql/`. "Docs" là số chỉ có trong tài liệu dự án, chưa đối chiếu được
với file đo hiện hành. Các script đối chiếu một lần (chỉ đọc Parquet và CSV, không mở
`ethereum.duckdb`) nằm ở scratchpad của phiên 2026-11-11; truy vấn của chúng được ghi lại ở cột
nguồn để chạy lại được.

## Chương 3

Lập ngày 2026-11-12, theo bản Chương 3 dài 18 trang (trang 6–23; Chương 4 bắt đầu ở trang 24). Vị
trí "đoạn n" đếm các đoạn văn trong mục, không tính bảng, hình, công thức và thuật toán; "TQ" là
hai đoạn mở chương, "KC" là đoạn kết chương. Đường dẫn `src/...`, `data/...`, `kaggle/...`,
`models/...` tính từ `eth-nl2sql/`; mã nguồn đọc ở commit `11c7769` (2026-11-09), cây làm việc
sạch. Ví dụ chạy xuyên suốt là câu `q00014` của tập phát triển; các điểm số ví dụ lấy từ trường
`candidates` của `data/linking/dev.predictions.jsonl` (đầu ra thật của bộ liên kết), không tính tay.

### 3.1 Tổng quan giải pháp

| Vị trí | Con số | Nguồn |
|---|---|---|
| 3.1 đoạn 1; Hình 3.1 | 8 bước B1–B8 | Docs `proposed-method.md` §4; khớp mã: B1–B5 `entity_linking.py` (docstring), B6–B7 `prompt_builder.py`, B8 `sql_execution.py` |
| 3.1 đoạn 2; Hình 3.1 | Hỏi lại tối đa một lần | `sql_generation.py`: `MAX_ATTEMPTS = 2` ("the reply and one repair") |
| 3.1 đoạn 3 | Mô hình 1,5 và 3 tỉ tham số; GPU 4 GB | `README.md` mục "Sinh SQL bằng model local" (Qwen2.5-Coder 1.5B/3B Instruct GGUF; `CMAKE_CUDA_ARCHITECTURES=75` là GTX 1650); `nvidia-smi` ngày 2026-11-12: GTX 1650, 4.096 MiB |
| Hình 3.1 | Q4_K_M trên llama.cpp; `main` 6 bảng; tài nguyên từng bước | `README.md` (bảng file GGUF); `ethereum.report.json` → `tables` (6 khoá); tài nguyên theo `entity_linking_resources.load_resources` và `prompt_builder.py`. Ô B3, B4 ghi "lượt gọi tháng 9 (`main`)" vì `load_resources` đếm `main.transactions` một lần khi khởi động; `token_stats` dùng ở B4 để loại contract token (`class_members`) |
| 3.1 đoạn 2 | Dữ liệu giao dịch: bộ liên kết đọc một lần khi khởi động, B8 truy vấn cho từng câu | `entity_linking_resources.py` dòng 128–133 (`address_calls`); `sql_execution.SqlRunner.run` |
| TQ đoạn 1 | "Hơn một nghìn token" dùng lại một symbol | 1.200 token mang symbol USDT (Chương 4, mục 4.2.1 đoạn 4) |

### 3.2 Bốn đặc thù của dữ liệu blockchain

| Vị trí | Con số | Nguồn |
|---|---|---|
| 3.2 đoạn 2; Bảng 3.1 | Tornado.Cash có 63 địa chỉ | `data/prompts/dev.predictions.prompts.jsonl`, câu `q00014`, dòng khối gợi ý "all 63 addresses of Tornado.Cash"; `entity_addresses.csv`: 63 dòng `tornado-cash` (`auto`), trong đó 12 có `is_contract = true`, 51 để trống (không hoạt động trong tháng 9). Vì vậy chương không viết "63 địa chỉ contract" |
| 3.2 đoạn 3; Bảng 3.1 | 1.200 token mang symbol USDT; chỉ một là USDT thật | Như Chương 4, mục 4.2.1 đoạn 4 (`tokens/*.parquet`) |
| 3.2 đoạn 4 | Chia $10^{18}$; chia $10^{decimals}$ | `data/schema/property_senses.csv`: `eth_amount` = `value / 1e18`; `token_amount` = `CAST(value AS DECIMAL(38,0)) / 1e{decimals}` |
| Bảng 3.1 | Ví dụ "top 3 bridges", "the mixer", "TC" | "top 3 bridges": câu `q00112` của `data/benchmark/dev.jsonl`; "the mixer", "TC", "máy trộn Tornado": `entity_aliases.csv` (bí danh `approved` của `tornado-cash`) |

### 3.3 Thiết kế cơ sở tri thức

| Vị trí | Con số | Nguồn |
|---|---|---|
| Bảng 3.2 | Bảng và cột của lược đồ `link`, `meta` | `src/eth_nl2sql/build_duckdb.py` → `load_link` (7 bảng `link`), `_load_meta` (`meta.tables`, `meta.columns`) |
| Bảng 3.2 | Bước dùng mỗi bảng | `entity_linking.py`, `entity_linking_resources.py` (B2–B4, B8 qua `placeholder_addresses`), `prompt_builder.py` (B6, B7: `_describe`, `evidence`) |
| 3.3 đoạn 1 | Bộ liên kết đọc KB một lần, kèm số giao dịch tháng 9 tới mỗi địa chỉ | `entity_linking_resources.py`: docstring, truy vấn `address_calls` trên `main.transactions` |
| 3.3 đoạn 4 | Mỗi token có lượt chuyển một dòng; số ví gọi | `build_duckdb.py`: `link.token_stats` dựng từ `main.tokens` với `count(DISTINCT from_address)` theo `to_address` |
| 3.3 đoạn 5 | 5 loại nghĩa; `{E}`, `{decimals}` | `src/eth_nl2sql/property_senses.py`: `KINDS`, `PLACEHOLDERS` |
| 3.3 đoạn 5 | Kiểm tra biểu thức bằng `EXPLAIN` khi nạp | `build_duckdb.py` → `_usable_senses`; `property_senses.probe_sql` |
| 3.3 đoạn 5 | Hai giá trị ví dụ, trong 200.000 dòng đầu | `build_duckdb.py`: `EXAMPLE_ROWS = 200_000`; truy vấn `... ORDER BY count(*) DESC, v LIMIT 2` trong `_load_meta` |
| 3.3 đoạn 5; Bảng 3.2 | Mô tả bảng do đồ án viết; mô tả cột của BigQuery trừ 3 cột suy ra | `src/eth_nl2sql/bigquery_schema.py`: dòng 26 "BigQuery publishes no table descriptions" (`TABLE_DESCRIPTIONS`); `PROJECT_COLUMNS` (`transactions.blob_count`, `tokens.token_standards`, `tokens.protocols`) |

### 3.4 Liên kết thực thể và thuộc tính

| Vị trí | Con số | Nguồn |
|---|---|---|
| 3.4 đoạn 1 | Năm ứng viên đầu | `entity_linking.py`: `TOP_K = 5` |
| 3.4 đoạn 2 | Câu ví dụ `q00014` | `data/benchmark/dev.jsonl` (mẫu `entity_distinct_callers`) |
| 3.4.1 | Mười từ của câu ví dụ | `entity_linking.tokenize` trên câu `q00014` (10 từ, kể cả "19") |
| 3.4.2 đoạn 1 | 40 chữ số hệ mười sáu | `entity_linking.py`: `ADDRESS_RE` (`0x[0-9a-fA-F]{40}`); mã giao dịch `TX_HASH_RE` (64), số block `BLOCK_RE`, `LONG_NUMBER_RE` chỉ bị đánh dấu (`_blocked`) |
| 3.4.2 đoạn 1 | Biểu thức thời gian dài nhất được chọn | `entity_linking_time.parse_time` ("the longest expression wins") |
| 3.4.2 đoạn 2; Thuật toán 3.1 | Dãy 1 đến 5 từ | `MAX_NGRAM = 5` |
| 3.4.2 đoạn 4; Thuật toán 3.1 | Ngưỡng khớp mờ 80; tối đa 10 bí danh; bí danh và dãy từ 5 ký tự | `FUZZY_CUTOFF = 80`; `process.extract(..., limit=10)`; `FUZZY_MIN_CHARS = 5` (cả `fuzzy_choices` và khoá của dãy) trong `_fuzzy` |
| 3.4.2 đoạn 4 | Ngưỡng 0,9 | `LINK_THRESHOLD = 0.9` |
| 3.4.2 đoạn 6 | "on September 19" = [19/9, 20/9) | `data/linking/dev.predictions.jsonl`, `q00014` → `time` |
| 3.4.3 đoạn 1; Phương trình 3.1 | $b$: 0,1 thực thể, 0,1 lớp, 0,05 địa chỉ, 0 token; $w_p$ = 0,2; $w_h$ = 0,5; $w_c$ = 0,3; $s$ từ 0,8 tới dưới 1 với khớp mờ | `entity_linking.py`: `TYPE_BONUS`, `PRIOR_WEIGHT`, `HINT_WEIGHT`, `CONTEXT_WEIGHT`, `_rank`; `score / 100` với `score_cutoff = FUZZY_CUTOFF` trong `_fuzzy` |
| 3.4.3 đoạn 1 | Tương thích gợi ý kiểu; ngữ cảnh | `HINT_COMPATIBLE`, `CONTEXT_COMPATIBLE`, `TOKEN_SENSE_TARGETS`, `ENTITY_SENSE_TARGETS`; biến `context` trong `link` |
| Phương trình 3.2; 3.4.3 đoạn 2 | $\pi = \ln(1 + a)$ và định nghĩa $a$ theo kiểu | `entity_linking_resources.LinkingResources.prior` (`math.log1p` của `callers`, `activity`, `address_calls`; lớp 0) |
| 3.4.3 đoạn 2 | Đoạn 0 tới 0,2 | Phép chia cho `best_prior[t.type]` trong `_rank`, nhân `PRIOR_WEIGHT` |
| 3.4.3 đoạn 3 | Thứ tự phá hoà | `_rank`: `ranked.sort(key=lambda r: (-r[0], TYPE_ORDER[...], r[2].id))`; `TYPE_ORDER` |
| 3.4.3 đoạn 4 | `q00014`: 1,6 | `dev.predictions.jsonl` → `q00014.mentions[0].candidates` (1,6 = 1 + 0,1 + 0,2 + 0,3) |
| 3.4.3 đoạn 4 | Mantle: 1,6 / 1,2 (`q00001`); 1,5 / 1,3 (`q00083`) | `dev.predictions.jsonl` → `candidates` của hai câu |
| 3.4.3 đoạn 4 | "Ba câu khác"; Tether: 1,6 / 1,2 / 1,0531; 53 ví gọi; $0{,}2 \cdot \ln 54 / \ln 3.380.089 \approx 0{,}053$ | `dev.predictions.jsonl` → `q00033` (ứng viên thứ ba `0x8c6edcf4…`, vào tập ứng viên qua tên "Tether"); điểm 1,0531 suy ra đúng $a = 53$; cùng địa chỉ là token mang symbol USDT có nhiều ví gọi nhất sau USDT thật ở Chương 4 mục 4.2.1 đoạn 4 (53; USDT thật 3.380.088) |
| 3.4.4 đoạn 1 | N mặc định 5 | `DEFAULT_TOP_N = 5`; từ chỉ cỡ `CLASS_BEFORE`, `CLASS_AFTER`, `NUMBER_WORDS`, `_class_extent` |
| 3.4.4 đoạn 2 | Quy tắc thành viên, gộp lên tổ tiên, bỏ contract token, xếp theo lượt được gọi, hoà theo mã | `EntityLinker.class_members`; docs `linking-labels.md` §2 |
| 3.4.4 đoạn 2 | `q00105`: MetaMask, Across Protocol, Layer Zero, Circle CCTP, Mayan; 54 địa chỉ | `data/prompts/dev.predictions.prompts.jsonl`, câu `q00105`, dòng khối gợi ý của "cầu nối chuỗi lớn" |
| 3.4.4 đoạn 2 | USDC không tính cho Circle CCTP; DAI, USDS, SKY không tính cho Sky trong lớp cho vay | `entity_addresses.csv`: USDC (`0xa0b8…eb48`) thuộc thực thể `circle` (lớp `stablecoin`, không có `bridge`), `circle-cctp` có 4 địa chỉ không token; `sky` có lớp `lending` và các địa chỉ "Sky: Dai Stablecoin", "Sky: USDS Token", "Sky: SKY Token"; quy tắc trong `class_members`; docs `linking-labels.md` §2 (quyết định c) |
| 3.4.4 đoạn 1 | N lấy từ con số trong các từ chỉ cỡ phía trước | `_class_extent` (số hoặc `NUMBER_WORDS` liền trước tên lớp) |
| 3.4.5 đoạn 1 | 146 cụm từ, 36 nghĩa | Như Bảng 4.3 (`property_phrases.csv`, `property_senses.csv`) |
| 3.4.5 đoạn 1 | 12 đại lượng, 12 lọc, 6 đếm, 3 chiều, 3 không hỗ trợ | `property_senses.csv` → cột `kind` (36 dòng `approved`) |
| 3.4.5 đoạn 1 | Cắt hậu tố, lượng từ cho nghĩa đếm | `entity_linking.py`: `stem`, `singular`, `QUANTIFIERS` (trong `__init__`) |
| 3.4.5 đoạn 2 | Chọn nghĩa theo kiểu; nghĩa ngầm `tx_success`, `of_token`; nghĩa không hỗ trợ | `EntityLinker._properties`; biểu thức `receipt_status = 1`, `token_address IN {E}` trong `property_senses.csv` |
| 3.4.5 đoạn 3 | Nghĩa của `q00014` | `dev.predictions.jsonl` → `q00014.properties` (`distinct_senders`, `contract_called`) |

### 3.5 Khối gợi ý có ký hiệu giữ chỗ và dựng prompt

| Vị trí | Con số | Nguồn |
|---|---|---|
| 3.5.1 đoạn 1; Hình 3.2 | Sáu quy tắc, nguyên văn system prompt | `src/eth_nl2sql/prompt_builder.py`: `SYSTEM_PROMPT` (5 quy tắc) + `PLACEHOLDER_RULE`; trùng nguyên văn với `messages[0]` của `q00014` |
| 3.5.1 đoạn 2 | Phần chung 4.195 token | Đo 2026-11-12: `shared_prefix` của `sql_generation.py` trên `data/prompts/dev.predictions.prompts.jsonl`, qua `llama-server` b12032 với file 3B Q4_K_M (`-c 8192 -ngl 0 -np 1 --cache-ram 0`). Khớp docs `proposed-method.md` §7 ("4.195 token"). Lược đồ rút gọn: 149 token (chỉ system prompt) |
| 3.5.1 đoạn 2 | Biến thể lược đồ rút gọn | `PromptBuilder.main_table`, `_tables` |
| 3.5.2 đoạn 1–2 | Thứ tự dòng của khối gợi ý; mô tả đích; `{E}`, `{decimals}`, `= '0x…'`, `(implied: …)`, đơn vị, gợi ý | `PromptBuilder.evidence`, `_describe`, `_bind`; `IMPLICIT_TEXT`, `UNITS_EN` |
| 3.5.2 đoạn 2 | Hai nghĩa có gợi ý riêng, nguyên văn | `property_senses.csv` → cột `evidence_hint` (`contract_called`, `token_amount`; 34 nghĩa khác để trống) |
| Hình 3.2; 3.5.2 đoạn 3 | Prompt `q00014`, 5 dòng khối gợi ý | `data/prompts/dev.predictions.prompts.jsonl`, dòng `q00014`; phần lược đồ chỉ giữ dòng `CREATE TABLE transactions (` và cột `receipt_status`, nguyên văn |
| 3.5.3 đoạn 2 | 4.608 địa chỉ | `dev.predictions.prompts.jsonl`, câu `q00117`, dòng "DEX lớn": "the 4608 addresses of the top 5 members" |
| 3.5.3 đoạn 2 | 42 ký tự | `0x` + 40 chữ số hệ mười sáu |
| 3.5.3 đoạn 2; Bảng 3.3 | 4.253 / 4.359 / 4.448; 873 / 1.437 / 1.547; 4.213 / 4.463 / 364.600, 40 vượt; 4.165 / 4.176 / 4.214; 161 và 177 prompt | Đo lại 2026-11-12 21:30 (+07): `uv run --frozen --no-sync eth-nl2sql count-prompt-tokens --server http://127.0.0.1:8099 --report <scratchpad>/dev.prompt-tokens.json` trên 5 file `data/prompts/dev*.jsonl` (SHA256 đầu: `a61f00182f0f`, `9f3517eaaa69`, `f512dcf064f8`, `498080506aa6`, `254100f188dd`), server như dòng 4.195 token. `dev.prompts.jsonl` (liên kết chuẩn) cho cùng số với bản mặc định. Khớp `data/predictions/dev.prompt-tokens.json` (commit 2026-11-07), trừ trung vị bản chép địa chỉ: 4.461 trong file đó, 4.463 khi đo lại |
| 3.5.3 đoạn 2; Bảng 3.3 | Ngữ cảnh 8.192; 512 cho câu trả lời; 7.680 | `README.md` (`llama-server -c 8192`); `cli.py`: `--max-tokens` mặc định 512; `sql_generation._fits` |
| 3.5.3 đoạn 2 | 58 đến 253 token | 4.253 − 4.195; 4.448 − 4.195 |

### 3.6 Sinh SQL và hậu xử lý

| Vị trí | Con số | Nguồn |
|---|---|---|
| 3.6 đoạn 1 | llama.cpp b12032; file GGUF Q4_K_M chính thức | `README.md` (bảng file GGUF, lệnh biên dịch); `tltk-kiem-chung.md` (`ggml2026llamacpp`) |
| 3.6 đoạn 1 | Ngữ cảnh 8.192, một luồng, mọi lớp trên GPU | `README.md`: `-c 8192 -ngl 99 -fa on -np 1 --cache-ram 0` |
| 3.6 đoạn 1 | Nhiệt độ 0, hạt giống 0, tối đa 512 token | `OpenAICompatibleClient.generation_parameters`; `cli.py` (`--max-tokens` 512) |
| 3.6 đoạn 1 | Không gửi prompt dài hơn 7.680 token | `sql_generation._fits`, `generate_one` (`skipped`) |
| 3.6 đoạn 2 | Bốn bước của B8; DuckDB phải parse, PostgreSQL chỉ ghi lại; `(NULL)` | `src/eth_nl2sql/sql_execution.py`: `extract_sql`, `SqlRunner.check`, `run`; `entity_linking.substitute_placeholders` |
| 3.6 đoạn 2 | 4 GB, 30 giây, tắt truy cập file | `SqlRunner.__init__`: `memory_limit="4GB"`, `timeout=30.0`, `SET enable_external_access = false`; `cli.py` `--timeout` mặc định 30 |
| 3.6 đoạn 3 | Hỏi lại đúng một lần; thông báo lỗi DuckDB rút còn dòng đầu, tối đa 300 ký tự, bỏ danh sách địa chỉ | `MAX_ATTEMPTS = 2`; `repair_messages`; `sql_execution._short` (chỉ áp cho lỗi thực thi), `MAX_ERROR_CHARS = 300`; các loại lỗi khác có thông báo cố định |
| 3.6 đoạn 3 | Kiểm tra ký hiệu giữ chỗ; mọi SQL chuẩn dev dùng đủ ký hiệu | `sql_generation.missing_placeholders`, `generate_one`; docstring đầu `sql_generation.py` ("every gold query of dev uses every placeholder of its record") |
| 3.6 đoạn 4 | Tiền tố cố định, 4.195 token | `sql_generation.shared_prefix`, `OpenAICompatibleClient.prime`, docstring đầu file; số token như 3.5.1 |

### 3.7 Tinh chỉnh LoRA

| Vị trí | Con số | Nguồn |
|---|---|---|
| 3.7 đoạn 1 | Chỉ địa chỉ gõ sẵn xuất hiện trong prompt | `prompt_builder._bind` (`IN {E}` → `= '0x…'`), `_describe`; đếm chuỗi `0x` + 40 chữ số hệ mười sáu trong phần khối gợi ý và câu hỏi: 12/161 prompt `sql` của `dev.predictions.prompts.jsonl`, 88/1.968 ví dụ của `data/train/sft.jsonl` (chương không ghi hai số này) |
| 3.7 đoạn 2 | Định dạng ví dụ: prompt = system + user, câu trả lời = tin nhắn assistant; cùng tin nhắn hệ thống, lược đồ, định dạng khối gợi ý với prompt suy luận | `kaggle/phase2-train/train_lora.py` → `load_examples` (`messages[:2]`, `messages[2:]`); `train_build.py` dựng prompt bằng `PromptBuilder` |
| 3.7 đoạn 2 | Khuôn chat giống hệt GGUF trên 1.968 ví dụ | Docs `phase2-plan.md` §4 (test `kaggle/phase2-train/tests` render cả 1.968 ví dụ, cả 1.5B và 3B); `README.md` mục "Huấn luyện trên Kaggle" |
| 3.7 đoạn 2; Phương trình 3.3 | Mất mát chỉ trên câu trả lời, `<|im_end|>` và ký tự xuống dòng; chuẩn hoá theo tổng số token trả lời của lô | `train_lora.py`: `SFTConfig(completion_only_loss=True, assistant_only_loss=False)`, `check_tokenized`, `END_OF_TURN`; chuẩn hoá: TRL 1.17.1 `sft_trainer.py` → `compute_loss` dùng `num_items_in_batch` (đọc trong `kaggle/phase2-train/.venv`) |
| 3.7 đoạn 2 | Mỗi ví dụ dài hơn 4.200 token | Chương 4 mục 4.4.2 (4.277–4.624, `sft.tokens.json`) |
| 3.7 đoạn 2 | Phần trả lời 25–141 token, trung vị 89 | `models/lora/1.5b-run/run.json` và `3b-run/run.json` → `tokenized.train.trained_tokens`; docs `phase2-plan.md` §4 |
| 3.7 đoạn 2 | Bộ từ vựng 151.936 | `models/hf/qwen2.5-coder-1.5b-instruct/config.json` → `vocab_size`; docs `phase2-plan.md` §4 |
| Bảng 3.4; 3.7 đoạn 3 | r 16, α 32, dropout 0,05; 7 mô-đun; lr 2·10⁻⁴ cosine, khởi động 5%; 2 epoch; lô 1 × 16; 6.144 token; fp16; gradient checkpointing; hạt giống 0 | `kaggle/phase2-train/config.json` (băm khớp `data/train/freeze.json` → `training_config`); `train_lora.make_trainer` |
| Bảng 3.4; 3.7 đoạn 3 | 18.464.768 và 29.933.568 tham số huấn luyện | `models/lora/1.5b-run/run.json`, `3b-run/run.json` → `parameters.trainable` |
| 3.7 đoạn 3 | 1,2% và 1,0% | `trainable / (total − trainable)`: 18.464.768 / 1.543.714.304 = 1,196%; 29.933.568 / 3.085.938.688 = 0,970% (`parameters.total` trong `run.json`) |
| 3.7 đoạn 3 | $\alpha / r = 2$ | 32 / 16 |
| 3.7 đoạn 3 | 1.870 ví dụ, 117 bước mỗi epoch, 98 ví dụ theo dõi | `run.json` → `tokenized.train.examples` 1.870, `tokenized.val.examples` 98; ⌈1.870 / 16⌉ = 117; docs `phase2-plan.md` §4 ("mỗi epoch có 117 bước") |
| 3.7 đoạn 3 | Tham số bộ điều hợp 32 bit | `run.json` → `parameters.trainable_dtypes` = `torch.float32` |
| Bảng 3.4 | TRL 1.17.1, PEFT 0.21.2, Transformers 5.22.1; một T4 16 GB | `kaggle/phase2-train/uv.lock`; `tltk-kiem-chung.md`; `config.json` → `hardware`; docs `phase2-plan.md` §4 |
| 3.7 đoạn 4 | Sau khi huấn luyện xong, bộ điều hợp mỗi epoch được chuyển sang GGUF 16 bit bằng `convert_lora_to_gguf.py` của b12032 | `train_lora.py` → `train` (chuyển ở bước 5, sau `trainer.train()`, dòng 641 và 672–679), `LLAMA_CPP`; `config.json` → `export` |
| 3.7 đoạn 4 | Bộ điều hợp epoch 2 ở hệ số 0: cả 177 câu (161 câu gọi mô hình) có quyết định và câu trả lời giống hệt giai đoạn 1, cả hai mô hình | `data/predictions/dev-phase2-1.5b.log` và `dev-phase2-3b.log`, dòng 6: "runtime check passed: the 177 replies at scale 0 are identical to phase 1"; `scripts/phase2_dev.sh` dòng 115–137 (`--lora-scaled …-e2.gguf:0`, so `(decision, replies)` của từng câu); 161 câu `sql` theo Bảng 3.3 |
| 3.7 đoạn 5 | Chọn điểm lưu: EX dev cao hơn, hoà thì epoch 2 | `config.json` → `checkpoint_selection`; `dev-phase2-*.summary.json` → `rule` |
| 3.7 đoạn 5 | Tối đa 2 lần huấn luyện; ±9 câu (khoảng 0,05); dừng sớm khi NaN hoặc mất mát theo dõi tăng | `config.json` → `stop_rule`; docs `proposed-method.md` §9 quyết định 23, `phase2-plan.md` §9; 9 / 177 = 0,051 |

### Chỗ lệch giữa docs và code (Chương 3)

Chương mô tả theo mã nguồn ở mọi trường hợp dưới đây. Không chỗ nào cần hỏi lại người dùng: các
chỗ lệch là docs viết tóm tắt hoặc viết trước khi cài đặt, còn mã nguồn là cái đã chạy để ra mọi kết
quả.

| # | Nội dung | Docs | Mã nguồn | Cách trình bày |
|---|---|---|---|---|
| 1 | Công thức điểm B3 | "Điểm = điểm khớp chuỗi + prior + điểm tương thích kiểu" (`proposed-method.md` §4 dòng B3; khung 3.4.3) | Tổng năm thành phần: $s$ + thưởng kiểu (0,1/0,1/0,05/0) + 0,2 × prior chuẩn hoá theo kiểu + 0,5 × gợi ý kiểu (±1) + 0,3 × ngữ cảnh (`_rank`) | Phương trình 3.1 theo mã nguồn, ghi đủ trọng số |
| 2 | Ngưỡng NIL | "Dưới ngưỡng thì NIL" (không nói ngưỡng của đại lượng nào) | Ngưỡng 0,9 áp lên điểm khớp chuỗi của ứng viên hạng 1, không lên tổng điểm (`best["match"] < LINK_THRESHOLD`) | Ghi rõ ở 3.4.3 đoạn 3 |
| 3 | Prior của thực thể | "Thực thể dùng hoạt động tháng 9" | $\ln(1 + a)$ với $a$ = số giao dịch có `to_address` thuộc địa chỉ của thực thể và các con; địa chỉ có tên dùng số giao dịch tới chính nó; lớp bằng 0 | Phương trình 3.2 |
| 4 | Số ví gọi token USDT giả | "0–2" (`linking-method.md` §4; khung 3.4.3) | Lớn nhất 53 (đã ghi ở Chương 4, chỗ lệch #8) | Dùng 53 trong ví dụ Tether |
| 5 | Số cụm từ chỉ thuộc tính | 115 (khung 3.4.5) | 146 | Dùng 146 (Chương 4, chỗ lệch #1) |
| 6 | Biểu thức chính quy của B2 | Khung và `proposed-method.md` §4: regex cho địa chỉ, tx hash, số block, ngày tháng, như thể đều thành cụm đề cập | Chỉ địa chỉ thành cụm đề cập (`literal_address`); tx hash và số block chỉ bị đánh dấu để không đọc thành tên; thời gian thành `time` | 3.4.2 đoạn 1 |
| 7 | Khớp mờ | "n-gram ký tự + edit distance" (`proposed-method.md` §4) | RapidFuzz `fuzz.ratio` (độ tương tự Indel) ≥ 80, top 10, chỉ bí danh ≥ 5 ký tự của thực thể/địa chỉ/lớp (không token), số phải trùng, không thêm từ; ứng viên mờ được sinh cho mọi dãy không khớp chính xác và cạnh tranh theo luật cụm dài nhất | 3.4.2 đoạn 4–5 |
| 8 | Từ chỉ loại | "sàn, ví, đồng, token" (tiếng Việt) | Thêm từ tiếng Anh (exchange, wallet, protocol, ...) và gợi ý token từ từ chỉ lượng hoặc động từ chuyển đứng trước tên (`TYPE_HINTS`, `TOKEN_BEFORE`) | 3.4.2 đoạn 3 |
| 9 | Thành viên lớp | `linking-method.md` §2 (2026-10-31): gán ở mức địa chỉ theo nhãn eth-labels | Mức thực thể đã duyệt; mức địa chỉ chỉ cho thực thể nhóm (`class_members`; khớp `linking-labels.md` §2, quyết định b) | Theo mã nguồn và `linking-labels.md` |
| 10 | Lược đồ rút gọn (B6) | "Chỉ giữ các bảng mà mọi nghĩa đều dùng được" (khung 3.5; `proposed-method.md` §5) | Đúng một bảng chung thì chỉ giữ bảng đó; nếu không thì giữ hợp các bảng của các nghĩa; không có thì giữ cả sáu (`_tables`) | 3.5.1 đoạn 2 |
| 11 | Mô tả cột bản tiếng Việt | `proposed-method.md` §4 dòng B7: "kèm bản VI khi có" | `meta.columns` chỉ có mô tả BigQuery; prompt không có bản tiếng Việt (§8 ghi "còn thiếu bản tiếng Việt") | Chương không nhắc bản tiếng Việt |
| 12 | Ví dụ khối gợi ý | `proposed-method.md` §5: ví dụ Tornado Cash viết trước khi cài đặt (dòng `{E1} = Tornado.Cash (protocol, mixer): tập đóng 63 địa chỉ contract. Dùng: ...`) | Định dạng thật: `"cụm": {E1} = all 63 addresses of Tornado.Cash (protocol; mixer, sanctioned)`, mỗi nghĩa một dòng `"cụm": biểu thức` | Hình 3.2 lấy prompt thật `q00014` |
| 13 | Độ dài prompt | `proposed-method.md` §5 (đo 2026-11-02): mặc định 4.253/4.356/4.440; rút gọn 873/1.426/1.547; chép địa chỉ 4.213/4.452/364.591; không khối gợi ý 4.165/4.176/4.214. Khung 3.5: 364.591, 4.440 | Đo lại 2026-11-12: 4.253/4.359/4.448; 873/1.437/1.547; 4.213/4.463/364.600; 4.165/4.176/4.214 | Dùng số đo lại. Số docs đo trước khi thêm `evidence_hint` (2026-11-03), nên prompt có gợi ý dài hơn; `phase2-plan.md` §2.4 đã ghi 4.253–4.448 |
| 14 | Kiểm tra cú pháp và hỏi lại ở B8 | `proposed-method.md` §4 dòng B8: "parse bằng SQLGlot trong tập con DuckDB∩Postgres; lỗi cú pháp thì cho sửa lại 1 lần" | Chỉ bắt buộc parse như DuckDB, PostgreSQL chỉ ghi lại; mọi loại lỗi (kể cả thực thi, quá giờ, thiếu ký hiệu giữ chỗ) đều được hỏi lại một lần (`sql_execution.py`; khớp `proposed-method.md` §7) | 3.6 đoạn 2–3 |
| 15 | Chuẩn hoá chữ | "chữ thường" | `casefold()` (mạnh hơn `lower()`), sau đó NFKD và bỏ dấu kết hợp | Chương viết "chuyển về chữ thường"; khác biệt không ảnh hưởng tiếng Việt và tiếng Anh |
| 16 | SQL cuối chạy trên BigQuery | "chạy được cả trên DuckDB lẫn BigQuery" (`proposed-method.md` §5; khung 3.1, nguyên tắc iii) | Câu SQL theo phương ngữ DuckDB: `tokens` của `main` là `tokens_latest` của BigQuery (`bigquery_schema.SOURCE_TABLES`); nghĩa `hour` dùng `date_trunc('hour', …)`; `token_amount` dùng `DECIMAL(38,0)`, vượt 29 chữ số phần nguyên của `NUMERIC` trên BigQuery. SQL chuẩn chỉ cam kết tập con DuckDB ∩ PostgreSQL (Chương 4, mục 4.3.2) | Nguyên tắc thứ ba giữ ý "chỉ chạm lược đồ `main`, không phụ thuộc KB, giữ tên cột của BigQuery", bỏ khẳng định chạy được trên BigQuery |
| 17 | Mô tả trong `meta` | "Mô tả chính thức của BigQuery cho 69 cột" (`README.md`; Chương 4 mục 4.1 đoạn 6); docs không nói về mô tả bảng | Mô tả bảng do dự án viết (`TABLE_DESCRIPTIONS`, "BigQuery publishes no table descriptions"); 3/69 cột có mô tả của dự án (`PROJECT_COLUMNS`) | 3.3 đoạn 5 nêu rõ; Chương 4 mục 4.1 đoạn 6 đã sửa theo code ngày 2026-11-13 |
| 18 | Cảnh báo tập mở | "Trả lời kèm cảnh báo" (`proposed-method.md` §9 quyết định 4) | Cảnh báo chỉ có trong `warnings` của bản ghi và một dòng khối gợi ý (`prompt_builder.evidence`); đầu ra của `generate-sql` không mang cảnh báo | 3.2 đoạn 2 và 3.3 đoạn 2 viết "khối gợi ý ghi rằng kết quả là cận dưới" |

Ngoài ra, bản dựng trước khi viết Chương 3 đã có cảnh báo "Missing character ... ucrr8v" ở listing
của Chương 4 (mục 4.3.1): `language=SQL` của gói listings mặc định `showstringspaces=true`, và font
Courier T5 không có ký tự khoảng trắng nhìn thấy, nên hai chuỗi `'2026-09-01 00:00:00'` hiện thành
`'2026-09-0100:00:00'`. Chương 4 không thuộc phạm vi sửa của lượt này; listing của Chương 3 không
dùng `language=SQL` nên không bị.

## Chương 4

Lập ngày 2026-11-11, cập nhật 2026-11-12 sau rà soát độc lập và 2026-11-13 sau lượt đối chiếu với mã nguồn (mục "Sửa theo code ngày 2026-11-13" cuối mục này), theo bản Chương 4 dài 13 trang (trang 24–36, sau khi Chương 3 có văn xuôi). Vị trí "đoạn n" đếm các đoạn văn trong mục, không tính bảng.

### 4.1 Cơ sở dữ liệu Ethereum tháng 9/2026

| Vị trí | Con số | Nguồn |
|---|---|---|
| 4.1 đoạn 1 | Trích xuất ngày 31/10/2026 | `data/raw/2026-09/manifest.json`: `jobs[*].finished_at` 2026-10-31 14:17–15:19 UTC, `completed_at` 2026-10-31T15:23:36Z |
| 4.1 đoạn 1 | Khoảng [1/9, 1/10) UTC | `data/raw/2026-09/manifest.json` → `window` |
| 4.1 đoạn 1; (i) ở đoạn kiểm chứng | 64 file Parquet (30 + 30 theo ngày, 4 theo tháng) | `data/db/ethereum.report.json` → `sources` (64 khoá); `data/raw/2026-09/SHA256SUMS` (64 dòng) |
| 4.1 đoạn 1 | Sandbox bị giới hạn dung lượng lưu trữ (không ghi số) | Docs: `README.md` mục "Dữ liệu tháng 2026-09" ghi 10 GB; con số bị bỏ khỏi chương vì nguồn chính thức (tài liệu BigQuery sandbox, "10 GiB") chưa có trong `reference.bib` |
| 4.1 đoạn 1 | 106,0 GB bị tính phí | `manifest.json`: Σ`jobs[*].bytes_billed` + Σ`jobs[*].parity_bytes_billed` = 105.999.499.264 byte. README ghi "106 GB" |
| 4.1 đoạn 1 | 82,2 GB trích xuất | Σ`jobs[*].bytes_billed` = 82.165.366.784 byte |
| 4.1 đoạn 1 | 23,8 GB đối chiếu | Σ`jobs[*].parity_bytes_billed` = 23.834.132.480 byte |
| 4.1 đoạn 2 | 11 bảng của bộ dữ liệu | Docs: `docs/data-scope.md` ("11 view"). Quan sát của đồ án, không có trong tài liệu Ethereum ETL (`tltk-kiem-chung.md`, mục Ghi nhận sai về nguồn) |
| 4.1 đoạn 2; Bảng 4.1 | Dùng 6 bảng | `ethereum.report.json` → `tables` (6 khoá) |
| Bảng 4.1 | 215.033; 56.880.856; 103.638.134; 309.264; 95.473; 95.473 | `ethereum.report.json` → `tables.*.rows`; khớp `manifest.json` → Σ`jobs[*].rows` theo bảng |
| Bảng 4.1; 4.1 đoạn 3; Kết chương | Tổng 161.234.233; "161,2 triệu" | Tổng sáu số trên |
| 4.1 đoạn 3 | 103,6 triệu; gấp 1,8 lần | 103.638.134 / 56.880.856 = 1,822 |
| 4.1 đoạn 3 | Bốn bảng còn lại < 0,5% | (215.033 + 309.264 + 95.473 + 95.473) / 161.234.233 = 0,44% |
| 4.1 đoạn 4 | Ngân sách quét 150 GB | Docs: `docs/data-scope.md` (bảng "Bảng không dùng", dòng `traces`) |
| Bảng 4.2 | Ảnh chụp `tokens` ngày 31/10/2026 | `docs/data-scope.md`; ngày trích xuất ở `manifest.json` |
| 4.1 đoạn 6 | DuckDB 2.0.0 | `ethereum.report.json` → `duckdb_version` |
| 4.1 đoạn 6 | 69 cột | `ethereum.report.json` → `meta.columns` |
| 4.1 đoạn 6 | 69 trong 99 cột của sáu bảng nguồn; tên bảng như Bảng 4.1 | `data/schema/bigquery_crypto_ethereum.json` (99 cột: blocks 23, transactions 25, token_transfers 9, contracts 8, tokens_latest 30, amended_tokens 4) so với cột của `data/raw/2026-09/*/*.parquet` (69); danh sách `SELECT` ở `extract_bigquery.py` dòng 53–156; `bigquery_schema.SOURCE_TABLES` (`tokens` ← `tokens_latest`) |
| 4.1 đoạn 6 | 66 cột mang mô tả của BigQuery; 3 cột suy ra và mô tả bảng do đồ án viết | `bigquery_schema.py`: `PROJECT_COLUMNS` (`blob_count`, `token_standards`, `protocols`), `TABLE_DESCRIPTIONS` ("BigQuery publishes no table descriptions"); `meta.columns.description_source` |
| Bảng 4.1 | `transactions` bỏ `input`, `block_hash`, `receipt_root` | Như dòng 69/99 cột (`blob_versioned_hashes` được thay bằng `blob_count`, là một trong ba cột suy ra) |
| 4.1 đoạn 6 | 2 giá trị ví dụ mỗi cột | `src/eth_nl2sql/build_duckdb.py` → `_load_meta` (`LIMIT 2` trong 200.000 dòng đầu); docs `README.md` mục "Database DuckDB" |
| 4.1 đoạn 6 | `transactions.value` là `DECIMAL(38,0)` thay cho `NUMERIC`; `token_transfers.value` vẫn là chuỗi, tới 78 chữ số; ba cột suy ra | Docs: `README.md` mục "Database DuckDB" |
| 4.1 đoạn 7 | 553 giá trị tổng hợp | `data/raw/2026-09/parity.json` → `tables`: blocks 180, transactions 180, token_transfers 180, tokens 5, contracts 4, amended_tokens 4 |
| 4.1 đoạn 7 | Sáu kiểm tra khi nạp: (i)–(v) và (vi) biểu thức nghĩa thuộc tính bind được | `build_duckdb.py`: dòng 112–133 (SHA256), 191–204 (parity), 177–189 (fingerprint), 207–225 (khoá ngoại), 358–360 (mô tả cột), 242–254 + 261 (`_usable_senses`, `EXPLAIN`); cả sáu chạy trong `build_database` trước khi thay file. Parity: theo ngày với blocks, transactions, token_transfers (180 giá trị mỗi bảng), trên cả bảng với 3 bảng còn lại (`parity.json`) |
| 4.1 đoạn 7 | 0 dòng treo ở 3 quan hệ | `ethereum.report.json` → `foreign_key_violations` (3 khoá, đều 0) |
| 4.1 đoạn 7 | Lần nạp ngày 1/11/2026 | `ethereum.report.json` → `built_at` 2026-11-01T10:01:22Z (lược đồ `link` nạp lại 2026-11-04, `link_loaded_at`) |

### 4.2 Xây dựng và duyệt cơ sở tri thức

| Vị trí | Con số | Nguồn |
|---|---|---|
| 4.2.1 đoạn 1 | Commit `3446e22d`, ngày 10/7/2026 | `data/raw/labels/eth-labels/source.json` → `commit`; ngày commit theo `tltk-kiem-chung.md` (mục `botsford2026ethlabels`) |
| 4.2.1 đoạn 1 | SHA256 của 2 file dữ liệu | `source.json` → `files` (accounts.csv, tokens.csv) |
| 4.2.1 đoạn 1 | 113.194 dòng; 86.924 địa chỉ | `accounts.csv`, `chainId = '1'`: `count(*)`, `count(DISTINCT lower(address))` (đọc bằng DuckDB, `escape='\'`, như `entity_knowledge_base._load_activity`) |
| 4.2.1 đoạn 2 | Mọi địa chỉ đúng định dạng | Kiểm `^0x[0-9a-fA-F]{40}$` trên 113.194 dòng: 0 dòng sai. Docs `linking-method.md` §3 ghi "khớp 100%" |
| 4.2.1 đoạn 2 | 98,4% trên 7.567 token | Một symbol nhãn cho mỗi địa chỉ token của eth-labels (`tokens.csv`, chainId 1) nối với `data/raw/2026-09/tokens/*.parquet`: khớp 7.444/7.567 = 98,37%. Docs `linking-method.md` §3: 7.446/7.567 = 98,40% (chênh 2 vì địa chỉ có nhiều symbol nhãn, cách chọn khác nhau) |
| 4.2.1 đoạn 2 | 5.870 / 86.924 | Địa chỉ nhãn (chainId 1) xuất hiện ở `to_address` hoặc `from_address` của `transactions/*.parquet`: 5.870. Khớp docs `linking-method.md` §3 |
| 4.2.1 đoạn 2 | 28,5% không có `nameTag` | Địa chỉ không có `nameTag` khác rỗng và khác chuỗi `'null'`: 24.739 / 86.924 = 28,46%. Docs ghi 28% |
| 4.2.1 đoạn 2 | Không có slug `uniswap`; 5.000 ví "Binance Dep" dưới slug `bilaxy` | `accounts.csv`: `count(*) WHERE label='uniswap'` = 0; `count(DISTINCT address) WHERE label='bilaxy' AND nameTag ILIKE 'binance dep%'` = 5.000 |
| 4.2.1 đoạn 3 | 5 quy tắc; (i), (ii), (iv), (v) áp khi sinh bản nháp, (iii) do bước kiểm tra; bí danh token chỉ cho token ≥ 100 ví gọi | `entity_knowledge_base.draft` (dòng 303–457; `min_token_callers = 100`, dòng 308, 325–333), `check` (dòng 600–604, `CONTRACT_TAG_RE`); `tests/test_entity_knowledge_base.py`; docs `linking-method.md` §3 |
| 4.2.1 đoạn 4 | 1.200 token mang symbol USDT | `tokens/*.parquet`: `count(*) WHERE symbol='USDT'` = 1.200. Docs `benchmark.md` §3 cũng ghi 1.200; `linking-method.md` §4 ghi 1.208 (xem mục Chỗ lệch) |
| 4.2.1 đoạn 4 | 88,4% lượt chuyển thuộc token có symbol trùng | `token_transfers/*.parquet` nối `tokens`: 91.660.389 / 103.638.134 = 88,44% (symbol khác rỗng, dùng chung bởi ≥ 2 token) |
| 4.2.1 đoạn 4 | USDT thật 3.380.088 ví gọi | `data/entity_knowledge_base/entity_addresses.csv`, dòng `tether, 0xdac17f…1ec7`, cột `callers`; tính lại từ `transactions/*.parquet` (`count(DISTINCT from_address)` theo `to_address`) cùng kết quả |
| 4.2.1 đoạn 4 | Không token USDT khác quá 53 ví gọi | Cùng truy vấn: lớn nhất trong 1.199 token còn lại = 53 (`0x8c6edcf4…fade`) |
| 4.2.1 đoạn 4; Bảng 4.3 | 95.473 token có thống kê | `ethereum.report.json` → `link.token_stats` |
| 4.2.2 đoạn 1 | 4 file CSV; 4 trạng thái | `data/entity_knowledge_base/` (4 file); docs `linking-method.md` §5 |
| 4.2.2 đoạn 1 | `draft-entities` ghi 3 file; dòng `auto` sinh lại toàn bộ, dòng chờ/đã duyệt chỉ làm mới cột bằng chứng; dòng mới: thực thể `pending`, địa chỉ và bí danh `auto`, bí danh bị loại theo (v) là `rejected` | `entity_knowledge_base.merge_sheet` (dòng 211–229), `draft` (dòng 357, 386, 437) |
| 4.2.2 đoạn 1 | Quy tắc nạp vào `link` theo từng bảng; bí danh token không cần thực thể | `entity_knowledge_base.usable` (dòng 499–541) |
| 4.2.2 đoạn 2 | Đợt 1–2: 90 thực thể | `entities.csv`, `status = approved`: ghi chú `[Claude]` 47 + không ghi chú 3 (mev-bot, revolut, bundler) + `[Claude đợt 2]` 40 = 90 |
| 4.2.2 đoạn 2 | Đợt 3: 53; SushiSwap v2, v3 | `entities.csv`: ghi chú `[Claude đợt 3]` 53, gồm `sushiswap-v2`, `sushiswap-v3` |
| 4.2.2 đoạn 2 | Đợt 4: 26, trong đó 16 loại sàn | `entities.csv`: ghi chú `[Claude đợt 4]` 26; `kind = exchange` 16 |
| 4.2.2 đoạn 2 | 11 bí danh nhãn cũ bị loại tự động | `entity_aliases.csv`: `target_type = address, status = rejected` 11; docs `linking-method.md` §6 |
| Bảng 4.3 | CSV: 1.080; 58.284; 63.118; 21; 36; 146 | Số dòng của `entities.csv`, `entity_addresses.csv`, `entity_aliases.csv`, `entity_classes.csv`, `data/schema/property_senses.csv`, `data/schema/property_phrases.csv` |
| Bảng 4.3; 4.2.3; Kết chương | `link`: 169; 43.717; 47.535; 21; 95.473; 36; 146 | `ethereum.report.json` → `link`. 169 khớp `entities.csv` (`approved`); 43.717 khớp số dòng địa chỉ `auto` của thực thể đã duyệt |
| 4.2.3 | 15,6% | 169 / 1.080 |
| 4.2.3 | 125 tập đóng, 44 tập mở; 32 sàn trong tập mở | `entities.csv` (`approved`): `address_set`; `kind = exchange` trong nhóm `open` |
| 4.2.3 | Thành viên lớp: dex 12, dex-aggregator 9, bridge 15, lending 10, layer-2 12 | `entities.csv` (`approved`), gộp `same_as`, gộp lên cha cùng lớp (quy tắc `linking-labels.md` §2). Khớp docs `benchmark.md` §7 |
| 4.2.3 | Còn 34, 23, 9 ứng viên `pending` mang nhãn `bridge`, `dex`, `layer-2` | `entities.csv`: `status = pending` và lớp nằm trong cột `classes` (`dex-aggregator`, `lending`: 0) |
| 4.2.3 | 73 cụm tiếng Việt, 70 tiếng Anh, 3 dùng chung | `property_phrases.csv` → cột `lang` (`vi`, `en`, `any`) |
| 4.3.1 đoạn 1 | `liquid-staking`, `nft-marketplace` chỉ 2 thành viên | Cùng cách đếm trên `entities.csv`; docs `benchmark.md` §1 quyết định 2 |

### 4.3 Bộ đánh giá song ngữ

| Vị trí | Con số | Nguồn |
|---|---|---|
| 4.3 đoạn mở | Hạt giống 20261101 | `data/benchmark/manifest.json` → `seed` |
| 4.3 đoạn mở | Sinh ngày 3/11/2026 | `manifest.json` → `created` |
| 4.3 đoạn mở; 4.3.1; Kết chương | 505 câu | `manifest.json` → `files.dev.jsonl.questions` 177 + `files.test.jsonl.questions` 328 |
| 4.3.1 đoạn 2; Bảng 4.4 | 40 mẫu, 8 nhóm | `manifest.json` → `templates` (40 khoá, trường `group`) |
| 4.3.1 đoạn 2 | 33 mẫu có 2 cách diễn đạt mỗi ngôn ngữ, 7 mẫu có 1 cách | `src/eth_nl2sql/benchmark_templates.py` → `TEMPLATES[*].variants[*].surfaces` (mẫu 1 cách: 2 `literal_*`, 3 `nil_*`, `unsupported_usd_value`, `unsupported_internal_eth`). Docs `benchmark.md` §3 ghi "2–3" (xem mục Chỗ lệch) |
| 4.3.1 đoạn 2 | 260 tiếng Việt, 245 tiếng Anh | `manifest.json` → `counts.by_split_lang`: dev 91/86, test 169/159 |
| 4.3.1 đoạn 2 | NIL: 16 câu tên không khớp bí danh, 8 câu tên thực thể chưa duyệt | Đếm `nil_reason` trong jsonl (chỉ đếm): `not_in_kb` dev 4 + test 12, `not_reviewed` dev 4 + test 4; khớp docs `benchmark.md` §8 |
| 4.3.1 đoạn 2 | 24 câu NIL, 24 câu không hỗ trợ | `manifest.json` → `counts.by_group` (`nil`, `unsupported`); đếm lại trên jsonl: NIL dev 8, test 16; không hỗ trợ dev 8 (`internal_eth`), test 16 (`balance` 8, `usd_value` 8) |
| Bảng 4.4 | Mẫu và câu theo nhóm, tập | `manifest.json` → `templates[*].group`, `.split`, `.questions` |
| Bảng 4.4 | Đặc thù theo nhóm (A: 98/51; B: 0/8; C: 0/52; D: 0/8/70; E: 22/32/60; H: 16/6) | `manifest.json` → `phenomena` theo `question_id`, nhóm lấy từ `template_id` trong `dev.jsonl`/`test.jsonl` (chỉ đếm) |
| Bảng 4.4; 4.3.1 đoạn 3 | Tổng đặc thù 136; 157; 70; 60 | `manifest.json` → `counts.by_phenomenon` |
| 4.3.1 đoạn 3 | Bí danh chủ yếu ở A, C, E: 135 câu | 51 + 52 + 32 từ Bảng 4.4 |
| 4.3.1 ví dụ | Câu Tornado Cash, SQL chuẩn | Câu mẫu của `entity_eth_received` trong docs `benchmark.md` §4 và `linking-labels.md` §7 ví dụ 1 (không lấy từ dev/test) |
| 4.3.1 đoạn cuối | Token: có decimals, không ERC-721, ≥ 1.000 ví gọi, không lượt chuyển > 38 chữ số, mỗi bí danh chỉ token được gọi nhiều nhất, một nửa số lần rút trong 30 token nhiều ví gọi nhất; địa chỉ gõ sẵn: 200 địa chỉ đầu trong 600 địa chỉ nhiều giao dịch nhất ngày 15/9, trừ địa chỉ KB và token; N mặc định 5; đích có hoạt động trong tháng 9 | `src/eth_nl2sql/benchmark_build.py`: `MIN_TOKEN_CALLERS`, `MAX_TOKEN_DIGITS`, `POPULAR_TOKENS`, `DEFAULT_TOP_N` (dòng 64–70), lọc token dòng 342–372, rút token dòng 545–554, địa chỉ gõ sẵn dòng 298–315, `_activity` dòng 233–257 |
| 4.3.2 đoạn 1 | `7k−6`, `7k+1`; 38 chữ số | Docs: `benchmark.md` §2 |
| 4.3.3 đoạn 1 | Dev 14 mẫu, 177 câu (91/86); test 26 mẫu, 328 câu (169/159) | `manifest.json` → `templates[*].split`, `files`, `counts.by_split_lang` |
| 4.3.3 đoạn 1 | 161 và 296 câu có SQL chuẩn | Đếm `gold_sql` khác rỗng trong `dev.jsonl`, `test.jsonl` (chỉ đếm) |
| 4.3.3 đoạn 2 | 10 giây; 4 GB; nội dung ba bước; chỉ bước (iii) làm rút lại, (i)–(ii) làm bộ sinh dừng; giá trị đơn khác NULL và 0 | `benchmark_build.py`: `QUERY_TIMEOUT = 10.0`, `memory_limit` 4GB (dòng 838–843), `verify` (dòng 629–645); `benchmark_validate.py`: `check_record` (63–113), `check_sql` (129–155), `run_sql`, `informative` (158–180) |
| 4.3.3 đoạn 2 | 62 câu loại: 27; 26; 9 | `manifest.json` → Σ`templates[*].rejected`: "no token received by this target" 27, "empty result" 26, "duplicate question" 9 |
| 4.3.3 đoạn 3 | Đổi chiều 114/123 (dev), 185/187 (test) | `manifest.json` → `counts.discriminates` (`dev/direction`, `test/direction`) |
| 4.3.3 đoạn 3 | Thời gian 105/105, 195/198 | `counts.discriminates` (`dev/time`, `test/time`) |
| 4.3.3 đoạn 3 | Trạng thái nói rõ 26/26 (test) | `discriminates[q].status` của các câu test có `tx_success` hoặc `tx_failed` không ngầm (`entity_failed_calls` 14, `contract_creation_count` 12) |
| 4.3.3 đoạn 3–4 | Trạng thái ngầm 31/35 (dev), 46/60 (test) | `discriminates[q].status` của các câu có `tx_success` `implicit = true`; tổng khớp `counts.discriminates` dev/status 31/35, test/status 72/86 = 26/26 + 46/60 |
| 4.3.3 đoạn 4 | Trước ưu tiên mềm: 13/60 (test), 11/35 (dev) | Docs: `benchmark.md` §8, bảng "Khả năng phân biệt" (lần sinh trước, không còn file đo) |
| 4.3.3 đoạn 4 | 20 ứng viên; cùng mẫu, biến thể, ngôn ngữ, cách diễn đạt rút lại | `benchmark_build.py`: `STATUS_ALTERNATIVES = 20`, `_alternative` (dòng 653–671), `make_record` rút `surface` (dòng 590). So commit `260a2cd` với HEAD: 13/59 câu thay đổi dùng cách diễn đạt khác (theo lượt đối chiếu 2026-11-13) |
| 4.3.3 đoạn 4 | 14 câu còn lại = 13 + 1 | `discriminates` của câu test có `tx_success` ngầm và `status = false`: `address_largest_eth_sent` 13, `literal_eth_received` 1 |
| 4.3.3 đoạn 4 | 7 mẫu có `tx_success` ngầm được áp ưu tiên | Mẫu có `tx_success` ngầm trong jsonl trừ `address_largest_eth_sent`: `entity_eth_received`, `address_eth_received`, `address_eth_sent`, `class_eth_received`, `ambiguous_volume`, `ambiguous_value_received`, `literal_eth_received`; docs `benchmark.md` §6 bước 5 |
| 4.3.3 đoạn 5 | Thay 6 câu (4 dev, 2 test) ngày 3/11/2026 | Docs: `benchmark.md` §8 ("Bỏ câu hoà ở LIMIT"), `proposed-method.md` §8 |
| 4.3.3 đoạn 5 | Không ứng viên hết hoà thì giữ câu cũ và ghi cảnh báo | `benchmark_build.py` dòng 728–748 (`TIE_ALTERNATIVES = 20`); không có log của lần sinh 3/11 để biết điều này có xảy ra không, nên chương chỉ mô tả hành vi |
| 4.3.3 đoạn 5 | Lỗi SQL chuẩn ở hai mẫu "lớn nhất": 10/26 câu chỉ hỏi số lượng | Docs: `proposed-method.md` §8 (mục "Lỗi gold ở hai template 'lớn nhất'"; 16/26 câu hỏi "giao dịch nào") |

### 4.4 Dữ liệu huấn luyện cho tinh chỉnh

| Vị trí | Con số | Nguồn |
|---|---|---|
| 4.4.1 đoạn 1; Bảng 4.5 | 30 mẫu, 6 nhóm | `data/train/manifest.json` → `templates` (30 khoá, trường `group`) |
| 4.4.1 đoạn 2 | Dev: 9/12 mẫu gần (123 câu), 3 mẫu xa (38 câu) | `train/manifest.json` → `leakage.held_out`: mẫu `split = dev` có `near` khác rỗng; câu theo `questions`. Mẫu xa: `entity_top_callers`, `literal_tx_sent_count`, `top_block_producers` |
| 4.4.1 đoạn 2 | Test: 13/22 mẫu gần (180 câu), 9 mẫu xa (116 câu) | Như trên, `split = test`. Khớp docs `phase2-plan.md` §5.5 |
| 4.4.1 đoạn 2 | 23 cặp theo ngày/giờ, 17 cặp đổi chiều | `leakage.near`: đếm hậu tố `dimension` 23, `direction` 17 (còn `grain` 2, `mention` 1) |
| 4.4.1 đoạn 2 | 9 mẫu huấn luyện gần tập kiểm tra | `leakage.near`: mẫu có ít nhất một quan hệ `test:`; docs `proposed-method.md` §9 quyết định 26 |
| 4.4.2 đoạn 1 | Hạt giống 20261104 | `train/manifest.json` → `seed` |
| 4.4.2 đoạn 1; Bảng 4.5 | 2.000 câu | `train/manifest.json` → `totals.target`, `totals.generated` |
| 4.4.2 đoạn 2; Bảng 4.5; Kết chương | Giữ 1.968 (98,4%) | `totals.kept`; 1.968 / 2.000 |
| Bảng 4.5; 4.4.2 đoạn 2 | 981 tiếng Việt, 987 tiếng Anh | `by_lang`: train/vi 932 + val/vi 49; train/en 938 + val/en 49 |
| Bảng 4.5; 4.4.2 đoạn 2 | 98 câu theo dõi | `totals.val` |
| Bảng 4.5 | Theo nhóm: dự kiến, giữ lại, tiếng Việt/Anh, theo dõi | `templates[*].target`, `.kept`, `.val` theo `group`; tiếng Việt/Anh đếm trên `data/train/train.jsonl` theo `template_id` và `lang` |
| 4.4.2 đoạn 2 | 32 câu loại: 20; 11; 1 | `dropped`: "placeholders differ" 21 (trong đó `known_losses` "entity read as token" 20), "decision nil" 11 |
| 4.4.2 đoạn 2 | Không mẫu nào mất quá 20% | `templates[*]`: lớn nhất `entity_top_tokens_received` 8/68 = 11,8% |
| 4.4.2 đoạn 2 | Tập nghĩa trùng nhãn chuẩn ở cả 1.968 câu | `totals.senses_mismatch` = 0; `train.jsonl` → `linked_senses_match` đều `true` |
| 4.4.2 đoạn 1 | Bộ lọc L1 có bốn điều kiện, kể cả không còn `{E}` chưa gán | `train_build.l1_reason` (dòng 195–222); điều kiện `{E}` loại 0 câu ở S2 (`dropped.jsonl`) |
| 4.4.2 đoạn 1 | Chia xấp xỉ tỉ lệ nhóm | `train_templates.GROUP_QUESTIONS`: F = 340/2.000 = 17%, benchmark 72/457 = 15,8% |
| 4.4.2 đoạn 2 | 4.277–4.624 token, trung vị 4.462 | `data/train/sft.tokens.json` → `files.data/train/sft.jsonl` (`min`, `median`, `max`) |
| 4.4.2 đoạn 2 | Độ dài chuỗi tối đa 6.144 | Docs: `proposed-method.md` §9 quyết định 18 |
| 4.4.2 đoạn 3; 4.4.3 | 20 thực thể giữ riêng; 41 ứng viên | `train/manifest.json` → `holdout_entities` (20), `holdout.candidates` (41) |
| 4.4.2 đoạn 3 | 57 ví hoặc contract thuộc hoặc mang tên thực thể giữ riêng; 9 token; tổ tiên hay con cháu | `holdout.removed.addresses` 57, `holdout.removed.tokens` 9; `train_build.hold_out` (dòng 112–134), `family` (dòng 80–87) |
| 4.4.3 đoạn 1 | R1–R9; ngưỡng 0,8 | Docs: `phase2-plan.md` §3 |
| 4.4.3 đoạn 1 | Chỉ R1–R3 làm bộ sinh dừng; R4, R8 loại câu khi sinh; R9 là kiểm thử | `src/eth_nl2sql/train_build.py` (docstring, bước 1–3); `tests/test_train_templates.py` (R9). Docs `phase2-plan.md` §3 ghi "gặp lỗi thì dừng" cho cả nhóm (xem mục Chỗ lệch) |
| 4.4.3 đoạn 1 | 0 vi phạm | `leakage.violations` = 0 |
| 4.4.3 đoạn 1 | 4 mẫu giống câu dev 0,83–0,91 | `leakage.similar_wording`: `entity_gas_used` 0,87, `address_token_sent` 0,91, `class_daily_callers` 0,83, `class_gas_used` 0,87 |
| 4.4.3 đoạn 2 | Đóng băng 22:42 ngày 5/11/2026 (giờ máy, UTC+7) | `data/train/freeze.json` → `created` 2026-11-05T22:42:25; `docs/phase2-plan.md` §7 (S3 "2026-11-05 22:42"); máy có `date +%z` = +0700 |
| 4.4.3 đoạn 2 | Chạy tập kiểm tra giai đoạn 1 lúc 00:24 ngày 6/11/2026 | `data/predictions/test-phase1.log`, dòng đầu "2026-11-06 00:24:27 phase 1 on test (S4)"; liên kết tập kiểm tra bắt đầu 00:38:54 |
| 4.4.3 đoạn 2 | Chưa đọc tập kiểm tra; kịch bản chạy test chỉ đối chiếu băm của dữ liệu và cấu hình huấn luyện | `freeze.json` → `test_read_before_freeze` = false; `scripts/phase1_test.sh` dòng 66–81 (chỉ `freeze.json` → `train` và `training_config`, không đối chiếu `code` hay `knowledge_base_files`) |
| 4.4.3 đoạn 2 | Băm hiện hành vẫn khớp với dữ liệu, cấu hình huấn luyện, KB | SHA256 tính lại ngày 2026-11-11/12: 5 file `freeze.json` → `train`, `training_config` (`kaggle/phase2-train/config.json`) và 6 file `knowledge_base_files`: đều khớp. 3/21 file mã nguồn đã đổi sau đóng băng (`cli.py`, `execution_evaluation.py`, `sql_generation.py`; kiểm lại 2026-11-12); chương không khẳng định mã nguồn không đổi |

### Chỗ lệch giữa docs và file đo (Chương 4)

Đã dùng số của file đo ở mọi trường hợp dưới đây. Không chỗ nào cần hỏi lại người dùng, vì file
đo cho câu trả lời rõ.

| # | Nội dung | Docs | File đo | Ghi chú |
|---|---|---|---|---|
| 1 | Số cụm từ chỉ thuộc tính | 115 (`proposed-method.md` §2, §8; ghi chú khung Chương 3 mục 3.4.5 và Chương 4 mục 4.2) | 146 (`property_phrases.csv`, `ethereum.report.json` → `link.property_phrases`) | Băm của `property_phrases.csv` khớp `benchmark/manifest.json` và `train/manifest.json`, nên bộ đánh giá và dữ liệu huấn luyện đều dùng bản 146 cụm. Chương 3 cần sửa khi viết văn xuôi |
| 2 | Số bí danh nạp vào `link` | 47.533 (`proposed-method.md` §8; khung 4.2) | 47.535 (`ethereum.report.json`) | |
| 3 | Số câu có đặc thù nhiều địa chỉ / bí danh | 137 / 154 (`benchmark.md` §8; khung 4.3.1) | 136 / 157 (`benchmark/manifest.json` → `counts.by_phenomenon`) | Manifest trong commit đầu (2026-11-01) có 137/154; số mới là của lần sinh lại 2026-11-03 |
| 4 | Câu test phân biệt được lỗi bỏ thời gian | 197/199 (`benchmark.md` §8) | 195/198 | Như trên, số docs đo trước lần sinh lại 2026-11-03 |
| 5 | Câu test có `tx_success` ngầm không phân biệt được | "13 câu, đều thuộc `address_largest_eth_sent`" (`benchmark.md` §8) | 14 = 13 `address_largest_eth_sent` + 1 `literal_eth_received` | 60 − 46 = 14 |
| 6 | Số token mang symbol USDT | 1.208 (`linking-method.md` §4; `linking-labels.md` §7 ví dụ 2) | 1.200 (`tokens/*.parquet`) | `benchmark.md` §3 cũng ghi 1.200 |
| 7 | Lượt chuyển thuộc token có symbol trùng | 89% (`linking-method.md` §4) | 88,4% | |
| 8 | Số ví gọi token USDT giả | "0–2" (`linking-method.md` §4; khung Chương 3 mục 3.4.3) | Lớn nhất 53; 84/1.199 token có hơn 2 ví gọi | Chương 3 cần sửa khi viết văn xuôi |
| 9 | Đợt duyệt 4 | "12 sàn, cộng ví con của Coinbase/Bitget" (`benchmark.md` §7) | 16/26 thực thể có `kind = exchange` | Chương ghi "16 thực thể thuộc loại sàn giao dịch" |
| 10 | Symbol nhãn khớp `tokens` | 7.446/7.567 (`linking-method.md` §3) | 7.444/7.567 khi tính lại | Cùng 98,4%; chương chỉ ghi tỉ lệ và mẫu số |
| 11 | Ví dụ tên NIL | Bybit, OKX, Hyperliquid (`benchmark.md` §3, §4) | Các tên này không có trong câu NIL của dev/test; `okx` còn là thực thể `pending`, không phải `not_in_kb` | Chương bỏ tên ví dụ, chỉ ghi số câu theo hai lý do (16 và 8) |
| 12 | Số cách diễn đạt | "2–3 cách mỗi ngôn ngữ" (`benchmark.md` §3; khung 4.3.1) | 33 mẫu 2 cách, 7 mẫu 1 cách, không mẫu nào 3 cách (`benchmark_templates.py`) | Dùng số của mã nguồn |
| 13 | Hành vi của R1–R9 | "Chạy tự động ... gặp lỗi thì dừng" (`phase2-plan.md` §3; khung 4.4) | Chỉ R1–R3 làm dừng; R4, R8 loại câu; R5 liệt kê; R6 là quy tắc tải lên; R7 là bước S3; R9 là pytest (`train_build.py`) | Viết lại theo mã nguồn |
| 14 | Thành viên lớp được duyệt | "mọi thành viên của các lớp sẽ hỏi" (`proposed-method.md` §9 quyết định 6; `benchmark.md` §7) | Còn 34/23/9 ứng viên `pending` mang nhãn `bridge`/`dex`/`layer-2` | Chương ghi rõ thành viên lớp chỉ gồm thành viên đã duyệt |
| 15 | R6 | "Không gửi dev/test lên Kaggle" (khung) | Prompt dev đã được tải lên riêng cho ablation lượng tử hoá (`phase2-plan.md` §3 R6, §7 S7) | Chương nêu ngoại lệ này |
| 16 | Quy tắc (iii) nhãn kiểu contract | Một trong năm quy tắc nhận nhãn khi sinh bản nháp (`linking-method.md` §3) | Không áp trong `draft`; chỉ là cảnh báo của `check-entities` cho địa chỉ đã nạp (`check`, dòng 600–604); 8 dòng địa chỉ của thực thể chờ duyệt vẫn mang nhãn kiểu contract với `is_contract = false` | Sửa theo code (2026-11-13) |
| 17 | Bí danh token | Không nói ngưỡng | Chỉ token ≥ 100 ví gọi có bí danh trong file CSV (`min_token_callers`) | Sửa theo code |
| 18 | Sinh lại bản nháp | "Không ghi đè phần đã duyệt; dòng đã có chỉ làm mới cột bằng chứng" | Dòng `auto` được sinh lại toàn bộ và bị bỏ khi nguồn không còn sinh ra nó (`merge_sheet`) | Sửa theo code |
| 19 | Quy tắc nạp vào `link` | "Chỉ dòng auto/approved có thực thể đích đã duyệt" | Lớp và thực thể phải `approved`; bí danh token không cần thực thể (`usable`) | Sửa theo code; Chương 3 mục 3.3 cũng sửa câu tương ứng |
| 20 | Điều kiện chọn token | "Theo ERC-20; ưu tiên token có symbol trùng nhiều token hoặc tên trùng thực thể" (khung 4.3.1; `benchmark.md` §3) | Có decimals, không ERC-721, ≥ 1.000 ví gọi, không lượt chuyển > 38 chữ số; mỗi bí danh chỉ token được gọi nhiều nhất; một nửa số lần rút trong 30 token nhiều ví gọi nhất; không có ưu tiên theo symbol trùng. 41/147 cụm đề cập token của bộ đánh giá có `token_standard` NULL | Sửa theo code |
| 21 | Câu thay thế khi ưu tiên mềm và bỏ câu hoà | "Cùng mẫu, cùng cách diễn đạt và cùng ngôn ngữ" (`benchmark.md` §6 bước 5–6) | Cùng mẫu, biến thể và ngôn ngữ; cách diễn đạt rút lại (`make_record`) | Sửa theo code |
| 22 | Kiểm chứng câu hỏi | "Mọi đích tồn tại trong link"; "không chỉ gồm NULL hoặc 0"; mọi câu không đạt đều được rút lại | `check_record` không kiểm đích; điều kiện NULL/0 chỉ cho kết quả một giá trị; lỗi bước (i)–(ii) làm bộ sinh dừng | Sửa theo code |
| 23 | Số kiểm tra khi nạp | Năm (`README.md`) | Sáu, kể cả kiểm tra biểu thức nghĩa thuộc tính (`_usable_senses`) | Sửa theo code |
| 24 | Cột của `main` | "Giữ tên bảng, tên cột và giá trị như BigQuery"; mô tả của BigQuery cho 69 cột | 69/99 cột được lấy; `tokens` là `tokens_latest`; 3 mô tả cột và mọi mô tả bảng do dự án viết | Sửa theo code |
| 25 | Kiểm tra băm của kịch bản chạy test | "Đối chiếu lại các giá trị băm này" (dữ liệu, cấu hình, mã, KB) | Chỉ dữ liệu và cấu hình huấn luyện (`phase1_test.sh` dòng 66–81) | Sửa theo code |
| 26 | Bộ lọc L1 | Ba điều kiện | Bốn, thêm "không còn `{E}` chưa gán" (`l1_reason`) | Sửa theo code |

Hai câu trong docs không đưa vào chương vì không khớp dữ liệu: "Bybit không có nhãn nào"
(`linking-method.md` §3; `accounts.csv` có 76 dòng có `nameTag` bắt đầu bằng "Bybit") và "Uniswap
chỉ mang nhãn lớp `dex`" (các địa chỉ mang tên Uniswap còn nằm dưới slug `defi`,
`fei-protocol`, `factory-contract`, ...). Dòng "Thực thể theo tên ... chưa có bảng nhãn địa chỉ"
trong bảng câu hỏi không trả lời được của `data-scope.md` đã cũ (lược đồ `link` nay có nhãn), nên
không có trong Bảng 4.2.

`property_senses.csv` hiện hành có băm khác `benchmark/manifest.json`: file đổi ngày 2026-11-04 ở
các cột không nạp vào `link` (`proposed-method.md` §8). Số nghĩa (36) không đổi.

### Sửa theo code ngày 2026-11-13

Người dùng yêu cầu sửa luận văn theo mã nguồn ở mọi chỗ docs và code lệch nhau. Chương 4 được sửa
theo các dòng 16–26 của bảng "Chỗ lệch" trên (một lượt đối chiếu độc lập, mỗi điểm được kiểm lại với
mã nguồn trước khi sửa), cùng listing ở mục 4.3.1: thêm `showstringspaces=false, upquote=true` để
chuỗi `'2026-09-01 00:00:00'` không mất khoảng trắng. Chương 3 mục 3.1 đổi "chỉ chạm" thành "chỉ cần
lược đồ `main`" (B8 không chặn truy cập lược đồ khác) và mục 3.3 đổi quy tắc nạp cho khớp `usable`.
Các ghi chú khung chưa có văn xuôi cũng được sửa:

| Vị trí | Trước | Sau | Nguồn |
|---|---|---|---|
| Khung 1.1 | "63 địa chỉ contract", 17.112,6 ETH | "63 địa chỉ của Tornado.Cash", 17.112,6 ETH trên 3.378 giao dịch thành công | `entity_addresses.csv` (63 dòng, 12 có `is_contract = true`); tính lại 2026-11-13 trên `data/raw/2026-09/transactions/*.parquet` với phiên DuckDB `TimeZone = 'UTC'` (với múi giờ máy +07 ra 17.011,0, sai) |
| Khung 1.2 | "trùng hàng nghìn lần (1.208 token mang symbol USDT)" | "hơn một nghìn lần (1.200 token)" | Như 4.2.1 đoạn 4 |
| Khung 1.4 | 47.533 bí danh | 47.535 | `ethereum.report.json` → `link` (chỗ lệch #2 của Chương 4) |
| Khung 2.1 | `tokens` | `tokens` (lấy từ `tokens_latest`) | `bigquery_schema.SOURCE_TABLES` |
| Khung 5.5.1 | "nạp bộ điều hợp ở hệ số 0 cho kết quả giống hệt" | bộ điều hợp epoch 2, 177 câu (161 câu gọi mô hình) | Như Chương 3, 3.7 đoạn 4 |
| Khung 6.2 | "19.067 ví nạp tiền Bitget có nhãn"; "chạy trực tiếp trên BigQuery" | 19.027 ví "Bitget Dep"; chuyển SQL sang phương ngữ BigQuery | `accounts.csv` (chainId 1): 19.067 địa chỉ có `nameTag` bắt đầu "Bitget"; 19.029 chứa chuỗi "Dep" nhưng 2 trong số đó là "Bitget: Deployer 1" và "Bitget Wallet: Deployer", nên ví nạp tiền (tiền tố "Bitget Dep:") là 19.027 (sửa ngày 2026-11-14, `phan-tich/ch6_so_lieu.py`); SQL hiện theo phương ngữ DuckDB (chỗ lệch #16 của Chương 3) |
| Khung B.1 | "kiểm tra gói listings với chữ tiếng Việt" | ASCII; `showstringspaces=false` nếu dùng `language=SQL` | Lỗi listing của Chương 4 |


## Chương 5

Lập ngày 2026-11-14, theo bản Chương 5 dài 18 trang (trang 37–54; Chương 6 bắt đầu ở trang 55).
Vị trí "đoạn n" đếm các đoạn văn trong mục, không tính bảng, hình, công thức; "TQ" là hai đoạn
mở chương, "KC" là đoạn kết chương. Đường dẫn `data/...`, `models/...`, `scripts/...`, `src/...`
tính từ `eth-nl2sql/`.

Mọi số được tính lại bằng script trong `thesis-report/phan-tich/` (chỉ đọc `eth-nl2sql/`, chỉ ghi
vào `phan-tich/ket-qua/`):

- `chung.py`: đường dẫn, tên 41 lần chạy (`RUNS`), McNemar chính xác (`binom_two_sided`, cùng công
  thức với `scripts/phase2_test.sh` dòng 217–222), quan hệ gần/xa từ `data/train/manifest.json` →
  `leakage.near`.
- `ch5_so_lieu.py` → `ket-qua/ch5_so_lieu.json` (bản in: `ch5_so_lieu.txt`): mọi số không cần chạy
  SQL. Chạy: `python3 thesis-report/phan-tich/ch5_so_lieu.py` (đọc thêm `ket-qua/ch5_db.json` nếu
  có, cho McNemar của số đo phụ). Ký hiệu **S:khoá** dưới đây là khoá trong file JSON này;
  **S:review.khoá** là các số thêm sau lượt rà độc lập.
- `ch5_db.py` → `ket-qua/ch5_db.json`: đo phụ ở hai mẫu "lớn nhất", tự kiểm bộ chấm và biến đổi SQL
  chuẩn. Chạy trong `eth-nl2sql/` bằng
  `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python ../thesis-report/phan-tich/ch5_db.py`; DuckDB chỉ
  đọc (`access_mode` = `read_only`), `TimeZone` = `UTC` (script kiểm cả hai), 438 giây. Ký hiệu
  **D:khoá**.
- `ve_loss.py` sinh `Figure/loss.tex` từ `ket-qua/loss_curve.json`. Hình `fig:loss`
  (`Figure/loss.{tex,pdf}`) đã vẽ nhưng bị bỏ khỏi chương để giữ 18 trang; các số của nó vẫn nằm
  trong 5.5.1 đoạn 2. `Figure/near-far.{tex,pdf}` là Hình 5.1.

Mọi EX và số câu đúng của từng lần chạy khớp file tổng hợp: `test-phase1.summary.json`,
`test-phase2.summary.json` (cả `better`/`worse`/`p` của bốn cặp), `dev-phase2-{1.5b,3b}.summary.json`,
`dev-phase2-quant.summary.json` (cả bốn cặp `pairs`); đối chiếu ở **S:p2_test_summary_check** và
**S:quant.summary_pairs**. Không số chính nào lệch.

### TQ và 5.1 Thiết lập thực nghiệm

| Vị trí | Con số | Nguồn |
|---|---|---|
| 5.1 đoạn 1 | GTX 1650 4 GB; Q4_K_M chính thức, ghim revision và SHA-256; llama.cpp b12032 | Như Chương 3, mục 3.6 (`README.md` bảng GGUF; `phase1-freeze.json` → `runtime`, `models`) |
| 5.1 đoạn 1 | Huấn luyện trên một T4 | `models/lora/{1.5b,3b}-run/run.json` → `environment.gpus` (Tesla T4) |
| Bảng 5.1 | Các cấu hình và giai đoạn áp dụng | `test-phase1.summary.json` (7 khoá), `test-phase2.summary.json` (4 khoá), `dev-phase2-quant.summary.json` (4 lần chạy: gốc và có bộ điều hợp); `scripts/phase1_test.sh` dòng 174–183; lý do không chạy 3 cấu hình ở giai đoạn 2: `docs/phase2-plan.md` §5.5 |
| 5.1 đoạn 3 | Cấu hình bỏ khối gợi ý gửi cả câu NIL và không hỗ trợ cho mô hình | **S:p1_test.noev.test** `asked` 328 (cấu hình mặc định: 291); Chương 3 mục 3.5.3 (177 prompt trên dev) |
| 5.1 đoạn 4 | Dev chạy lại trước test giống hệt 177/177, hai lần; hệ số 0 giống hệt | **S:determinism** `recheck_S4_vs_frozen_all_replies`, `recheck_S8_vs_S6_all_replies`, `scale0_3b_vs_phase1`, `scale0_15b_vs_phase1` (đều [177, 177], so `decision` và mọi `reply`); `test-phase1.log`, `test-phase2.log` "dev check passed" |
| 5.1 đoạn 4 | Nhiệt độ 0, hạt giống 0 | `*.jsonl.meta.json` → `generation` |
| 5.1 đoạn 5 | S0 4/11 | `data/predictions/phase1-freeze.json` → `created` |
| 5.1 đoạn 5 | S1–S2 5/11; 30 mẫu; 1.968 câu | `data/train/manifest.json` → `created` 2026-11-05, `totals.kept`; Chương 4 mục 4.4 |
| 5.1 đoạn 5 | S3 5/11 22:42 | `data/train/freeze.json` → `created` 2026-11-05T22:42:25 (như Chương 4) |
| 5.1 đoạn 5 | S4 6/11 00:24–04:18, bảy cấu hình | `test-phase1.log` dòng đầu 00:24:27, dòng cuối 04:18:22; 7 khoá của `test-phase1.summary.json` |
| 5.1 đoạn 5 | S5–S6 7–8/11 | `run.json` → `started`/`finished` (UTC): 1.5B 2026-11-07T18:46Z–23:14Z, 3B 2026-11-08T02:22Z–10:09Z; chạy thử ngắn ngày 7/11: docs `phase2-plan.md` §7 (S5) |
| 5.1 đoạn 5 | S7 8/11 | `dev-phase2-quant.log` dòng đầu 2026-11-08 20:13:23 |
| 5.1 đoạn 5 | S8 22:13 ngày 8/11 – 00:07 ngày 9/11, bốn cấu hình | `test-phase2.log`: lần chạy thật bắt đầu 22:12:56 (dòng 22:12:45 là `--check`), kết thúc 00:07:12; 4 khoá của `test-phase2.summary.json` |

### 5.2 Các độ đo đánh giá

| Vị trí | Con số | Nguồn |
|---|---|---|
| 5.2 đoạn 1; Phương trình 5.1 | Định nghĩa EX; NIL/không hỗ trợ đúng khi quyết định khớp; từ chối câu trả lời được là sai | `src/eth_nl2sql/execution_evaluation.py`: `expected_decision`, `score` (dòng 120–141) |
| 5.2 đoạn 2 | Multiset; bỏ tên và thứ tự cột, đúng số cột; sai số tương đối 1e-6; nửa đêm = ngày | `execution_evaluation.py`: docstring, `REL_TOL = 1e-6`, `_cell`, `results_match` |
| 5.2 đoạn 2 | SQL chuẩn làm dự đoán: EX 1,000 trên hai tập | **D:self_check_dev** [177, 177], **D:self_check_test** [328, 328] (`run_questions` + `gold_as_predictions` của evaluate-sql) |
| 5.2 đoạn 2 | Bọc, đảo và đổi tên cột: đúng 161/161; đổi 1e18 → 1e17: sai 72/72 | **D:transform_dev** `reorder_rename` [161, 161], `divisor_1e17` [72, 72] |
| 5.2 đoạn 3 | Các loại lỗi | `sql_execution.py` (`no_sql`, `unknown_placeholder`, `parse`, `not_a_query`, `execution`, `timeout`); `execution_evaluation.score` (`wrong_result`, `extra_columns`, `abstained`, `wrong_decision`) |
| 5.2 đoạn 4 | Định nghĩa các độ đo liên kết | `src/eth_nl2sql/entity_linking_evaluation.py` → `_Counts.add` (khớp chặt theo vị trí, loại, đích; accuracy@1/recall@5 trên cụm dự đoán chồng nhiều nhất; lớp đúng cả `top_n`) |
| 5.2 đoạn 5; Phương trình 5.2 | McNemar chính xác hai phía | `chung.binom_two_sided`; trùng `phase2_test.sh` dòng 217–222, `phase2_quant.sh` dòng 193 |
| 5.2 đoạn 5 | Ngưỡng khoảng 9 câu | Như Chương 3, mục 3.7 (`kaggle/phase2-train/config.json` → `stop_rule`) |

### 5.3 Kết quả liên kết

| Vị trí | Con số | Nguồn |
|---|---|---|
| Bảng 5.2 | Toàn bộ cột tập phát triển | `data/linking/dev.report.json` (**S:linking.dev**) |
| Bảng 5.2 | P 0,974, R 0,990, F1 0,982; 311/306/303; acc@1 287/290; recall@5 289/290; NIL 16/16; lớp 42/42; nghĩa P 0,972, R 0,963, F1 0,967; thời gian 328/328; không hỗ trợ 328/328 | `data/linking/test.report.json`, `test.report.log` (**S:linking.test**) |
| 5.3 đoạn 2 | 8 cụm không khớp, 3 cụm chuẩn bị sót; 5 cụm "Rank" NIL ở 5 câu EN `class_top_contracts` (q00368, q00370, q00372, q00376, q00378), cả 5 trả lời được | **S:linking_errors.test** `false_positive_mentions`, `nil_rank_answerable`; 306 − 303 = 3 |
| 5.3 đoạn 2 | Ba cụm sai loại: Tether Gold (q00321), Morpho (q00385), Blur (q00402); là ba lỗi acc@1 | **S:linking_errors.test** `false_positive_mentions`; `test.report.json` → `entity_accuracy_at_1_by_type`: entity 101/102, token 85/87 |
| 5.3 đoạn 3 | 37/296 câu lệch nghĩa, chín mẫu | **S:linking_errors.test** `sense_mismatch_questions`, `sense_mismatch_by_template` |
| 5.3 đoạn 3 | (i) 13/13 `token_largest_transfer` thừa `transfer_count` ("Lượt chuyển", "transfer") | `sense_mismatch_detail`, `token_largest_transfer_extra`; trường `text` của nghĩa trong `data/linking/test.predictions.jsonl` |
| 5.3 đoạn 3 | (ii) thiếu `tx_count`: 5/14, 5/12, 4/12; các câu diễn đạt khác đọc đúng | `sense_mismatch_detail` (câu "How many reverted / blob / successful contract creation transactions") |
| 5.3 đoạn 3 | (iii) 5/13 `token_top_receivers` "… kèm lượng" thiếu `token_amount` | `sense_mismatch_detail` (q00315, q00317, q00319, q00321, q00325) |

### 5.4 Giai đoạn 1

| Vị trí | Con số | Nguồn |
|---|---|---|
| Bảng 5.3 | 129 (0,729); 146 (0,825); 146 (0,825); 127 (0,718); 138 (0,780); 150 (0,847); 157 (0,887); 159 (0,898) | **S:dev_steps**: `prompt-v1/…no-check.ex.json`, `prompt-v1/…placeholder-check.ex.json`, `before-hints/…q4_k_m.ex.json`, `rejected-direction-rule/…v2-long.ex.json`, `…v3-short.ex.json`, `hint-v1/…ex.json`, `before-tie-fix/…q4_k_m.ex.json`, `dev.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.ex.json` |
| Bảng 5.3 chú thích | Bước 1–6 trên bộ đánh giá cũ (4 câu hoà) | `.meta.json` → `started` (2026-11-01 đến 2026-11-03 19:57) trước lần sinh lại bộ đánh giá ngày 2026-11-03; thư mục `before-tie-fix/`; Chương 4 mục 4.3.3 |
| 5.4.1 đoạn 1 | Bước 2: 17 tốt lên, 0 xấu đi, p < 0,0001 | **S:dev_steps_mcnemar** `s2_vs_s1` (p = 1,5·10⁻⁵) |
| 5.4.1 đoạn 1 | Không tiền tố cố định: 6/161 câu trả lời đầu khác; có tiền tố: 161/161 giống | **S:determinism** `prompt_v1_first_attempt_same_nocheck_vs_check` [155, 161], `fixed_prefix_first_attempt_same_nocheck_vs_check` [161, 161] |
| 5.4.1 đoạn 2 | `entity_top_callers` 1 → 6 (dài), 4 (ngắn); thiếu ký hiệu giữ chỗ ở lần thử đầu 21 → 78 và 70; 10/29 (p = 0,0034); 9/17 (p = 0,169) | **S:dev_steps_templates**; **S:dev_steps** `first_missing_placeholder` (`.meta.json` → `summary.first_attempt.missing_placeholder`); **S:dev_steps_mcnemar** `rule_long_vs_s3`, `rule_short_vs_s3` |
| 5.4.1 đoạn 3 | Nguyên văn hai gợi ý | Như Chương 3, mục 3.5.2; gợi ý lần 1: docs `proposed-method.md` §8 (bảng các bước) |
| 5.4.1 đoạn 3 | `address_token_received` 3 → 6/13; `entity_top_callers` 1 → 2 → 11/14; `entity_distinct_callers` 13 → 11 (q00005, q00007 lọc `from_address`) | **S:dev_steps_templates**; SQL của q00005, q00007 trong `before-tie-fix/dev.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.jsonl` (kết thúc `AND from_address IN {E1}`) |
| 5.4.1 đoạn 3 | 10/6 (p = 0,454); 9/2 (p = 0,065) | **S:dev_steps_mcnemar** `s5_vs_s3`, `s6_vs_s5` |
| 5.4.1 đoạn 3 | Bước 7: thay 4 câu `entity_top_callers`; 173 câu còn lại không đổi | So câu trả lời đầu `before-tie-fix` với bản hiện hành: khác đúng ở q00031, q00034, q00036, q00037 (cả 4 thuộc `entity_top_callers`); Chương 4 mục 4.3.3 |
| Bảng 5.4 | EX test, EX câu trả lời được, hỏi lại / chạy được, giây mỗi câu, EX dev của 7 cấu hình | **S:p1_test** (`*.ex.json` → `overall`, `answerable`; `.meta.json` → `summary.repaired`, `repair_ran`, `seconds_per_question`: 4,67; 4,26; 9,66; 4,63; 6,01; 9,72; 3,36) |
| 5.4.2 đoạn 1 | 0,13; 1,5B 0,613 vs 0,599 | **S:dev_to_test_exact** (159/177 − 252/328 = 0,130) |
| 5.4.2 đoạn 1 | 3B so với 1,5B: 63/12, p < 0,0001; 1,5B 54 execution, 58 wrong_result; 3B 13, 51 | **S:ablation_test** `1.5b: 3b->1.5b`; **S:p1_test** → `kinds` |
| Bảng 5.5 | Số câu theo nhóm, ngôn ngữ, phân biệt được; gần/xa 157/63, 158/69, 117/52 | **S:p1_groups** (`*.ex.json` → `by_group`, `by_lang`, `discriminating`); **S:splits** |
| 5.4.2 đoạn 2 | 0,751 / 0,786; 0,533 / 0,698; 0,872; 0,543; nhóm B, C thấp do ba mẫu xa | 127/169, 125/159, 90/169, 111/159, 157/180, 63/116; **S:templates_test** (nhóm B: 3 + 7 + 13; nhóm C: 0 + 5 + 13 + 13) |
| 5.4.3 đoạn 1 | 34/0, p < 0,0001; dev 23/0; 42 câu thiếu ký hiệu giữ chỗ ở lần thử đầu, 41 viết địa chỉ, 37 là giá trị ví dụ của lược đồ | **S:ablation_test**, **S:ablation_dev** `check`; **S:missing_first_attempt** `t_p1_3b` (27 địa chỉ ví dụ trong lược đồ của prompt; 0 câu lọc theo `name`/`symbol`) |
| 5.4.3 đoạn 2 | 5 câu đúng, đều `blob_tx_count`; 0/247; 0/248 câu có đích có tên; nhóm F sai 43/48: 14 thiếu `receipt_status`, 9 thiếu chia 10¹⁸, 12 sai cột giá gas; 32 câu NIL/không hỗ trợ sai | **S:ablation_test** `noev`; **S:review.noev** (`F_correct_templates`, `named_answerable` [0, 248], `F_wrong_features`); **S:noev_test** |
| 5.4.3 đoạn 3 | 67 câu bỏ (37 lớp, 25 thực thể, 5 nhập nhằng); 180 vs 198 trên 261; 9/27, p = 0,0039; 23 parse; 3/34 hỏi lại chạy được; dev 112 vs 123 trên 137, p = 0,061 | **S:literal_test**, **S:literal_dev**, **S:p1_test.literal** |
| 5.4.3 đoạn 4 | 263; 20/9, p = 0,061; dev 11/10; 6/20 là `address_eth_received`; 9,7 vs 4,7 giây | **S:ablation_test**, **S:ablation_dev** `linked`; **S:linked_schema** `better_by_template`; **S:p1_test** |
| 5.4.3 đoạn 5 | 0,790; 0,021; 9/2, p = 0,065; 6/9 do hai lỗi (3 "Rank", 3 thiếu `tx_count`); 259 câu nghĩa khớp: 208 vs 209; 37 câu lệch: 12 vs 18 | **S:ablation_test** `oracle`; **S:oracle_gap**; **S:sense_split_test** |

### 5.5 Giai đoạn 2

| Vị trí | Con số | Nguồn |
|---|---|---|
| 5.5.1 đoạn 1 | 234 bước; 65,9 và 116,0 giây/bước; 4,46 và 7,79 giờ cả lần chạy; 4,35 và 7,65 giờ huấn luyện; cấp phát nhiều nhất 4,6 và 8,3 GB | **S:training** (`run.json` → `steps[].seconds`, `wall_seconds`, `train_result.train_runtime`, `steps[].max_allocated_gb` 4,576 / 8,251) |
| 5.5.1 đoạn 1 | Chạy thử ngắn trước khi huấn luyện đầy đủ | `models/lora/1.5b-pilot-run/`, `1.5b-speed-run/`, `3b-speed-run/`; docs `phase2-plan.md` §7 (S5, S6) |
| 5.5.1 đoạn 2 | Khoảng 0,25 ở các bước đầu; < 0,01 ở bước 17; < 0,001 ở bước 24; từ bước 100 trong [10⁻⁵, 10⁻⁴]; tập theo dõi 0,26 / 0,28 → 3,9·10⁻⁵ / 6,5·10⁻⁵ → 2,6·10⁻⁵ / 5,9·10⁻⁵; không dừng sớm | **S:training** `train_first`, `first_step_below`, `loss_from_step100_min_max`, `eval_before`, `eval`, `stopped_early` = null (`run.json` → `log_history`) |
| Bảng 5.6 | EX, gần/xa, Việt/Anh, thiếu ký hiệu giữ chỗ, hỏi lại | **S:p2_dev_rows** (`first_attempt.missing_placeholder`; không có khoá là 0), **S:splits** `d_*` |
| 5.5.1 đoạn 3 | 64/0; 18/4 (p = 0,0043); 4/1 (p = 0,375); e1 và e2 khác SQL ở 1/177 (3B) | **S:p2_dev_mcnemar**; **S:p2_dev_e1_e2_sql_differs** (3B: q00053) |
| 5.5.1 đoạn 4 | Mẫu gần 123/123; 0 lần thử đầu thiếu ký hiệu giữ chỗ; 3B mẫu xa 37 → 34 (q00029, q00031, q00037, q00041, nhóm theo `to_address`); 19/19 câu giữ riêng | **S:splits** `d_*`; **S:p2_dev_rows**; **S:p2_dev_wrong**; SQL trong `dev.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.3b-e2.jsonl` |
| Bảng 5.7 | Bốn cấu hình, tốt lên/xấu đi, p, gần/xa | **S:p2_test_mcnemar**, **S:splits**; khớp `test-phase2.summary.json` |
| 5.5.2 đoạn 1 | 27/12, p = 0,024; với số đo phụ 27/14, p = 0,060 | **S:p2_test_mcnemar** `3b: p1->p2`; **S:review.side_measure_mcnemar** `3b p1->p2` |
| 5.5.2 đoạn 1 | 2/0 (p = 0,5); 25/12 (p = 0,047), mẫu gần 14/1, mẫu xa 11/11 | **S:p2_test_mcnemar** `p2: 1.5b->3b`, `3b p1 -> 1.5b p2`; **S:review.3b_p1_vs_1.5b_p2_near_far** |
| 5.5.2 đoạn 2 | SQL giống hệt 328/328; 34 hỏi lại (21 execution, 13 unknown_placeholder), 34 lặp SQL cũ; giai đoạn 1: 63 hỏi lại, 43 chạy được; 0,021 → 0,009, 3/0, p = 0,25; 37 câu lệch nghĩa 12 → 15 (3/0, p = 0,25) | **S:p2_default_vs_nocheck_same_sql**; **S:repairs**; **S:p2_test_mcnemar** `p2: default->oracle`; **S:review.sense_differ_mcnemar** |
| Hình 5.1 | 157/180, 63/116, 172/180, 63/116; 117/180, 52/116, 170/180, 63/116 | **S:splits** (`Figure/near-far.tex` ghi lại các số này) |
| 5.5.3 đoạn 1 | 16/1, p = 0,0003; 11/11, p = 1; 0,956 so với 1,000 trên mẫu gần của dev; 1,5B mẫu xa 11/0, p = 0,001 | **S:p2_test_mcnemar** `p2 near`, `p2 far`; **S:splits** `d_p2_3b_e2.near` [123, 123]; **S:review.1.5b_p1_p2_near_far** |
| Bảng 5.8 | Số câu đúng từng mẫu xa | **S:templates_test** |
| 5.5.3 đoạn 2 | Khung ghép được: AVG 328 câu trả lời, nhóm theo ngày 402, cả hai 0; `transaction_type = 3` và `to_address IS NULL` 0 câu; +11 câu (8 + 3) | **S:train_frames**; **S:templates_test** |
| Hình 5.2 | SQL nguyên văn q00314, q00277, q00368 | `test.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.3b-e2.jsonl` (q00314 `sql`; q00277 `attempts[0..1].sql` và `error`), `test.prompts.qwen2.5-coder-3b-instruct-q4_k_m.3b-e2.jsonl` (q00368); dòng khối gợi ý của q00314 trong `data/prompts/test.predictions.prompts.jsonl` |
| 5.5.3 đoạn 3 | 12/13 chép `{E}` (unknown_placeholder); 0 prompt huấn luyện có `{E}` chưa gắn, do bộ lọc L1 điều kiện (iii) | **S:far_sql.p2_3b.token_top_receivers**; **S:train_frames** `prompts_with_bare_E`; **S:test_bare_E_prompts**; Chương 4 mục 4.4.2 |
| 5.5.3 đoạn 4 | 8/13 đúng khung nhưng `transaction_hash`; hỏi lại lặp; 0 câu trả lời huấn luyện có `hash`/`transaction_hash`/`LIMIT 1`; 1,5B gốc viết `transaction_hash` ở 5/13 | **S:far_sql.p2_3b.address_largest_eth_sent** `limit1_frame_txhash`; **S:repairs**; **S:train_frames**; **S:review.base_15b_transaction_hash** |
| 5.5.3 đoạn 4 | Liên kết chuẩn: 7/7 câu EN `class_top_contracts` nhóm theo `token_address` trên `token_transfers`; khung top-k 60 câu `entity_top_tokens_received`, một trong hai khung top-k (60 và 56) | **S:far_sql.p2_oracle.class_top_contracts**; kiểm từng câu q00368–q00380; **S:train_frames** `topk_templates` |
| 5.5.3 đoạn 4 | 13/13 `SUM`, 6 câu nhóm theo `token_address` + `LIMIT 1` | **S:far_sql.p2_3b.token_largest_transfer** |
| 5.5.3 đoạn 5 | 3B ở mẫu xa 11/11; 1,5B mẫu xa +11 nhờ năm mẫu đầu | **S:p2_test_mcnemar** `p2 far`; **S:templates_test** (1,5B: 2 → 12, 13 → 14) |
| 5.5.3 đoạn 6 | Mẫu gần, giữ riêng 20 → 25/27 (5/0); không giữ riêng 125 → 135/141 (11/1) | **S:splits** `near_held_out`, `near_not_held_out`; **S:review.held_out_near_mcnemar**; phân loại `held_out_label` (như `train_exposure`) tái lập 37/227/64 và 19/126/32 (**S:exposure_counts**) |

### 5.6 Lượng tử hoá

| Vị trí | Con số | Nguồn |
|---|---|---|
| 5.6 đoạn 1 | 161 prompt; một lần thử; Q4_K_M gốc 0,768 vs mặc định 0,898; tái lập 177/177 | `dev-phase2-quant.summary.json` → `conditions`; **S:determinism** `quant_q4base_first_vs_p1_nocheck_first`, `quant_q4lora_vs_S6` |
| Bảng 5.9 | 136/94, 89/31 và 48/30, 36/72, 173/168, 123/34 và 123/29, 0/0 | **S:quant** `counts`, `missing_placeholder` (SQL thiếu ít nhất một ký hiệu giữ chỗ của bản ghi, kể cả câu lỗi); **S:splits** `q_*` |
| 5.6 đoạn 2 | 2/44, p < 0,0001; SQL giống 62/161; 0/5, p = 0,0625; SQL giống 155/161; 72 vs 36, phần lớn viết địa chỉ (61 vs 28); 36/44 câu sai thêm thuộc kiểu này | **S:quant** (khớp `pairs`), `literal_instead_of_placeholder`, `f16_base_extra_wrong_missing_placeholder` [36, 44] |
| 5.6 đoạn 2 | 5 câu đều `entity_top_callers`, nhóm theo `to_address` (1 VI, 4 EN); 5/14 ở fp16, 10/14 ở Q4_K_M | **S:quant** `fp16_lora_extra_wrong`; **S:review.entity_top_callers_dev** |
| 5.6 đoạn 3 | Giả thuyết chưa kiểm chứng | Docs `phase2-plan.md` §5.4 ("Giả thuyết, chưa kiểm") |

### 5.7 Phân tích lỗi và thảo luận

| Vị trí | Con số | Nguồn |
|---|---|---|
| 5.7.1 đoạn 1 | `daily_avg_gas_price` 4/12, 7/8 nhóm theo ngày mà không chọn cột ngày | **S:review.p1_far_causes** `daily_group_by_day_without_day_column` 7, `daily_no_group_by` 1 |
| 5.7.1 đoạn 1 | `token_top_receivers` 5/13: 5 câu VI không chia 10^decimals (đúng 5 câu thiếu `token_amount`), 3 câu EN đặt `{E1}` vào `to_address` | **S:review.p1_far_causes** `ttr_vi_no_decimals_division`, `ttr_en_E1_as_to_address` |
| 5.7.1 đoạn 1 | `class_top_contracts` 3/14: 5 từ chối, 6 nối bảng `contracts` | **S:review.p1_far_causes** `ctc_abstained`, `ctc_join_contracts` |
| 5.7.1 đoạn 1 | `token_largest_transfer` 0/13 ở mọi cấu hình; giai đoạn 1: 8/13 `SUM`, 5 lỗi `sum(VARCHAR)`, 2 câu EN `MAX` có đúng số lượng | **S:templates_test**; **S:far_sql.p1_3b.token_largest_transfer** (`sum` 8, `sum_varchar_error` 5, `max` 2); **D:largest_side_measure.runs.p1_3b** (q00333, q00335) |
| 5.7.1 đoạn 2 | 13 trong 23 câu sai ở mẫu gần; `address_eth_received` 7/13, 6 câu `contracts … name`, hỏi lại lặp; lược đồ rút gọn chỉ có `transactions`; giai đoạn 2 13/13 | **S:near_wrong** `p1_3b`; **S:linked_schema** `contracts_name_default`, `contracts_name_repeat`; trường `tables` của `data/prompts/test.predictions.prompts.linked-schema.jsonl`; **S:templates_test**; tên ví dụ của cả 13 câu: **S:review.address_eth_received_names** (đều có dạng "X: Y", 7 câu đúng) |
| Hình 5.3 | SQL nguyên văn q00248, q00411 | `test.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.jsonl` |
| 5.7.1 đoạn 2 | `ambiguous_users` 8/15, 7 câu `from_address IN {E1}`; giai đoạn 2 9/15, 5 câu `token_address` trên `transactions` | **S:ambiguous_users**, **S:templates_test** |
| 5.7.2 đoạn 1 | 16/26 hỏi giao dịch nào, 10 chỉ hỏi số lượng | **D:largest_side_measure** `amount_only` (q00275, q00281, q00283, q00326, q00328, q00332, q00333, q00334, q00335, q00338; quy tắc: bắt đầu "What was the largest" hoặc có "bao nhiêu lượng") |
| 5.7.2 đoạn 1 | 3B: 5 câu → 0,784; 3 câu → 0,823; 1,5B 0,628 và 0,823; liên kết chuẩn 0,802 và 0,832 | **D:largest_side_measure.runs** (`side_ex`: 257, 270, 206, 270, 263, 273 trên 328) |
| 5.7.2 đoạn 1 | Với số đo phụ: 3B 27/14, p = 0,060; 1,5B 64/0; 1,5B có bộ điều hợp so với 3B giai đoạn 1 25/12, p = 0,047 | **S:review.side_measure_mcnemar** |
| 5.7.3 đoạn 1 | Bước 4 đổi 39 câu; thiếu ký hiệu giữ chỗ 21 → 78; bước 6 đổi 11 câu | **S:dev_steps_mcnemar** (10 + 29; 9 + 2); **S:dev_steps** |
| 5.7.3 đoạn 2 | Prompt khác ở 28/161 câu, chỉ ở đoạn trích cụm từ hay thứ tự dòng nghĩa; 9 câu đổi (3/6), ròng 3 | **S:prompt_sensitivity_dev** `diff_kinds`: 21 câu chỉ khác chữ trong ngoặc kép, 7 câu đảo thứ tự hai dòng nghĩa (q00058, q00059, q00065, q00114, q00117, q00120, q00122), tin nhắn hệ thống và lược đồ giống hệt ở cả 28; **S:ablation_dev** `oracle` |
| 5.7.3 đoạn 2 | 7/9 câu có prompt giống hệt; 24/133 câu trả lời đầu khác; liên kết chuẩn chạy ngay sau chép địa chỉ, 4.155 vs 4.195 token; test 201/201 | **S:cross_run**; **S:run_order** (`dev_3b`: literal 00:01:46 với 4.155, oracle 00:21:10 với 4.195; `test_3b`: no-check rồi oracle, cùng 4.193); `test.*3b-e2*.meta.json` → `started` |
| 5.7.4 đoạn 1 | 0,130; 0,163; 0,153; mẫu gần 0,862 / 0,872 và 1,000 / 0,956; mẫu xa 0,974 / 0,543 và 0,895 / 0,543; 0,599 / 0,613 | **S:dev_to_test_exact** (170/177 − 265/328 = 0,1525); **S:review.dev_test_near_far** |
| 5.7.5 đoạn 2 | 40 mẫu; 169 thực thể | Chương 4 (Bảng 4.4, mục 4.3.1) |
| KC | Các số tóm tắt | Như các dòng trên |

### Chỗ lệch giữa ghi chú khung, docs, memory và file kết quả (Chương 5)

| # | Nội dung | Khung / docs / memory | File kết quả, tính lại | Cách trình bày |
|---|---|---|---|---|
| 1 | F1 nghĩa thuộc tính trên tập phát triển | 0,998 (khung 5.3; `proposed-method.md` §8) | 1,000 (432/432/432, `dev.report.json` ngày 2026-11-03) | Bảng 5.2 ghi 1,000. Các số "ban đầu" (0,944; 0,942; 0,965) không có file nên không đưa vào |
| 2 | Nguồn của ngưỡng ±9 câu | "Prompt oracle và prompt của bộ linking chỉ khác ở đoạn trích cụm property, vậy mà 9 câu đổi kết quả" (khung 5.7 (iii); `proposed-method.md` §8). Chương 3 mục 3.7: "mức dao động do cách viết prompt"; Chương 3 mục 3.6: "Mỗi câu bắt đầu từ cùng một trạng thái" | 7/9 câu có prompt giống hệt; 24/133 câu prompt giống hệt có câu trả lời đầu khác; lần chạy oracle dev đi ngay sau lần chạy literal (tiền tố 4.155) trong cùng phiên máy chủ; trên test (cùng kịch bản, cùng tiền tố) 201/201 giống hệt. Ngưỡng đếm số câu đổi (9) nhưng được áp cho chênh lệch ròng (ròng chỉ 3) | 5.7.3 viết theo dữ liệu, nguyên nhân ghi là giả thuyết. **Còn mở: câu "do cách viết prompt" ở Chương 3 mục 3.7, và câu về trạng thái ban đầu ở mục 3.6 (đúng trong một lần chạy, chưa đúng giữa các lần chạy). Người dùng chọn (2026-11-14) sửa ở bước rà soát cuối** |
| 3 | Lỗi fp16 gốc | "fp16 viết địa chỉ cụ thể thay cho placeholder ở 72/161 câu, Q4_K_M ở 36" (khung 5.6; `phase2-plan.md` §5.4) | 72/36 là số câu SQL thiếu ký hiệu giữ chỗ (kể cả câu lỗi); trong đó 61/28 câu có hằng địa chỉ. Định nghĩa này khác cột "thiếu ký hiệu giữ chỗ" của Bảng 5.6 (lần thử đầu chạy được) | 5.6 viết "không dùng ký hiệu giữ chỗ … phần lớn bằng cách viết một địa chỉ"; chú thích Bảng 5.9 định nghĩa phép đếm |
| 4 | Câu thiếu ký hiệu giữ chỗ ở giai đoạn 1 | "Địa chỉ USDT lấy từ ví dụ giá trị của `token_address`, hoặc địa chỉ bịa, hoặc lọc theo `name`/`symbol`" (`proposed-method.md` §8, dev) | Test, lần thử đầu: 41/42 viết địa chỉ, 37 là giá trị ví dụ của lược đồ, 0 lọc theo tên | 5.4.3 đoạn 1 dùng số của test |
| 5 | Mẫu xa "đủ kỹ năng thành phần" | `phase2-plan.md` §5.5: `contract_creation_count` cần điều kiện train không có; §5.8: năm mẫu đúng hết vì có đủ kỹ năng | 0/1.968 câu trả lời huấn luyện có `to_address IS NULL` hay `transaction_type = 3`; AVG và nhóm theo ngày có riêng nhưng không cùng câu | 5.5.3 đoạn 2: khung ghép được từ thành phần đã có, điều kiện chép từ khối gợi ý |
| 6 | "Ở mẫu xa, tinh chỉnh đổi kỹ năng chứ không thêm kỹ năng" | Khung 5.5.3; `phase2-plan.md` §5.8 | Đúng với 3B (11/11, p = 1), không đúng với 1,5B (11/0, p = 0,001); `transaction_hash` không có trong câu trả lời huấn luyện, 1,5B gốc cũng viết nó ở 5/13 câu | 5.5.3 đoạn 5 giới hạn nhận định ở 3B; bỏ ý "tên cột của dữ liệu huấn luyện" |
| 7 | Mức tăng của 3B có ý nghĩa | Khung 5.5.2: 27/12, p = 0,024; docs: số đo phụ "kết luận không đổi" | Với số đo phụ: 27/14, p = 0,060 | 5.5.2, 5.7.2 và KC nêu rõ mức ý nghĩa không vững |
| 8 | "1,5B + LoRA vượt 3B ở giai đoạn 1" | Khung 5.5.2 (p = 0,047) | p sát ngưỡng; phần hơn nằm hết ở mẫu gần (14/1), mẫu xa 11/11 | 5.5.2 và KC viết hạn chế |
| 9 | Bỏ khối gợi ý | Khung 5.4.3: "0,015, vì model không biết địa chỉ nào ứng với tên nào" | Nhóm F (không tên) cũng sai 43/48: thiếu điều kiện thành công ngầm, hệ số chia, cột giá gas; 5 câu đúng đều `blob_tx_count` | 5.4.3 đoạn 2 nêu cả hai nguyên nhân |
| 10 | Dev → test | Khung 5.7 (iv): "phần giảm nằm ở mẫu xa"; docs: 1,5B + LoRA giảm 0,152 | Giai đoạn 2 có cả phần giảm ở mẫu gần (1,000 → 0,956); 170/177 − 265/328 = 0,1525 → 0,153 | 5.7.4 viết "phần lớn", ghi 0,153 |
| 11 | Lượng tử hoá | Khung 5.6: kết luận về bộ điều hợp; docs: "lỗi do adapter đưa vào có thật ở fp16, Q4_K_M chỉ che bớt" | fp16 gốc chỉ đúng 6/14 câu `entity_top_callers`, fp16 + LoRA 5/14, Q4 gốc (một lần thử) 7/14, Q4 + LoRA 10/14; 0/5, p = 0,0625; runtime và phần cứng cũng khác | Bỏ câu "che bớt"; nêu yếu tố nhiễu runtime |
| 12 | Bước 4 (quy tắc from/to), chép địa chỉ | Docs không có p | 10/29, p = 0,0034; 9/17, p = 0,169; chép địa chỉ test 9/27, p = 0,0039, dev 9/20, p = 0,061 | Thêm p |
| 13 | Thời gian huấn luyện | "4,46 giờ", "7,79 giờ" (khung 5.5.1) | Cả lần chạy Kaggle (`wall_seconds`); phần huấn luyện 4,35 và 7,65 giờ | Ghi cả hai |
| 14 | p của fp16 + LoRA | 0,063 (docs) | 0,0625 = 1/16 | Ghi 0,0625 |
| 15 | Phần cứng | "RAM 7 GB (WSL)" (khung 5.1) | Không có file đo; WSL có 7 GB khi chạy S4 và 11 GB từ 2026-11-07 (memory `phase1-local-runtime`) | Bỏ số RAM |
| 16 | Trình tự S0–S9 | Khung 5.1 dự kiến hình `fig:timeline` | Brief cho phép bảng hoặc đoạn văn | 5.1 đoạn 5 (bảng đã soạn bị đổi thành đoạn văn để giữ 18 trang) |

### Rà soát độc lập (2026-11-14)

Một subagent đọc chương, `nguon-so-lieu.md`, các script và file kết quả, không nhận nhận xét của
người viết. Nó tính lại EX của 26 lần chạy, khoảng 25 cặp McNemar, mọi số theo mẫu, theo phần,
liên kết, các listing SQL và các mốc thời gian, và thấy khớp. Nó nêu 14 điểm; mỗi điểm được kiểm
lại bằng dữ liệu trước khi sửa:

| # | Điểm | Kiểm lại | Xử lý |
|---|---|---|---|
| 1 | Số đo phụ làm mức tăng 3B mất ý nghĩa (27/14, p = 0,060) | Đúng (**S:review.side_measure_mcnemar**) | Sửa 5.5.2, 5.7.2, KC |
| 2 | 5.7.1 gọi sai "ba mẫu yếu nhất" | Đúng: các mẫu yếu nhất là mẫu xa | Viết lại 5.7.1 đoạn 1 với nguyên nhân từ SQL (**S:review.p1_far_causes**); sửa câu dẫn ở 5.4.2 |
| 3 | "Đổi kỹ năng" chỉ đúng với 3B; cơ chế "tên cột của train" không có cơ sở | Đúng (1,5B mẫu xa 11/0; 1,5B gốc viết `transaction_hash` 5/13) | Giới hạn nhận định ở 3B, bỏ ý tên cột |
| 4 | Bỏ khối gợi ý: nhóm F cũng sai; cấu hình khác hai thành phần | Đúng (43/48; 0/248) | Sửa 5.4.3 đoạn 2 và 5.1 đoạn 3 |
| 5 | 1,5B "vượt" 3B với p = 0,047 | Đúng (gần 14/1, xa 11/11) | Viết hạn chế ở 5.5.2 và KC |
| 6 | Hai định nghĩa "thiếu ký hiệu giữ chỗ" (Bảng 5.6, 5.9) | Đúng (26 vs 36 trên cùng câu trả lời) | Định nghĩa trong chú thích Bảng 5.9 |
| 7 | "Phần giảm nằm hết ở mẫu xa" quá mạnh | Đúng (mẫu gần giai đoạn 2: 1,000 → 0,956) | Viết lại 5.7.4 với tỉ lệ từng phần |
| 8 | 0,152 phải là 0,153 | Đúng (0,1525) | Sửa |
| 9 | Lượng tử hoá: kết luận từ kết quả không có ý nghĩa; nhiễu runtime | Đúng; thêm: fp16 gốc 6/14 ở `entity_top_callers` | Bỏ câu "che bớt"; nêu nhiễu runtime ở 5.6 đoạn 1, 3; Bảng 5.1 thêm giai đoạn 1 |
| 10 | Mâu thuẫn với Chương 3 về dao động và tính tất định; ngưỡng đếm câu đổi nhưng áp cho chênh lệch ròng | Đúng | 5.4.1 đoạn 1 viết "lặp lại được"; 5.7.3 nêu ngưỡng là thận trọng; Chương 3 để bước rà soát cuối (chỗ lệch #2) |
| 11 | Bốn khẳng định nhân quả | Đúng (13 câu `address_eth_received` đều có tên "X: Y", 7 câu đúng; L1 (iii) loại `{E}` chưa gắn) | Viết lại thành giải thích có điều kiện; thêm p (3/0, p = 0,25) |
| 12 | "Thông báo lỗi của DuckDB" sai cho 13 câu; "tác dụng rõ nhất"; "mọi so sánh đều kèm McNemar" | Đúng | Sửa ba câu; thêm p cho thực thể giữ riêng và nghĩa lệch |
| 13 | "1.968 ví dụ huấn luyện" lệch thuật ngữ Chương 3; "Câu NIL" | Đúng | "1.968 câu trả lời của dữ liệu huấn luyện"; "Cụm NIL được nhận ra" |
| 14 | Bố cục: tên định danh bị ngắt trong bảng, bảng nổi trên tiêu đề mục, khoảng trống, đoạn dài, từ ngữ | Đúng một phần | Bỏ tên định danh khỏi Bảng 5.3; hai bảng đặt `[!hb]`; tách ba đoạn dài; bỏ "học thuộc". Ngắt tên định danh trong văn xuôi giữ như quy ước của Chương 3, 4 (`\nolinkurl`); bỏ hình `fig:loss` và bảng trình tự để giữ 18 trang |

Ghi chú: câu tiếng Việt trích trong 5.7.1 và câu tiếng Anh trích trong 5.3, 5.7.2 lấy nguyên văn
từ `data/benchmark/test.jsonl`. Mọi listing SQL chỉ chứa ký tự ASCII.

## Chương 2

Lập ngày 2026-11-14, theo bản Chương 2 dài 7 trang (trang 3–9, giới hạn 10). Số tính lại bằng
`phan-tich/ch2_so_lieu.py` (chạy bằng `.venv/bin/python` của `eth-nl2sql`, chỉ đọc) →
`ket-qua/ch2_so_lieu.json` (ký hiệu **C2:khoá**). Số trích từ bài báo chỉ dùng số đã đối chiếu
trong `tltk-kiem-chung.md`, mục "Số liệu đã sửa" (ký hiệu **TLTK**).

| Vị trí | Con số | Nguồn |
|---|---|---|
| 2.1 đoạn 1 | Địa chỉ 20 byte, `0x` + 40 chữ số hệ mười sáu; 1 ETH = 10¹⁸ wei; giao dịch tạo contract có người nhận để trống | Yellow paper (`wood2025yellowpaper`); 40 chữ số như `ADDRESS_RE` của `entity_linking.py` (Chương 3, mục 3.4.2) |
| 2.1 đoạn 2 | uint256 dài tới 78 chữ số | **C2:uint256_max_digits** = len(str(2²⁵⁶ − 1)) = 78 |
| 2.1 đoạn 2 | `decimals`, `name`, `symbol` là trường tuỳ chọn; sự kiện Transfer | EIP-20 (`vogelsteller2015erc20`) |
| 2.1 đoạn 2 | 1.200 token mang symbol USDT | Như Chương 4, mục 4.2.1 |
| 2.1 đoạn 3 | 11 bảng (quan sát của đồ án); 6 bảng dùng | Như Chương 4, mục 4.1 (`docs/data-scope.md`; `ethereum.report.json` → `tables`, **C2:tables**) |
| Hình 2.1 | Cột của sáu bảng | **C2:parquet_columns** (69 cột; hình chỉ ghi một phần) |
| Hình 2.1; 2.1 đoạn 4 | Ba quan hệ được kiểm khi nạp, 0 dòng treo | `build_duckdb.py`: `FOREIGN_KEYS` (dòng 57–60) và phép kiểm `token_transfers.transaction_hash -> transactions.hash` (dòng 214–226); `ethereum.report.json` → `foreign_key_violations` (**C2:foreign_key_violations**: 0, 0, 0) |
| 2.2 đoạn 1 | Spider 2.0 Lite: 27/547 bài crypto, tự đếm ngày 2026-11-01 | `docs/research-schema-entity-linking.md` §4.1 (đếm theo trường `db` của `spider2-lite.jsonl`, nhánh `main` của xlang-ai/Spider2: CRYPTO 20, ETHEREUM_BLOCKCHAIN 3, GOOG_BLOCKCHAIN 4); **TLTK** (ghi rõ là số tự đếm) |
| 2.3.2 đoạn 2 | ft:GPT-4o giảm 4,77 và 11,57 trên 10% BIRD dev | **TLTK** (arXiv 2408.07702v2, §4.2, Bảng 2: TCSL ↓4,77, SCSL ↓11,57) |
| 2.3.2 đoạn 2 | +3,00 đến +5,77, bốn LLM | **TLTK** (Nahid và cộng sự, Bảng 2) |
| 2.3.2 đoạn 2 | Qwen2.5-Coder-1.5B 11,21 → 36,90, câu hỏi do GPT-4o làm giàu | **TLTK** (arXiv 2409.16751v2, Bảng 8) |
| 2.3.3 | OmniSQL-7B 63,9; SLM-SQL 1,5B 67,08 với 64 mẫu | **TLTK** (PVLDB 18(11) Bảng 4; ACL 2025.findings-ijcnlp.92 Bảng 2, §4.3) |
| 2.5 đoạn 1 | Trọng số fp16 của 3B khoảng 6,2 GB | **C2:3b_fp16_GB** = (3.115.872.256 − 29.933.568) × 2 byte = 6,17·10⁹ byte (`models/lora/3b-run/run.json` → `parameters`) |
| 2.5 đoạn 1 | File Q4_K_M 2,10 và 1,12 GB | `README.md` (bảng file GGUF); **C2:gguf_file_bytes** 2.104.932.800 và 1.117.320.768 byte |
| 2.5 đoạn 1 | Khoảng 5,5 và 5,8 bit mỗi tham số; file 3B nhỏ hơn khoảng 2,9 lần so với 16 bit | **C2:3b_q4km_bits_per_param** 5,46, **C2:1.5b_q4km_bits_per_param** 5,79 (kích thước file × 8 / số tham số gốc, tính cả siêu dữ liệu); **C2:3b_fp16_over_q4km** 2,93; số tham số gốc = `total − trainable` trong `models/lora/{3b,1.5b}-run/run.json` (3.085.938.688 và 1.543.714.304) |
| 2.5 đoạn 2 | Cấu hình LoRA của OmniSQL: hạng 256 trên q, k, v | `tltk-kiem-chung.md`, mục "Các ý agent ghi là không phải lỗi" (OmniSQL) |
| 2.5 đoạn 2; Phương trình 2.1 | $W' = W + (\alpha/r)BA$; A khởi tạo ngẫu nhiên, B bằng 0; $r(d+k)$ tham số | Bài LoRA (`hu2022lora`), §4.1 |
| 2.5 đoạn 2 | OmniSQL-7B LoRA 61,5 so với 63,9; nhận xét của tác giả | **TLTK** (PVLDB 18(11) Bảng 4 và đoạn phân tích) |
| 2.6 đoạn 1 | Tìm kiếm ngày 31/10/2026 với bốn từ khoá; 27 bài crypto cho sẵn địa chỉ | `docs/research-schema-entity-linking.md` §4.1 (ví dụ `sf_bq083`, `sf_bq342`; chỉ `sf_bq187` gọi token bằng symbol), §4.3 |
| Bảng 2.1 | So sánh các hướng | Tổng hợp từ 2.3–2.5 và `research-schema-entity-linking.md` §5 (bảng so sánh tổng hợp) |

### Chỗ lệch (Chương 2)

| # | Nội dung | Ghi chú khung / docs | Cách trình bày |
|---|---|---|---|
| 1 | Lọc lược đồ có hại cho mô hình mạnh | Docs §0: "mọi cách lọc schema đều làm giảm EX của ft:GPT-4o (−4,77 đến −11,57)" | `tltk-kiem-chung.md` chỉ đối chiếu hai dòng (TCSL, SCSL), nên chương viết "hai cách lọc làm ft:GPT-4o giảm 4,77 và 11,57" |
| 2 | Số liệu trong bản khảo sát chưa đối chiếu | Docs có nhiều số (CHESS −4,76, CHASE-SQL −2,92, CodeS −1,83 đến −3,19, BIRD test của các hệ thống, XiYanSQL-QwenCoder-3B 55,08, ...) | Không đưa vào chương vì chưa đối chiếu với bài gốc (quy ước Trích dẫn) |
| 3 | Khung 2.1: "Hình fig:eth-schema: quan hệ qua `block_number`, `transaction_hash`, `token_address`" | — | Hình ghi ba quan hệ được kiểm (nét liền) theo `build_duckdb.py`, và phép nối theo địa chỉ (nét đứt) là quan hệ không được kiểm |
| 4 | Thứ tự thuật ngữ | Chương 3–4 đã đặt tiếng Anh trong ngoặc ở lần đầu | Chương 2 đặt lại tiếng Anh ở lần đầu theo thứ tự đọc (schema, benchmark, evidence, schema linking, value linking, entity linking, mention, alias, prior, candidate, fine-tune, quantization, adapter); chỗ trùng ở Chương 3–4 để bước rà soát cuối gỡ |

### Rà soát độc lập (Chương 2, 2026-11-14)

Một subagent đọc Chương 2, PDF, `tltk-kiem-chung.md`, các script, không nhận nhận xét của người
viết. Nó nêu 15 điểm; mỗi điểm được kiểm lại trước khi sửa:

| # | Điểm | Kiểm lại | Xử lý |
|---|---|---|---|
| 1 | "Đồ án tách việc tìm giá trị khỏi việc chọn bảng và cột" là nhận định về phương pháp, trái Chương 3 (liên kết làm chung) | Đúng | Viết lại thành lựa chọn trình bày của mục 2.3.2 |
| 2 | `\gls` lần đầu in lặp chữ: EM, GGUF, ERC-20 (Ch2); KB, UTC (Ch1) | Đúng (liệt kê lần mở rộng đầu theo thứ tự đọc) | Sửa cả năm chỗ; `\Gls{EM}` lỗi với chữ "Đ" nên viết lại câu thành "Spider dùng \gls{EM}" |
| 3 | Spider 2.0: "không kiểm tra", "né" quá mạnh | Đúng (2.6 viết "gần như không") | Ô bảng "Gần như không kiểm tra"; câu khoảng trống nói các bài crypto hầu như cho sẵn địa chỉ; Ch1 cũng giảm mức |
| 4 | E-SQL "có tác dụng rõ", kết chương "cần" | Đúng (một thí nghiệm, câu hỏi do GPT-4o làm giàu) | "có thể giúp nhiều", "có thể được lợi nhiều" |
| 5 | "Chưa có bộ đánh giá song ngữ"; "giả định chung của các phương pháp Text-to-SQL"; ô prompting | Đúng (quy ước "chưa tìm thấy") | "đồ án chưa tìm thấy"; giới hạn ở các phương pháp liên kết giá trị đã khảo sát; ô prompting "không có bước tìm địa chỉ từ tên" |
| 6 | Lượng tử hoá: "khoảng 4 bit, sai số nhỏ, tăng tốc" không có nguồn | Đúng | Bỏ; thêm số tính từ file (5,5 và 5,8 bit/tham số, 2,9 lần) và trỏ tới mục 5.6 |
| 7 | Bảng 2.1: chữ dàn đều, bảng trôi sau kết chương | Đúng | Cột căn trái; vị trí bảng kiểm lại sau build |
| 8 | Hình 2.1: nhãn "block\_ number" đè mũi tên, "transaction\_ hash" chạm khung | Đúng (xem ảnh) | Khung hẹp 25 mm, khoảng cách 27 mm, mũi tên nằm ngang, nhãn một dòng |
| 9 | Câu "11 bảng và bảng `amended_tokens` là quan sát" lệch Chương 4 | Đúng (Chương 4 kể cả `tokens_latest`) | "các bảng như `amended_tokens` hay `tokens_latest`" |
| 10 | XiYan-SQL không chỉ "nhiều bộ sinh" | Đúng (bộ sinh tinh chỉnh) | Thêm "trong đó có các mô hình được tinh chỉnh" |
| 11 | BLINK "mà nhiều hệ thống sau dùng" không có nguồn | Đúng | Bỏ |
| 12 | OmniSQL LoRA khác cấu hình của đồ án | Đúng (`tltk-kiem-chung.md`) | Ghi hạng 256 trên q, k, v và trỏ mục 3.7 |
| 13 | Chương 5: "các hệ thống ở Chương 2 dựa vào LLM lớn cùng liên kết giá trị"; "EX do BIRD đề xuất" | Đúng | "phần lớn dựa vào LLM mạnh hoặc vào liên kết giá trị"; "cũng là độ đo chính của BIRD" |
| 14 | EIP-20: `decimals`, tên, symbol là phương thức tuỳ chọn, không phải trường | Đúng | Sửa; câu mở bằng "Theo \gls{ERC20}" |
| 15 | Tổng quan nói "ba nhóm kiến thức" nhưng có liên kết thực thể; lý do dùng EX sai (SQL chuẩn cũng có ký hiệu giữ chỗ); Nahid thiếu tập; tên kho Spider; "LLM lớn", "rẻ", "dài 2,10 GB", "né" | Đúng (`gold_sql` có `{E1}`) | Bốn nhóm; lý do EX chỉ còn nhiều câu SQL đúng; "trên tập phát triển của BIRD"; `xlang-ai/Spider2`; sửa cách dùng từ |

## Phụ lục A, B, C

Lập ngày 2026-11-14; số trang hiện hành ở mục "Rà soát cuối".
Phụ lục A và B do script sinh ra (không sửa tay):
`phan-tich/phu_luc_a.py` → `Chapter/Appendix_A.tex` (+ `ket-qua/phu_luc_a.json`),
`phan-tich/phu_luc_b.py` → `Chapter/Appendix_B.tex` (+ `ket-qua/phu_luc_b.json`); cả hai chạy
trong `eth-nl2sql/` bằng `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python ../thesis-report/phan-tich/<file>`.
Số của Phụ lục C ở `phan-tich/phu_luc_c.py` → `ket-qua/phu_luc_c.json` (**PC:khoá**).

| Vị trí | Con số / nội dung | Nguồn |
|---|---|---|
| A, mở đầu; Bảng A.1–A.8 | 40 mẫu, nhóm, tập | `benchmark_templates.TEMPLATES`, `GROUPS`; `data/benchmark/manifest.json` → `templates[*].split` |
| Bảng A.1–A.8 | Câu tiếng Việt, tiếng Anh | Câu đầu tiên theo `question_id` của mỗi mẫu, biến thể và ngôn ngữ trong `data/benchmark/{dev,test}.jsonl`, bỏ câu có ký tự font không in được (như ₮ của USD₮0); bốn mẫu nhóm E có một dòng cho mỗi biến thể |
| Hình A.1–A.8 | Khung SQL; nghĩa thuộc tính theo từng biến thể | `Variant.sql` (chỗ do bộ sinh điền ghi `<time>`, `<time on blocks>`, `1e<decimals>`, `'<0x address>'`); câu được gán về biến thể có loại chỗ trống trùng loại các cụm đề cập của câu (`variant_of`); nghĩa: `properties[*].sense_id` của các câu cùng biến thể, không dấu nếu nói rõ ở mọi câu, `+` nếu ngầm ở mọi câu, `(+)` nếu lẫn; `unsupported[*].sense_id` ghi sau `unsupported:` |
| A.2; Bảng A.9–A.10 | 30 mẫu huấn luyện; câu tiếng Việt; mẫu gần và loại quan hệ | `train_templates.TRAIN_TEMPLATES`; `data/train/train.jsonl`; `data/train/manifest.json` → `leakage.near` (43 cặp: 23 theo ngày/giờ, 17 đổi chiều, 2 đổi mức thời gian, 1 đổi loại cụm đề cập; 11 mẫu có quan hệ gần), khớp 23 và 17 của mục 4.4.1 |
| B, Hình B.1–B.2 | Prompt nguyên văn của q00014 | `data/prompts/dev.predictions.prompts.jsonl`, dòng `q00014` (582 + 10.382 ký tự, chỉ ASCII) |
| B.1 đoạn 1 | 4.346 token; 4.195 token lấy từ bộ nhớ đệm | `attempts[0].prompt_tokens` 4.346 và `cached_tokens` 4.195 trong `data/predictions/dev.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.jsonl` (script đọc thẳng hai trường này); bằng tiền tố cố định 4.195 của Chương 3, mục 3.6 |
| B.1 đoạn 2; Hình B.3 | Đúng ở lần thử đầu; 82 token; 63 địa chỉ; kết quả 106, cùng SQL chuẩn | `.ex-details.jsonl` (`correct`); `completion_tokens` 82; `EntityLinker.placeholder_addresses` (63); DuckDB chỉ đọc, UTC: dự đoán và SQL chuẩn đều 106 (**ket-qua/phu_luc_b.json**) |
| B.2; Hình B.4 | Bản ghi liên kết và nhãn chuẩn; một ứng viên, điểm 1,6; "How many users" so với "users" | `data/linking/dev.predictions.jsonl`, `data/benchmark/dev.jsonl`, dòng `q00014`; khớp Chương 3 mục 3.4.3 |
| C.1 | Kho `vovi102/eth-nl2sql`, commit `11c7769` ngày 2026-11-09, cây sạch | **PC:git_head**, **PC:git_clean** |
| C.1 | Những gì không lưu trong kho | `eth-nl2sql/.gitignore` (`data/db/`, `*.parquet`, `models/*.gguf`, `models/lora/`, `data/raw/labels/eth-labels/*.csv`) |
| C.1 | eth-labels giấy phép MIT, dữ liệu từ Etherscan | Như Chương 4, mục 4.2.1 |
| Bảng C.1 | Các lệnh | `src/eth_nl2sql/cli.py` (`add_parser`: extract, verify-extract, fetch-labels, draft-entities, check-entities, load-knowledge-base, link-question, evaluate-linking, build-prompts, count-prompt-tokens, generate-sql, evaluate-sql; `build-db`, `verify-db` ở dòng 415–419); `python -m eth_nl2sql.benchmark_build` (`docs/benchmark.md` dòng 255), `python -m eth_nl2sql.train_build` (`README.md` dòng 170); `scripts/`; `kaggle/phase2-train/train_lora.py` (docstring: `prepare-dataset`, `prepare`, `train`, chuyển sang GGUF) |
| C.2 đoạn 1 | Tham số `llama-server`; lý do `--cache-ram 0` | `phase1-freeze.json` → `runtime.server_flags`; `scripts/phase1_test.sh` dòng 48, `phase2_{dev,quant,test}.sh`; `README.md` dòng 107 (tắt cache prompt trên RAM, không tắt thì hết bộ nhớ sau khoảng 300 câu; tiền tố cố định chỉ cần KV cache của slot) |
| Bảng C.2 | SHA-256 | **PC:gguf_sha256_readme** (`phase1-freeze.json` → `models`, khớp README), **PC:sha256** (tính lại ngày 2026-11-14); hai bộ điều hợp epoch 2: `adapter.sha256` trong `data/predictions/*.3b-e2.jsonl.meta.json` và `*.1.5b-e2.jsonl.meta.json`, khớp `sha256sum` của `models/lora/{3b,1.5b}-run/gguf/*-e2.gguf` ngày 2026-11-14 |
| C.1 | `tokens` là ảnh chụp lúc trích xuất; file địa chỉ của KB có tên nhãn và mã nhãn từ nguồn nhãn | `docs/data-scope.md` dòng 14; cột `name_tag`, `label_slugs` của `data/entity_knowledge_base/entity_addresses.csv` (có trong kho, `git ls-files`) |
| C.3 đoạn 1 | Ubuntu 22.04 trên WSL2; glibc; llama.cpp b12032 commit `dde879b`; CUDA 12.8 | `README.md` mục "Sinh SQL bằng model local"; `phase1-freeze.json` → `runtime` |
| C.3 đoạn 1 | Python 3.14.5, DuckDB 2.0.0 | `tltk-kiem-chung.md` (Ghi chú khác: phiên bản phần mềm); `ethereum.report.json` → `duckdb_version` |
| C.3 đoạn 1 | 233 phút, 114 phút | **PC:log_minutes** (dòng cuối `test-phase1.log`, `test-phase2.log`) |
| C.3 đoạn 2 | T4; Python 3.13.16; PyTorch 2.11.0; TRL 1.17.1, PEFT 0.21.2, Transformers 5.22.1 | `models/lora/*/run.json` → `environment.python`, `versions` |
| C.3 đoạn 2 | Gỡ torchao 0.10.0; nhánh lặp K/V, mất mát 0,1448 và 0,1450 | `run.json` → `removed_packages`, `attention` (`gqa_loss`, `repeat_kv_loss`, backend `EFFICIENT_ATTENTION`) |
| C.3 đoạn 2 | Sáu lần chạy có thời gian (một chạy thử, hai kiểm tốc độ, hai huấn luyện đầy đủ, một sinh fp16): 16,66 giờ; hai lần lỗi khoảng 0,1 giờ | **PC:kaggle_measured_hours** (9.279,8 + 1.336,0 + 16.056,5 + 1.990,2 + 28.046,8 + 3.282,7 giây); 150 + 240 giây theo docs `phase2-plan.md` §8 (**docs**); docs §8 ghi quota 16,79 giờ |
| C.3 đoạn 2 | 106,0 GB | **PC:bigquery_billed_bytes** = 105.999.499.264 byte (như Chương 4) |

### Chỗ lệch (phụ lục)

| # | Nội dung | Ghi chú khung / docs | Cách trình bày |
|---|---|---|---|
| 1 | RAM của máy cục bộ | Khung C.3: "RAM 7 GB" | Không có file đo; memory ghi WSL 7 GB tới 2026-11-07 rồi 11 GB. Phụ lục không ghi số RAM |
| 2 | Giấy phép của kho mã | Khung C.1: "Ghi giấy phép" | Kho `eth-nl2sql` chưa có file LICENSE; phụ lục chỉ ghi giấy phép của nguồn nhãn. Việc chọn giấy phép là của người dùng |
| 3 | Repo Hugging Face chứa bộ điều hợp | Khung C.1 | Chỉ ghi "cung cấp khi được yêu cầu", không ghi tên repo (chờ người dùng đồng ý) |
| 4 | Khai báo dùng công cụ AI | Memory: có thể đặt ở Phụ lục C | Chưa viết; chờ quyết định của người dùng |
| 5 | Prompt dài | Hình 3.2 lược bớt lược đồ | Phụ lục B in đủ; tin nhắn người dùng dài hơn một trang nên dùng listing ngoài môi trường float, caption "Hình" bằng `\captionof` |

### Rà soát độc lập (phụ lục, 2026-11-14)

Một subagent sinh lại Phụ lục A ra thư mục tạm (khớp từng byte), tính lại SHA-256, kết quả 106,
giờ GPU, và đọc PDF. Nó nêu 12 điểm:

| # | Điểm | Kiểm lại | Xử lý |
|---|---|---|---|
| 1 | Bảng A.9, A.10 tràn trang ("Float too large" 213 pt và 512 pt), mất 10 mẫu huấn luyện trong PDF | Đúng (`main.log`); kiểm tra build trước đó chỉ tìm `!`, Overfull, undefined nên bỏ sót | Bảng huấn luyện chữ `\scriptsize`, cột căn trái, viết tắt PT/KT, chia theo chiều cao ước lượng (2 bảng); kiểm tra build từ nay gồm cả "Float too large"; đủ 70 mã mẫu trong PDF (kiểm bằng `pdftotext`) |
| 2 | Nghĩa của các biến thể nhóm E bị gộp; `of_token` lúc nói rõ lúc ngầm; nhóm H thiếu nghĩa không hỗ trợ | Đúng (dữ liệu dev+test) | Nghĩa tính theo từng biến thể, ký hiệu `(+)`, thêm `unsupported:` |
| 3 | Câu mẫu nhóm E chỉ có biến thể 1; câu dẫn ngụ ý nhiều mẫu có biến thể | Đúng (chỉ 4 mẫu có hai biến thể) | Một dòng cho mỗi biến thể; câu dẫn nói rõ bốn mẫu |
| 4 | Phụ lục C hứa quá mức về tái lập; `run.json` ngoài kho; `tokens` là ảnh chụp; bốn bộ điều hợp chứ không phải hai | Đúng | Câu mở nói "ghi những gì cần … kèm những phần không tái lập được nguyên vẹn"; ghi kịch bản số liệu nằm ngoài kho; ghi ngoại lệ `tokens`; ghi điểm lưu epoch 1 và 2 cùng file kết quả huấn luyện lưu riêng |
| 5 | Câu về giấy phép gây hiểu lầm: file địa chỉ của KB trong kho có tên nhãn từ Etherscan | Đúng (`name_tag`, `label_slugs`) | Ghi rõ điều này và việc kho chưa có file giấy phép; việc chọn giấy phép vẫn chờ người dùng |
| 6 | Bảng C.1 thiếu hai lệnh dựng bộ đánh giá và dữ liệu huấn luyện, sai thứ tự, thiếu tham số `llama-server` | Đúng | Thêm `benchmark_build`, `train_build`; xếp lại theo thứ tự chạy; mô tả đúng `train_lora.py`; thêm đoạn về tham số và `--cache-ram 0` |
| 7 | Hình khung SQL trôi xa bảng của nhóm | Đúng | Thử `[H]`: Phụ lục A lên 16 trang vì khoảng trắng, nên giữ `[!htbp]` và sửa câu dẫn ("một hình riêng, theo cùng thứ tự nhóm") |
| 8 | Listing ngắt dòng hai lần (dấu `+` tách khỏi nghĩa, `1e9` bị cắt); không có dấu ngắt | Đúng (Courier `\scriptsize` ở cỡ gốc 13pt chỉ vừa khoảng 77 ký tự) | Ngắt trước ở 74 ký tự (cả dòng chú thích, ngắt sau dấu phẩy); thêm dấu $\hookrightarrow$ ở chỗ ngắt cho listing của A và B |
| 9 | Mã mẫu bị ngắt giữa từ và giãn chữ; Bảng C.1, C.2 ngắt tên file và mã băm | Đúng | Mã mẫu dùng `\texttt` chỉ cho ngắt sau dấu gạch dưới, cột căn trái; Bảng C.1 có kẻ dòng; Bảng C.2 một cột, mã băm một dòng; khoảng cách sau Hình B.2 |
| 10 | Thiếu RAM, khai báo AI, giấy phép, SHA-256 bộ điều hợp; câu dẫn A thiếu `'<0x address>'`, `<time on blocks>` | Đúng | Thêm SHA-256 hai bộ điều hợp epoch 2 và giải thích hai ký hiệu; RAM giữ chỗ lệch #1; AI và giấy phép chờ người dùng |
| 11 | "Mọi listing nguyên văn" sai; "kiểm tốc độ" đếm thiếu; caption A.7, A.8 nói "Khung SQL" dù không có SQL; dấu chấm trong caption; 4.195 viết cứng; thiếu bình luận | Đúng | Sửa câu dẫn B; "hai lần kiểm tốc độ"; caption G, H "Nghĩa thuộc tính và đáp án đúng"; caption dạng "nhóm A (thực thể …)"; script đọc `cached_tokens`; thêm đoạn bình luận các khung |
| 12 | Số trang phụ lục trong file này cũ | Đúng | Cập nhật ở mục "Rà soát cuối" |

## Chương 6

Lập ngày 2026-11-14, theo bản Chương 6 dài 3 trang. Chương chỉ có một số mới (19.027, tính bằng
`phan-tich/ch6_so_lieu.py`); các số khác lấy từ văn xuôi chương đã nêu, nguồn gốc ở mục của chương
đó trong file này.

| Vị trí | Con số | Chương và dòng nguồn |
|---|---|---|
| 6.1 đoạn 1 | 161,2 triệu dòng; 169 thực thể, 21 lớp, 43.717 địa chỉ, 47.535 bí danh, 36 nghĩa | Chương 4: Bảng 4.1 và Kết chương; Bảng 4.4 |
| 6.1 đoạn 1 | 505 câu, 40 mẫu | Chương 4, mục 4.3 |
| 6.1 đoạn 2 | F1 0,982; accuracy@1 0,990 | Chương 5, Bảng 5.2 |
| 6.1 đoạn 2 | 0,768; 0,613; 0,015; 34 câu, 0 câu sai thêm; 198 so với 180 trên 261, p = 0,0039; 0,802 (p = 0,061), 0,790 (p = 0,065) | Chương 5, Bảng 5.4 và mục 5.4.3 |
| 6.1 đoạn 2 | 0,613 → 0,808, 64/0; 0,768 → 0,814, p = 0,024 và 0,060; 267 và 265; 157 → 172/180; 63/116 | Chương 5, Bảng 5.7, mục 5.5.2, 5.5.3, 5.7.2 |
| 6.1 đoạn 3 | Năm câu bị từ chối vì "Rank" | Chương 5, mục 5.3 |
| 6.2 đoạn 1 | 19.027 ví "Bitget Dep" | `phan-tich/ch6_so_lieu.py` → `ket-qua/ch6_so_lieu.json`: `bitget_dep_rows` = `bitget_dep_addresses` = 19.027 (tiền tố "Bitget Dep:" trong `accounts.csv` của eth-labels, chainId 1); bản trước ghi 19.029 vì khớp chuỗi con "Dep", lẫn hai nhãn "Deployer" |
| 6.2 đoạn 3 | SQL theo phương ngữ DuckDB; `tokens` ứng với `tokens_latest` | Chương 3, chỗ lệch #16; `bigquery_schema.SOURCE_TABLES` |

### Rà soát độc lập (Chương 1, Chương 6, Tóm tắt, 2026-11-14)

Một subagent đọc ba phần, PDF, Chương 2–5 và file này, không nhận nhận xét của người viết; nó tính
lại ví dụ Tornado (63; 17.112,6 ETH; 3.378) và đếm lại nhãn Bitget. Nó nêu 15 điểm:

| # | Điểm | Kiểm lại | Xử lý |
|---|---|---|---|
| 1 | 19.029 ví "Bitget Dep" sai | Đúng: tiền tố "Bitget Dep:" cho 19.027; 19.029 lẫn hai nhãn "Deployer" | Sửa Chương 6; thêm `ch6_so_lieu.py`; sửa dòng khung 6.2 ở trên |
| 2 | Chương 1 in "cơ sở tri thức (cơ sở tri thức (…, KB))" và "giờ giờ UTC" | Đúng | Sửa (cùng điểm 2 của Chương 2) |
| 3 | Đóng góp 4 của Chương 1: "mức tăng nằm ở mẫu gần" sai với 1,5B | Đúng (1,5B mẫu xa 52 → 63, p = 0,001) | Giới hạn ở 3B |
| 4 | Vấn đề (i) của Chương 6 "không cải thiện các mẫu xa" quá rộng | Đúng (Bảng 5.8: 1,5B tăng; bốn mẫu khung chưa gặp 0 câu ở cả hai mô hình) | Viết lại: 3B không tăng tổng ở mẫu xa, cả hai mô hình 0 câu ở bốn mẫu khung chưa gặp |
| 5 | Câu kết Chương 6 khái quát ra ngoài bộ đánh giá | Đúng (mục 5.7.5) | "câu hỏi có tên riêng của bộ đánh giá" |
| 6 | "Hệ thống hiện có cần LLM lớn" quá rộng; Chương 1 bỏ qua mô hình nhỏ tinh chỉnh; "không chạy được" | Đúng | Chương 1 thêm OmniSQL, SLM-SQL; "không phù hợp"; Tóm tắt và đoạn kết Chương 1 "phần lớn dựa vào" |
| 7 | "Các bộ đánh giá hiện có không kiểm tra" là phủ định tuyệt đối | Đúng | "mà đồ án đã khảo sát hầu như không"; (v) nêu mục đích thay vì phủ định; thêm "trong các nguồn đã đọc", "liên kết giá trị hay" |
| 8 | Chương 1 gán liên kết giá trị cho cả XiYan-SQL; "được đánh giá trên BIRD" không có nguồn | Đúng (Chương 2 chỉ gán cho CHESS, CHASE-SQL) | "các hệ thống như CHESS và CHASE-SQL"; bỏ câu BIRD |
| 9 | Symbol USDT có trong CSDL, nên không phải ví dụ "giá trị không có"; Chương 6 nói tên token không được lưu | Đúng | Chương 1 và Tóm tắt nêu giả định khớp chuỗi và việc symbol bị dùng lại; Chương 6 sửa câu |
| 10 | Chương 6 (v) gán USD cho phạm vi một tháng và sáu bảng | Đúng (Chương 4: không có dữ liệu giá) | Tách riêng USD |
| 11 | Chương 6 bỏ mức thận trọng của mục 5.6 về lượng tử hoá | Đúng | Chương 6 và câu tóm tắt cuối Chương 5: "không thấy … làm giảm", nêu một lần thử và runtime, phần cứng |
| 12 | "Mỗi định hướng đối ứng một hạn chế" không đúng; phạm vi bỏ T4 | Đúng | "cùng nhắm vào bốn hạn chế"; thêm T4 16 GB của Kaggle |
| 13 | Đóng góp lệch nhẹ giữa ba phần | Một phần: thứ tự khớp; Tóm tắt tách CSDL và KB | Chương 6 thêm tham chiếu chương cho đóng góp 3; giữ khác biệt về độ chi tiết (Chương 6 là chỗ tổng kết số) |
| 14 | Chương 6 nối ngay sau Chương 5 trong mục 1.5; mở Chương 6 không nối Chương 5; Tóm tắt thiếu lý do chọn mô hình nhỏ, F1 chưa giải thích; NIL chưa định nghĩa ở Chương 1 | Đúng | Đoạn riêng cho Chương 6; câu mở nối Chương 5; "để không phụ thuộc dịch vụ trả phí"; "F1 … khi nhận diện tên"; định nghĩa câu NIL ở đóng góp 3 |
| 15 | "luận văn", "không thuộc địa chỉ", "vướng", "LLM lớn", "đã được nhìn"; `crypto_ethereum` ngắt giữa từ | Đúng, trừ chỗ ngắt (xem cột sau) | Sửa từ ngữ ("báo cáo", "không nắm được", "gặp", "LLM mạnh", "đã được dùng để đánh giá"); chỗ ngắt dòng của `\nolinkurl` giữ nguyên vì cho phép ngắt là để tránh tràn lề |

## Chương 1

Lập ngày 2026-11-14, theo bản Chương 1 dài 4 trang (1–4). Ví dụ dẫn dắt tính lại bằng
`phan-tich/ch1_so_lieu.py` (Parquet tuần 1–8/9 qua DuckDB trong bộ nhớ, `TimeZone = 'UTC'`;
tập địa chỉ từ `entity_addresses.csv`, thực thể `tornado-cash`) → `ket-qua/ch1_so_lieu.json`.

| Vị trí | Con số | Nguồn |
|---|---|---|
| 1.1 đoạn 2 | 63 địa chỉ; 17.112,6 ETH; 3.378 giao dịch thành công | **ch1_so_lieu.json**: 63; 17.112,601…; 3.378 (khớp lần tính 2026-11-13); 12/63 địa chỉ có `is_contract = true`, nên không viết "63 địa chỉ contract" |
| 1.2 đoạn 2 | 1.200 token mang symbol USDT | Chương 4, mục 4.2.1 |
| 1.2 đoạn 3 | Spider 2.0 Lite 27/547, tự đếm ngày 1/11/2026 | Như Chương 2, mục 2.2 |
| 1.3 đoạn 1 | Tháng 9/2026 UTC, 6 bảng, GTX 1650 4 GB; tinh chỉnh trên T4 16 GB của Kaggle | Chương 4, mục 4.1; Chương 3, mục 3.6; Chương 5, mục 5.1 và 5.5.1 (16 GB của T4) |
| 1.3 đoạn 2 | Một lần gọi, tối đa một lần hỏi lại | Chương 3, mục 3.1 và 3.6 |
| 1.4 | 169 thực thể, 21 lớp, 43.717 địa chỉ, 47.535 bí danh, 36 nghĩa; 505 câu, 40 mẫu; 0,768 → 0,814; 0,613 → 0,808 | Chương 4, Bảng 4.4, mục 4.3; Chương 5, Bảng 5.7 (cùng thứ tự và cách gọi với Chương 6, mục 6.1) |

### Tóm tắt nội dung đồ án

344 từ sau rà soát (133 + 211, đếm theo khoảng trắng). Số trong Tóm tắt: 1.200 token USDT (Chương 4, mục 4.2.1); 169 thực
thể (Bảng 4.4); 505 câu (mục 4.3); F1 0,982 (Bảng 5.2); ký hiệu giữ chỗ tốt hơn chép địa chỉ
(mục 5.4.3, p = 0,0039); 0,613 → 0,808 và 0,768 → 0,814, mức ý nghĩa của 3B chưa vững (mục 5.5.2,
5.7.2).

## Rà soát cuối

Làm ngày 2026-11-14 theo `prompts/ra-soat-cuoi.md`. Trước khi sửa, `Chapter/`, `main.tex` và
`glossary.tex` được chép vào `sao-luu/2026-11-14/`.

### Kết quả từng bước

| Bước | Kết quả |
|---|---|
| Điều kiện bắt đầu | Chỉ còn ghi chú khung trong `0_2_Acknowledgment.tex` (Lời cảm ơn, phần của người dùng) |
| 1. Thuật ngữ lần đầu | `phan-tich/ra_soat_thuat_ngu.py --check` báo 0 thuật ngữ cần sửa (25 cặp Việt–Anh; tiếng Anh chỉ ở lần đầu theo thứ tự Chương 1 → 6 → Phụ lục A–C). Gỡ thêm bằng tay các chú thích lặp không thuộc danh sách: "contract (hợp đồng thông minh)" ở Chương 3, 4; "thuộc tính (property)" ở Chương 3 |
| 2. Từ viết tắt | Mọi từ viết tắt trong văn xuôi qua `\gls`; không có `\gls` trong tiêu đề, caption, Tóm tắt. Lần mở rộng đầu không còn lặp chữ (KB, UTC, EM, GGUF, ERC-20, CEX đã sửa). Thêm hai mục vào `glossary.tex`: NFC, LSH (chỉ thêm). `UTC+7` viết qua `\gls{UTC}`. DEX trần chỉ còn trong câu hỏi trích nguyên (``các DEX lớn''). Ba mục không được dùng: NL2SQL, SFT, VRAM (chờ người dùng quyết định xoá hay giữ) |
| 3. Con số giữa các chương | `phan-tich/ra_soat_con_so.py`: 16 cặp số gần nhau ở các chương khác nhau, đều là đại lượng khác nhau (ví dụ 0,767 là số đo phụ của cấu hình liên kết chuẩn ở Bảng 5.4, 0,768 là EX của 3B; 4.193/4.195 là tiền tố chung của tập kiểm tra/tập phát triển; 3.380.089 = 3.380.088 + 1 trong $\ln(n+1)$ của hàm điểm); 0 chỗ lệch thật. Số đã sửa trong lượt này: 19.029 → 19.027 (Chương 6, `ch6_so_lieu.py`); ±9 của Chương 3 nay nói đúng là dao động giữa hai lần chạy trên tập phát triển (mục 5.7.3); thêm 4.193 cho tập kiểm tra (**S:run_order**); thêm 136/177 cho 0,768 ở mục 5.6 (**S:quant.counts.q_q4_base**) |
| 4. Tham chiếu, trích dẫn | Log không có `Reference … undefined` hay `Citation … undefined`; `\khungfalse` đã đặt (dòng 89 của `main.tex`, dòng duy nhất khác bản sao lưu). 43/43 khoá của `reference.bib` được trích; danh mục TLTK trên PDF có 43 mục. `reference.bib` không bị sửa (lần sửa cuối 2026-11-11) |
| 5. Giới hạn mẫu | Theo `build/main.toc`: Chương 1 trang 1–4 (4 trang), Chương 2 5–11 (7), Chương 3 12–29 (18), Chương 4 30–42 (13), Chương 5 43–60 (18), Chương 6 61–63 (3), TLTK 64–68 (mục lục ghi 68, trang cuối thay vì trang đầu, xem dưới), trang PHỤ LỤC 69, Phụ lục A 70–82 (13), B 83–88 (6), C 89–91 (3); PDF 104 trang. Tóm tắt 347 từ (giới hạn 200–350). Lời cảm ơn chưa viết. Build sạch: không `!`, không undefined, không Overfull, không "Float too large", không Missing character |
| 6. Rà độc lập toàn văn | Xem bảng dưới |

Các chỗ trên PDF còn chờ người dùng điền: `Cover.tex` và `Cover2.tex` có `[HỌ VÀ TÊN SINH VIÊN]`,
`[email]`, `[tên ngành]`, `[Học hàm, học vị, họ tên GVHD]`, `[Tên khoa]`, `[MM/YYYY]`, chữ ký
GVHD; trang LỜI CẢM ƠN in trống khi `\khungfalse`.

Lỗi mục lục không sửa được trong phạm vi được phép: dòng `\addcontentsline{toc}{chapter}{TÀI LIỆU
THAM KHẢO}` của `main.tex` đứng sau `\printbibliography` nên mục lục ghi trang cuối của TLTK (68)
thay vì trang đầu (64); mục PHỤ LỤC ghi 70 thay vì 69 vì cùng lý do. Cách sửa (của người dùng):
đặt dòng đó trước `\printbibliography`, hoặc dùng `\printbibliography[heading=bibintoc]`.

Ngắt dòng của tên định danh: `xurl` cho `\nolinkurl` ngắt ở mọi ký tự, nên vài tên cột bị ngắt giữa
từ (như `crypto_ether|eum`). Sửa triệt để cần một dòng trong phần mở đầu của `main.tex` (ví dụ chỉ
cho ngắt sau `_`, `.`, `/`), ngoài phạm vi được sửa; trong phạm vi chương, các bảng 3.1, 3.2, 3.6,
4.1, 4.2 chuyển sang cột căn trái và cột đầu Bảng 3.2 được nới.

### Rà soát độc lập toàn văn (2026-11-14)

Một subagent đọc PDF, `Chapter/*.tex`, file này, `tltk-kiem-chung.md` và các script, không nhận
nhận xét của người viết; nó tính lại các số chính từ DuckDB (chỉ đọc, UTC), các manifest, file
\gls{KB} và code, và không thấy số chính nào sai. Nó nêu 29 điểm; mỗi điểm được kiểm lại trước khi sửa:

| # | Điểm | Kiểm lại | Xử lý |
|---|---|---|---|
| H1 | Bìa còn `[...]`, Lời cảm ơn trống | Đúng | Chờ người dùng |
| H2 | Mục lục ghi sai trang TLTK, PHỤ LỤC | Đúng (`main.toc`) | Chờ người dùng (cần sửa `main.tex`) |
| H3 | Bảng, hình của A.1 nằm sau tiêu đề A.2 | Đúng (mục lục ghi A.1, A.2 cùng trang 70) | `\clearpage` trước A.2 trong `phu_luc_a.py`; Phụ lục A thành 13 trang |
| H4 | Chương 6 nói bộ điều hợp "dùng khung của dữ liệu huấn luyện" ở cả bốn mẫu | Đúng (mục 5.5.3: 12/13 chép dòng `{E}`, 8/13 sai tên cột) | Chương 6 và câu tóm tắt cuối Chương 5 nêu đủ ba kiểu lỗi |
| H5 | "KB đã duyệt gồm … 43.717 địa chỉ, 47.535 bí danh" | Đúng: `entity_addresses.csv` 58.284 dòng `auto`; `entity_aliases.csv` 62.969 `auto`, 130 `approved`, 19 `rejected`; chỉ 169 thực thể và 21 lớp `approved` | Chương 1, 6: "169 thực thể và 21 lớp đã duyệt, 43.717 địa chỉ và 47.535 bí danh sinh tự động từ nguồn nhãn"; Chương 3: "bí danh của các thực thể đã duyệt" |
| H6 | "Địa chỉ của các đích đã liên kết không bao giờ xuất hiện trong prompt" | Đúng: giá trị ví dụ của lược đồ có địa chỉ USDT, USDC (`data/prompts/dev.predictions.prompts.jsonl`) | "không bao giờ xuất hiện trong khối gợi ý; chỉ địa chỉ gõ sẵn và vài địa chỉ ví dụ của lược đồ, như của USDT, có dạng hằng" |
| M1 | "Thứ hạng vẫn được kiểm" ở định nghĩa EX | Đúng (docstring `execution_evaluation.py`: so multiset, thứ tự hoà không tính lỗi) | "tập k dòng đứng đầu được kiểm, còn thứ tự giữa chúng thì không" |
| M2 | "10% tập phát triển" (Maamari), "hai giá trị" (CodeS), tập của Nahid không có trong bản ghi TLTK | Đúng (`tltk-kiem-chung.md` dòng 127, 141) | Bỏ ba chi tiết. Mô hình gốc và tập của SLM-SQL giữ nguyên, ghi vào việc chờ kiểm với bài gốc |
| M3 | Lặp ý: đoạn kết Chương 5 và 6.1; ViText2SQL; AMBROSIA; Spider 27/547 | Đúng một phần | Đoạn kết Chương 5 rút còn kết luận; câu ViText2SQL ở Chương 1 viết lại; Chương 3 trỏ về mục 2.4 cho AMBROSIA. Spider 27/547 giữ ở Chương 1 (đặt vấn đề) và 2.2; 2.6 chỉ nhắc "27 bài" khi kể cách tìm |
| M4 | Tên định danh ngắt giữa từ; bảng dàn đều | Đúng | Bảng 3.1, 3.2, 3.6, 4.1, 4.2 căn trái, nới cột đầu Bảng 3.2; phần còn lại cần sửa phần mở đầu `main.tex` (chờ người dùng) |
| M5 | "Tập đóng, vì các contract liệt kê được đủ" là khẳng định chưa kiểm; EX không phát hiện địa chỉ thiếu | Đúng | Chương 3: "được coi là đóng … dù độ đầy đủ của nhãn chưa được kiểm"; mục 5.7.5 thêm hạn chế (vii) |
| M6 | "Các phương pháp đã khảo sát đều tìm giá trị trong CSDL" | Đúng (nhiều phương pháp không có bước tìm giá trị) | "có bước tìm giá trị đều tìm trong chính CSDL" |
| M7 | Câu F1 trong Tóm tắt mơ hồ | Đúng | Tách hai vế |
| M8 | "Ảnh hưởng của lượng tử hoá được đo" | Đúng (mục 5.6 nói lẫn ba yếu tố) | Chương 2: "được ước lượng …, lẫn với khác biệt về runtime và phần cứng"; Chương 3: "được ước lượng" |
| L1 | 4.195 là phần chung của tập phát triển; tập kiểm tra 4.193 | Đúng (**S:run_order**) | Chương 3 ghi cả hai số; dòng 288 và Phụ lục B ghi "của tập phát triển" |
| L2 | `EXPLAIN` chỉ bắt sai tên, sai kiểu | Đúng | "biểu thức sai tên hay sai kiểu" |
| L3 | "Điều kiện cần" quá mạnh | Đúng | "thành phần quyết định" (Chương 5, 6) |
| L4 | "vì đây là khung top-k của mẫu huấn luyện" là nhân quả chưa kiểm | Đúng | "trùng với khung top-k" |
| L5 | Chương 4: "nên thành viên lớp chỉ gồm các thành viên đã duyệt" đảo hệ quả | Đúng | Nêu hệ quả: lớp có thể thiếu thành viên, top-N trong các thành viên đã duyệt |
| L6 | Chương 6 (iv) "chưa hỏi được theo cả sàn" | Đúng (Chương 3: trả lời với cảnh báo cận dưới) | "câu hỏi theo cả sàn chỉ nhận được cận dưới, và bộ đánh giá chỉ hỏi theo từng ví có tên" |
| L7 | T4 cũng dùng cho thí nghiệm fp16 | Đúng (Bảng 5.1) | Chương 1: "bước tinh chỉnh và một thí nghiệm chạy mô hình 16 bit" |
| L8 | Mục glossary không dùng; "(CEX))"; DEX trần; LSH, NFC; UTC+7 | Đúng, trừ DEX (chỉ trong câu hỏi trích nguyên) | Như bước 2 ở trên |
| L9 | Chú thích tiếng Anh/Việt lặp | Đúng cho "hợp đồng thông minh", "(property)"; "Liên kết chuẩn (oracle)" không có trong nguồn | Gỡ hai chỗ đầu |
| L10 | Phụ lục C không được tham chiếu | Đúng | Mục 5.1 trỏ tới Phụ lục C |
| L11 | "khi câu hỏi hỏi"; "cụm đứng trước trước" | Đúng | Sửa câu chữ |
| L12 | 0,768 của mục 5.6 trùng số chính | Đúng | Thêm "136/177 câu" |
| L13 | "Chênh lệch chỉ đến từ bộ điều hợp" | Đúng một phần (có phép kiểm hệ số 0) | Mục 5.1 trỏ tới phép kiểm hệ số 0; Chương 3 đã nêu phép kiểm ở mục 3.7 |
| L14 | Nhiều phép McNemar không hiệu chỉnh | Đúng | Mục 5.7.5 thêm hạn chế (viii) |
| L15 | Tóm tắt gần 350 từ | Đúng (347) | Giữ |

Sau khi sửa, Chương 3 và Chương 5 có lúc vượt 18 trang; đã rút gọn chính các câu vừa thêm, đoạn
kết Chương 3 và đoạn kết Chương 5 để cả hai về 18 trang, không bỏ ý nào.

## Dữ liệu hai tháng (thêm ngày 2026-11-22)

Phần thêm khi hệ thống được mở rộng sang dữ liệu nhiều tháng (kế hoạch
`eth-nl2sql-multi/docs/multi-month-plan.md`, bước M7). Sao lưu toàn văn trước khi sửa:
`sao-luu/2026-11-22/`. Mã và dữ liệu nằm ở nhánh `multi-month` (worktree `eth-nl2sql-multi/`,
commit `771b7f0` cho kết quả M5–M6); `data/db/` của worktree là thư mục `eth-nl2sql/data/db/`.
Cũng ngày 2026-11-22, nhánh `multi-month` và nhánh `web-ui` được gộp vào `main` (merge commit
`335dcab`), và worktree `eth-nl2sql-multi/` đã xoá. Kế hoạch nay nằm ở
`eth-nl2sql/docs/multi-month-plan.md`, và `nhieu_thang.py` đọc `eth-nl2sql/`. Chạy lại sau khi gộp,
`ket-qua/nhieu_thang.json` chỉ khác ở trường `repo` và ở thứ tự phần tử trong các danh sách `pred`
của `linking_errors` (lấy từ một set); không số nào đổi.
Sau khi push `main` (`335dcab`) và xoá nhánh `multi-month`, Phụ lục C được sửa ở hai chỗ:
"commit `771b7f0` … của nhánh `multi-month`" thành "commit `771b7f0` … (đã gộp vào nhánh `main`)", và
"`build-benchmark` (nhánh `multi-month`)" thành "`build-benchmark` (commit `771b7f0`)". Commit này nằm trong
lịch sử của `main` trên GitHub. PDF vẫn 111 trang, 0 lỗi, 0 overfull, các trang 107–111 ngắt ở đúng chỗ cũ.

### Bỏ mọi chỗ nhắc commit (2026-11-22)

Theo yêu cầu của tác giả, luận văn không nhắc tới commit nào nữa, kể cả commit của kho đồ án lẫn commit dùng để
ghim phiên bản phần mềm và dữ liệu bên ngoài:
- Phụ lục C, C.1: bỏ "commit `11c7769` …, với cây làm việc sạch" và "commit `771b7f0` … (đã gộp vào nhánh
  `main`), với bố cục thư mục mới". Thay bằng: mã trong kho đã gồm phần hai tháng; với quy tắc xếp hạng lớp cũ
  (`--class-rank data`, đặt sẵn trong `scripts/phase1/test.sh` và `scripts/phase2/*.sh`), mã cho lại bộ đánh
  giá và câu trả lời tháng 9. eth-labels: "đúng commit đã ghim" thành "đúng phiên bản đã ghim".
- Phụ lục C, C.2: vì không còn commit để đối chiếu, các tên lệnh đổi theo kho hiện tại: `build-benchmark`,
  `build-train` (vẫn tự kiểm tra chống rò rỉ R1–R3), `scripts/phase1/test.sh`, `scripts/phase2/{dev,quant,test}.sh`.
  Bỏ cụm "hai mô-đun Python chạy bằng `python -m`, năm kịch bản" (`scripts/phase2/` còn có `precheck.sh` và
  `random_adapter.py`). Bảng C.2: `data/predictions/phase1-freeze.json` thành
  `data/predictions/phase1/dev/phase1-freeze.json` (SHA256 đã kiểm, khớp). 7 file còn lại của bảng cũng khớp.
  Sửa `--cache-ram`, vốn hiện thành gạch ngang trong PDF, thành `-{}-cache-ram`.
- Phụ lục C, C.3: bỏ "(commit `dde879b`)" sau llama.cpp b12032.
- Chương 4, mục 4.2: "ghim kho này ở commit `3446e22d` ngày 10/7/2026" thành "ghim phiên bản ngày 10/7/2026 của
  kho này"; SHA256 của hai file dữ liệu vẫn giữ.
- reference.bib: bỏ `note = {Commit 3446e22d}` (eth-labels) và ", commit cd6d2b7" (ggml GGUF).

PDF: 110 trang (Phụ lục C ngắn đi 1 trang), 0 lỗi, 0 overfull, 0 tham chiếu thiếu. Các trang khác ngắt như cũ,
trừ đoạn eth-labels ở Chương 4: đoạn này ngắn đi một dòng, chữ dồn xuống tới hết trang 50 của file PDF.
Lỗi đã có từ trước: `chung.py` (và `phu_luc_c.py`, `ch5_so_lieu.py`) còn đọc theo bố cục cũ
(`data/predictions/phase1-freeze.json`), nên không chạy được kể từ khi kho được sắp xếp lại ngày 2026-11-16.
Các file `ket-qua/*.json` là bản tính trước ngày đó, không bị ghi đè.

Số được tính lại bằng `phan-tich/nhieu_thang.py` → `ket-qua/nhieu_thang.json` (chỉ đọc file, không
chạy SQL, không mở DuckDB). Chạy: `python3 -I thesis-report/phan-tich/nhieu_thang.py` từ `thesis/`.
Ký hiệu **N:khoá** là khoá trong file JSON này. Phân tích M6 của kho nằm ở
`data/predictions/multi/analyze.py` → `multi.analysis.json`, mà script trên đọc lại.

### Mục 4.5 Mở rộng sang dữ liệu hai tháng (mới)

| Vị trí | Con số | Nguồn |
|---|---|---|
| đoạn 1 | xong 16/11/2026 (UTC); 66 file | **N:oct.completed_at** = 2026-11-16T17:10:31Z; **N:oct.files** (`data/raw/2026-10/SHA256SUMS`) |
| đoạn 1 | 121,9 GB = 94,3 + 27,6 GB | **N:oct.total_gb/billed_gb/parity_gb**: Σ`jobs[*].bytes_billed`, Σ`parity_bytes_billed` trong `data/raw/2026-10/manifest.json` |
| Bảng 4.6 | số dòng tháng 9, tháng 10, hai tháng; tổng 161.234.233 / 186.761.258 / 347.805.562 | **N:sept_extract.rows**, **N:oct.rows** (Σ`jobs[*].rows` theo bảng); **N:db.rows**, **N:db.total_rows** (`data/db/ethereum_2026-09_2026-10.report.json` → `tables`) |
| đoạn 2 | khoá contracts = địa chỉ + số block; tokens giữ bản tháng mới nhất; dừng khi một khoá có hai dòng khác nhau | `src/eth_nl2sql/ingest/bigquery.py` (`key=CONCAT(address, ':', block_number)`); `ingest/duckdb_build.py` `NEWEST_WINS`, `_source`, `_verify` ("keys with different rows across months") |
| đoạn 2 | 99.047 lần triển khai, 45.441 token ở cả hai tháng | hiệu số: 309.264 + 349.803 − 560.020; 95.473 + 106.146 − 156.178 (**N:db.sept_rows**, **N:oct.rows**, **N:db.rows**) |
| đoạn 3 | hai thay đổi của kiểm tra (đối chiếu theo tháng; block liên tục) | `duckdb_build.py` `_verify` (nhánh bảng gộp; `blocks: N block numbers missing`) |
| đoạn 3 | 25 phút 53 giây; 22,4 GB; 0 dòng treo | **N:db.build_minutes** (dòng `elapsed` cuối của `data/db/ethereum_2026-09_2026-10.build.log`); **N:db.bytes** = 22.430.887.936; **N:db.foreign_key_violations** |
| đoạn 3 | khoảng 1/9 – trước 1/11/2026 | **N:db.window** (`window_start`, `window_end_exclusive` của báo cáo; ghi vào `meta.build`) |
| đoạn 3 | bộ liên kết chỉ giữ một biểu thức thời gian | `linking/linker.py` (biểu thức dài nhất; Chương 3 mục 3.4.2) |
| đoạn 4 | KB giữ nguyên; lượt gọi đếm lại khi khởi động; token_stats tính lại khi nạp | quyết định D6 (plan); `linking/resources.py` (`address_daily_calls` từ `main.transactions`); `duckdb_build.py` (`CREATE TABLE link.token_stats` từ `main`); **N:db.link.token_stats** = 156.178 |
| đoạn 5 | sinh ngày 19/11/2026; hạt giống 20261118; mã từ m00001; hạt giống chia 20261101 | **N:benchmark.created/seed/split_seed**, **N:benchmark.dev.first_id** (`data/benchmark-multi/manifest.json`, `dev.jsonl`) |
| đoạn 5 | 14 mẫu / 177 câu; 26 mẫu / 328 câu; VI/EN 91/86 và 169/159 | **N:benchmark.dev/test.templates/questions/lang** |
| đoạn 5 | ba quy tắc rút thời gian: tháng neo đều; 3–7 ngày, vắt qua 1/10 với xác suất 1/2; không nêu = cả hai tháng | `benchmark/build.py` `_time` (`rng.choice(months)`, `span = rng.randint(3, 7)`, `rng.random() < 0.5`, `boundary = rng.choice(months[1:])`) |
| đoạn 5 | loại 65 ứng viên: 42 rỗng, 20 không nhận token, 3 trùng | **N:benchmark.rejected**, **N:benchmark.rejected_total** (Σ`templates[*].rejected`) |
| đoạn 6 | 457 câu có SQL; 176 / 185 / 29 / 67; tập kiểm tra 114 / 123 / 23 / 36 | **N:benchmark.strata_all**, **N:benchmark.test.strata** (tầng theo `time.start`/`time.end` so với 2026-10-01) |
| đoạn 6 | tự chấm 177/177 và 328/328 | **N:selfcheck** (`data/predictions/multi/selfcheck/{dev,test}.ex.json`) |
| đoạn 6 | 505/505 câu cùng địa chỉ ký hiệu giữ chỗ | `eth-nl2sql/data/db/m4_checks.log` dòng 2 ("505/505 records: the same placeholder addresses", từ `data/linking-multi/check_gold_addresses.py`) |
| đoạn 6 | dựng lại tháng 9 đúng từng câu trừ mã phiên bản KB; khác ở file từ điển nghĩa thuộc tính | `eth-nl2sql/data/db/m3_build.log` (hai dòng "identical except knowledge_base_version: True"); so `knowledge_base_files` của `data/benchmark/manifest.json` và `data/benchmark-multi/manifest.json`: chỉ `data/schema/property_senses.csv` khác |
| KC | 347,8 triệu dòng | **N:db.total_rows** |

### Chương 3 (sửa)

| Vị trí | Nội dung | Nguồn |
|---|---|---|
| 3.1 đoạn 1, 3 | khoảng thời gian của CSDL; lượt gọi theo ngày | `sql/prompt.py` (`self.period = res.data_window.label`); `linking/resources.py` (`address_daily_calls`) |
| 3.4.2 đoạn 1 | năm mặc định 2026; khoảng vắt tháng; cảnh báo ngoài dữ liệu | `linking/time_expr.py` `DEFAULT_YEAR = 2026`; `linking/linker.py` `_outside_data` ("all"/"part") |
| 3.4.3 PT 3.2 | điểm ưu tiên trên toàn bộ dữ liệu | `resources.calls(address, window=None)`; quyết định D3 (prior giữ trên toàn bộ dữ liệu) |
| 3.4.4 đoạn 2 | xếp hạng theo khoảng của câu, cắt theo khoảng CSDL; tháng 9 dùng quy tắc cũ | `linking/linker.py` `rank_window` (cắt `max(start, data.start)`, `min(end, data.end)`; trả `None` khi bằng cả dữ liệu hoặc rỗng); `CLASS_RANKS = ("question", "data")`; `scripts/phase1`, `scripts/phase2` ghim `--class-rank data`; `training/build.py` `class_rank="data"` |
| 3.5.1 đoạn 1 | "September 2026", "September--October 2026" | `SYSTEM_PROMPT_TEMPLATE` (`{period}`); `ingest/bigquery.py` `Window.label`; prompt thật trong `data/prompts-multi/test.predictions.prompts.jsonl` ("mainnet data of September–October 2026") |
| 3.5.2 đoạn 1–2 | cảnh báo ngoài dữ liệu; "by calls in September", "by calls from 2026-09-24 to 2026-09-30"; dòng không nêu thời gian | `PromptBuilder._ranked_by`, `PromptBuilder.evidence` (chuỗi "No time range: use all rows (the data holds {period} only)", "Warning: the data holds ..."); ví dụ xếp hạng lấy từ prompt thật của bộ hai tháng (`data/prompts-multi/test.predictions.prompts.jsonl`, cụm "layer 2 lớn") |

### Mục 5.7 Kết quả trên dữ liệu hai tháng (mới)

| Vị trí | Con số | Nguồn |
|---|---|---|
| đoạn 1 | 177/177 câu trả lời giống S6; 162 phút | **N:runs.runtime_check**, **N:runs.minutes** (`data/predictions/multi/multi.log`) |
| đoạn 2 | thời gian 505/505, trong đó 33 câu vắt tháng (29 có SQL chuẩn, 4 câu NIL hoặc không hỗ trợ); lớp 28/28 và 42/42; F1 0,970 / 0,972; tháng 9 1,000 / 0,982 | **N:linking.multi/sept.{dev,test}** (`data/linking-multi/*.report.json`, `data/linking/*.report.json`) |
| đoạn 2 | 11 câu lệch: 2 "Rank", 5 sai loại, 4 tên 6–7 từ (ví dụ "Coinbase Prime: Custody Deposit Funder 1") | **N:linking_errors** (`by_kind`, `gold_words`); cửa sổ 1–5 từ: `linking/linker.py` `MAX_NGRAM = 5` |
| đoạn 2 | 6 câu bị từ chối ở mọi cấu hình | **N:linking_errors** (2 rank + 4 long_name); khớp số `nil` của prompt (dev 11 so với 8 câu chuẩn, test 19 so với 16; `data/predictions/multi/multi.log`) và `abstained` trong `*.ex-details.jsonl` |
| Bảng 5.10 | EX dev/test, test tháng 9, số câu đúng theo tầng | **N:runs.ex.*.{dev,test,sept_test}**, **N:runs.ex.*.test_strata** |
| đoạn 3 | chênh nhiều nhất 1 câu mỗi mẫu với hai cấu hình có bộ điều hợp; bốn mẫu không khung vẫn 0 | **N:runs.templates.max_abs_diff** (`3b_lora` 1, `1.5b_lora` 1), **N:runs.templates.no_frame_lora** |
| đoạn 4 | chép đúng hai mốc; ngoại lệ m00317 (1,5B gốc, mốc cuối 31/10); không có mốc: từ chối, hỏng cú pháp (bị cắt), m00397 (1,5B + bộ điều hợp); 0 câu tự thêm ngày | **N:runs.time_use** (`exact`, `none`, `other` = 1 câu của `1.5b`, không có khoá `added`); câu cụ thể đọc trong `test.predictions.prompts.*.jsonl` (m00237, m00389: `error_kind` `parse`, SQL bị cắt giữa chuỗi địa chỉ) |
| đoạn 5 | mẫu gần 63/68, 79/82, 11/11, 17/19 | **N:runs.ex.3b_lora.test_near_strata** |
| đoạn 5 | 22 → 20; 14/36 câu thuộc 4 mẫu; 5 câu hỏng thuộc 3 mẫu | **N:runs.ex.3b.test_strata.all_data**, **N:runs.all_data_test** (`no_frame`, `worse_templates`) |
| đoạn 5 | 5 câu vắt tháng sai của tập kiểm tra thuộc 3 mẫu | **N:runs.across_wrong_3b_lora** (bỏ m00050 của tập phát triển) |
| đoạn 6 | 155 → 170, 66 → 63; 127 → 167, 58 → 63; 48/3; 26/14, $p$ 0,081; 3B hơn 1,5B 3/0, $p$ 0,25 | **N:runs.ex.*.test_near_far**, **N:runs.mcnemar.test** (McNemar chính xác hai phía, `analyze.py` `mcnemar`, cùng công thức `chung.py`) |

### Các phần khác (sửa)

| Vị trí | Nội dung | Nguồn |
|---|---|---|
| Ch1 TQ, 1.3, 1.4, 1.5 | phạm vi nhiều tháng; đóng góp 1 và 4; bố cục | như mục 4.5 và 5.7 |
| Ch4 TQ, KC | mục 4.5 | như mục 4.5 |
| Ch5 TQ, 5.1, 5.8.5, KC | thêm mục 5.7; dữ liệu hai tháng; giới hạn bên ngoài | như mục 5.7 |
| Ch6 6.1, 6.2 | EX 0,771 / 0,808 / 0,662 / 0,799; 26/14, $p$ 0,081; 347,8 triệu dòng; tên dài hơn năm từ | như mục 4.5 và 5.7 |
| Tóm tắt | nạp nhiều tháng; bộ đánh giá thứ hai | như trên |
| PL C | commit `771b7f0`; lệnh `build-benchmark`, `scripts/multi/test.sh`, `analyze.py`; 162 phút; 25 phút 53 giây; 121,9 GB | `git log` của nhánh `multi-month`; **N:runs.minutes**, **N:db.build_minutes**, **N:oct.total_gb** |

### Chỗ lệch (dữ liệu hai tháng)

| # | Chủ đề | Ghi ở docs/memory | File đo / code | Cách trình bày |
|---|---|---|---|---|
| 1 | Khoảng thời gian trong SQL | Dòng M6 của plan (bản commit `771b7f0`) và báo cáo cho người dùng: "mọi SQL ... đều chứa đúng hai mốc" | **N:runs.time_use**: 1 câu của 1,5B gốc (m00317) có mốc cuối 31/10 thay cho 1/11 | Ghi ngoại lệ trong 5.7 đoạn 4; đã sửa dòng M6 và README ở M7 |
| 2 | Tái lập prompt, liên kết, dữ liệu huấn luyện tháng 9 | Plan M2: "giống từng byte" | Không còn log của lần so (chạy trong thư mục tạm của phiên làm việc) | Không đưa vào luận văn; chỉ nêu hai phép so có log: bộ đánh giá (`m3_build.log`) và câu trả lời tập phát triển (`multi.log`) |
| 3 | Liên kết lại 505 câu trên CSDL tháng 9: 504/505 cùng đích | Plan M4 | Không có file kết quả | Không đưa vào luận văn |
| 4 | Lý do mã phiên bản KB khác | — | Chỉ `property_senses.csv` khác giá trị băm | Ghi "file từ điển nghĩa thuộc tính đã được sửa sau lần sinh ngày 3/11/2026", không nêu nội dung sửa |

### Rà soát độc lập (dữ liệu hai tháng, 2026-11-22)

Một lượt rà độc lập đối chiếu các đoạn đã sửa (lệnh `diff -r sao-luu/2026-11-22/Chapter Chapter`)
với `ket-qua/nhieu_thang.json`, mã nguồn và log của nhánh `multi-month`. Mọi số trong bảng và
văn bản khớp; 10 điểm được báo, đều đã kiểm lại và sửa:

| # | Điểm báo | Kiểm lại | Đã sửa |
|---|---|---|---|
| 1 | 5.7 nói ba cấu hình gần tháng 9, nhưng KC Ch5, Ch6, Ch1, Tóm tắt nói "bốn cấu hình gần tháng 9" | 1,5B gốc 0,662 so với 0,613 | KC Ch5 "ba cấu hình ... và của 1,5B gốc cao hơn"; Ch6 "trừ 1,5B gốc cao hơn"; Ch1 "chênh không quá 0,01, trừ 1,5B gốc cao hơn 0,049"; Tóm tắt "các cấu hình có tinh chỉnh" |
| 2 | "không lỗi nào do dữ liệu tháng 10" không có file đo | Đúng (phép liên kết lại trên CSDL tháng 9 không có log, chỗ lệch #3) | Bỏ câu; thay bằng "dạng thứ hai đã gặp ở tập kiểm tra tháng 9 (Morpho, Tether Gold, Blur)" |
| 3 | "29 câu vắt tháng" trong 505 câu | 33 câu vắt tháng, 4 câu không có SQL chuẩn | "33 câu vắt tháng" |
| 4 | Câu một tháng còn sót: 3.3 đoạn 1 ("số giao dịch tháng 9"), 3.3 đoạn 6 (`token_stats` "trong tháng"), Ch4 TQ ("nơi mọi câu SQL được thực thi") | Đúng (`address_daily_calls` mọi ngày; `token_stats` 156.178 dòng hai tháng) | "theo từng ngày"; "trong dữ liệu"; "các câu SQL của các thực nghiệm chính" |
| 5 | 5.7 đoạn 1 "không thành phần nào được chỉnh sau đó" mâu thuẫn với việc thêm quy tắc xếp hạng sau khi thấy tập kiểm tra; đe doạ (iii) còn nói không có tập kiểm tra sạch thứ hai | Đúng | "không thành phần nào được chỉnh theo các kết quả này ... chứ không phải một tập kiểm tra sạch"; (iii) thêm câu về tập hai tháng |
| 6 | "các kết luận của 5.4 và 5.5 vẫn đứng" rộng hơn phép đo | Chỉ bốn cấu hình mặc định được chạy lại | Thu hẹp về bốn cấu hình mặc định; nêu rõ thí nghiệm bỏ thành phần và lượng tử hoá không chạy lại |
| 7 | PL C: "mã này cho lại đúng các câu trả lời" | `scripts/multi/test.sh` dòng 139–157 dùng prompt đã lưu | "với cùng các prompt ..., bước sinh SQL của nó cho lại đúng các câu trả lời đã chốt" |
| 8 | 4.5 (ii) "hai cài đặt độc lập" | `check_gold_addresses.py` so trên nhãn chuẩn; `benchmark/build.py` dòng 53 dùng chung `rank_window` | "Với nhãn chuẩn ...; hai bên có cài đặt xếp hạng riêng, chỉ dùng chung hàm cắt khoảng thời gian" |
| 9 | KC Ch5 và Ch6 "chép đúng khoảng thời gian" bỏ qua ngoại lệ m00317 | Đúng | "gần như luôn chép đúng" |
| 10 | "ba trong bốn mẫu đó" chỉ hai bộ ba khác nhau | Đúng (`all_data_test.worse_templates` khác `across_wrong_3b_lora`) | Câu vắt tháng nêu tên ba mẫu |
| — | Kiểm tra số block liên tục là kiểm tra mới, chạy cả với một tháng; PL C còn ghi "sáu kiểm tra" | `_verify`: kiểm tra `gap` không phụ thuộc số tháng | 4.5 "một thay đổi và một kiểm tra mới"; PL C bỏ "sáu" |

### Bỏ bảng lệnh của Phụ lục C (2026-11-22)

Tác giả thấy việc liệt kê lệnh là thừa, nên bỏ hẳn mục C.2 "Các lệnh tái lập kết quả" (Bảng C.1 cũ, đoạn tham số
`llama-server`, câu "Ba kịch bản … tự kiểm tra", vốn đã có ở mục 5.1). Bảng giá trị băm chuyển lên cuối C.1, nay là
Bảng C.1, với câu giới thiệu cũ. Mục "Môi trường và chi phí" nay là C.2. Các chỗ nhắc lệnh khác:
- C.1: "(tham số `--class-rank data` …)" thành "(mục 3.4.4)"; "bằng các lệnh ở mục C.2" thành "bằng mã trong kho";
  bỏ "bằng lệnh `fetch-labels`".
- Câu mở đầu Phụ lục C và mục 5.1 (câu cuối đoạn đầu): "trình tự lệnh" thành "giá trị băm của các file đầu vào" /
  "nơi lưu mã nguồn".
- Hai thông tin chỉ có ở đoạn tham số (bật flash attention, tắt bộ nhớ đệm prompt trên RAM vì máy hết bộ nhớ sau
  khoảng 300 câu) được viết thành câu văn ở C.2; ngữ cảnh 8.192, một luồng, mọi lớp trên GPU đã có ở mục 3.6.
PDF 110 trang, Phụ lục C ở trang 108–110, 0 lỗi, 0 overfull, `ra_soat_thuat_ngu.py --check`: 0 thuật ngữ cần sửa.
Sau đó, theo yêu cầu, mục 4.2 cũng bỏ tên công cụ: "Công cụ `draft-entities` sinh lại" thành "Công cụ sinh bản nháp
tạo lại", "Công cụ `check-entities` kiểm tra tham chiếu" thành "Bước kiểm tra rà tham chiếu". PDF vẫn 110 trang,
không trang nào ngắt khác. Rồi mục 3.7: "nạp bộ điều hợp bằng tuỳ chọn `--lora` lên đúng file `Q4_K_M`" thành
"nạp bộ điều hợp chồng lên đúng file `Q4_K_M`". PDF vẫn 110 trang, không trang nào ngắt khác; luận văn không còn
tên lệnh hay cú pháp tham số nào (chỉ còn tên phần mềm như `llama-server`, `convert_lora_to_gguf.py`).

## Cập nhật 2026-12-01: các quy tắc thêm sau khi thử câu hỏi khác mẫu

Theo yêu cầu "luận văn theo code", Chương 3 và 4 được cập nhật theo các thay đổi sau thực nghiệm (thử 38 câu hỏi
diễn đạt khác mẫu qua giao diện demo, 2026-11-29). Mọi bản ghi liên kết và prompt của bộ đánh giá (cả hai CSDL,
mọi biến thể prompt) và prompt huấn luyện được so từng byte trước và sau thay đổi: không khác dòng nào, nên số liệu
Chương 5 giữ nguyên.

| Mục | Nội dung | Nguồn |
|---|---|---|
| 3.1 đoạn cuối, 3.5.2 (v) | Trả lời ngay khi khoảng thời gian nằm hoàn toàn ngoài dữ liệu, hoặc không nhận ra tên, thuộc tính hay thời gian | `sql/prompt.py` → `abstain` |
| 3.4.2 | "năm 2024"/"in 2024" là cả năm; tháng kèm năm dài hơn nên thắng | `linking/time_expr.py` → mẫu `year` |
| 3.4.2 | Từ đơn có dấu tiếng Việt, không viết hoa toàn bộ: không là token, không là tên NIL | `linking/linker.py` → `_vietnamese_word`, `_keep_target`, `_nil_names` |
| 3.4.5 | `sent_by` → `received_by` khi mọi cụm mang địa chỉ đứng sau to/into/tới/đến/vào, không cụm nào sau from/từ, và câu chưa có `received_by` | `linking/linker.py` → `_sent_to` |
| 3.5.1, 3.5.2 (i) | Bảng chính bỏ qua nghĩa `applies_to = any` (`day`, `hour`) nếu câu còn nghĩa khác | `sql/prompt.py` → `main_table` |
| 3.5.2 | Cột thời gian `timestamp` khi bảng chính là `blocks` (thay cả trong biểu thức `day`/`hour`), hoặc câu nói "block"/"khối" (không phải "khối lượng"), không có cụm đề cập, bảng chính rỗng hoặc `transactions` | `sql/prompt.py` → `TIME_COLUMN`, `_about_blocks` |
| 4.2.3, Bảng 4.x, 3.4.5 | 159 cụm (82 vi, 74 en, 3 any); thực nghiệm chạy với 146; 13 cụm duyệt 2026-11-29 | `property_phrases.csv` → cột `lang`, ghi chú "Người dùng duyệt 2026-11-29"; `link.property_phrases` = 159 ở cả hai CSDL |

PDF 111 trang (trước 110), 0 lỗi, 0 overfull, `ra_soat_thuat_ngu.py --check`: 0 thuật ngữ cần sửa.

## Cập nhật 2026-12-05: gắn ký hiệu cho nhiều đích và cho nghĩa không có địa chỉ

Sửa khối gợi ý ngày 2026-12-02 (người dùng chọn áp dụng cho mọi nơi, kể cả khi làm đổi prompt của tập kiểm tra).
Số liệu được kiểm bằng cách dựng lại prompt từ bản ghi liên kết đã chốt bằng code trước và sau thay đổi
(cùng CSDL, cùng 165 cụm), và liên kết lại mọi câu của bộ đánh giá rồi so với bản ghi đã chốt.

| Mục | Nội dung | Nguồn |
|---|---|---|
| 3.1 đoạn cuối, 3.5.2 | Ký hiệu gộp (vd. `{E3}` = E1 ∪ E2) cho ≥2 token hoặc ≥2 thực thể/ví/contract/lớp; dòng mô tả "part of {E3}", bỏ ký hiệu riêng trừ CASE decimals khi decimals khác nhau; nhiều địa chỉ gõ sẵn thành một danh sách hằng; dòng "Several tokens: … GROUP BY token_address" khi ≥2 token và có `of_token` | `linking/linker.py` → `merged_placeholders`; `sql/prompt.py` → `evidence`, `_bind_many`, `_decimals_each` |
| 3.5.2 | Hai cách viết bị loại: `(col IN {E1} OR col IN {E2})` (mô hình bỏ ngoặc, câu chạy nhưng sai) và `IN ({E1}, {E2})` (mô hình viết `IN {E1}, {E2}`, lỗi cú pháp); thử với 3B có bộ điều hợp qua giao diện demo 2026-12-02 | docstring `_bind_many` |
| 3.5.2 | Nghĩa có `{E}` mà câu không có đích: câu xếp hạng → "no address is named: one row per <cột>, GROUP BY <cột>"; còn lại → "no filter on <cột>"; "ít nhất"/"at least" không là xếp hạng | `sql/prompt.py` → `RANKING`, `_unbound` |
| 3.1, 5.5.3 | Prompt đổi (bộ liên kết): tập kiểm tra tháng 9 có 13 câu (12 `token_top_receivers` + 1 `ambiguous_volume`, câu q00385), tập kiểm tra hai tháng có 15 câu (12 + 1 + 2 `ambiguous_times`); liên kết chuẩn tháng 9: 13 câu `token_top_receivers`. Tập phát triển (mọi biến thể) và 1.968 prompt huấn luyện: 0 câu đổi. Chỉ quy tắc "không có địa chỉ" gây ra các thay đổi này | so `data/prompts/test.predictions.prompts.jsonl`, `data/prompts-multi/test.predictions.prompts.jsonl`, `data/prompts/test.prompts.jsonl` với prompt dựng lại; so code cũ/mới trên train, dev, test cả hai CSDL |
| 3.4.5, 4.2.3, Bảng 4.x | 165 cụm (86 vi, 76 en, 3 any), 36 nghĩa; thực nghiệm chạy với 146; 19 cụm thêm sau (13 ngày 2026-11-29, 6 ngày 2026-12-02: chuyển nhiều ETH/ether, ETH/ether nhiều nhất, most ETH/ether). Liên kết lại 177 + 328 câu (tháng 9) và 177 + 328 câu (hai tháng): giống hệt bản đã chốt; không câu huấn luyện nào chứa 6 cụm mới | `property_phrases.csv`, ghi chú "Người dùng duyệt 2026-12-02"; `link.property_phrases` = 165 ở cả hai CSDL |
| 5.5.3, 6 (i) | Kết quả Chương 5 vẫn là prompt cũ; tập kiểm tra không chạy lại | — |
| (không ghi vào luận văn) | Kiểm tra app trực tiếp (check-serve, hai tháng, 2026-12-03): 92/92 câu dev của 4 mô hình giống hệt lần chạy đã chốt | — |

PDF 111 trang, 0 lỗi, 0 overfull. Bản sao trước khi sửa: `sao-luu/2026-12-05/`.
