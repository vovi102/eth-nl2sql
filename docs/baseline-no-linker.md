# Đường cơ sở không liên kết thực thể (A1, A2)

Mục đích: đo phần đóng góp của bước phân giải thực thể (bộ liên kết tra tên ra địa chỉ trong KB)
bằng cách bỏ đúng bước đó và giữ phần còn lại của đường ống. Dựng prompt bằng
`build-prompts --entities none` (A1) hoặc `--entities kb-tables` (A2); prompt mặc định
(`--entities linked`) giữ nguyên từng byte, có kiểm thử `test_default_prompts_are_unchanged`.

## Giữ gì, bỏ gì

| Thành phần | Mặc định | A1 | A2 |
|---|---|---|---|
| Cụm đề cập và loại của nó (token / thực thể, ví, lớp) | bộ liên kết | giữ | giữ |
| Nghĩa thuộc tính, bảng chính, khoảng thời gian | bộ liên kết | giữ | giữ |
| Tra cụm ra đích KB và địa chỉ (`{E1}` → địa chỉ) | bộ liên kết | bỏ | mô hình tự tra trong bảng `link.*` |
| Mô tả đích (tên KB, số địa chỉ, decimals, thành viên lớp, tập mở) | có | bỏ | bỏ |
| Từ chối câu NIL | có | không (không tra thì không biết NIL) | không |
| Từ chối nghĩa không hỗ trợ, thời gian ngoài dữ liệu | có | có | có |

Hai đường cơ sở vẫn dùng **ranh giới cụm, loại và nghĩa** do bộ liên kết đưa ra; chúng chỉ bỏ
bước phân giải ra đích KB. Vì vậy:

- Phần được đo là đóng góp của bước phân giải (B3–B4 phần chọn đích và địa chỉ). Nó không bao
  gồm bước tìm cụm.
- Đường cơ sở được lợi từ loại do bộ liên kết gán. Ví dụ, nó biết một cụm là token nên lọc trên
  `token_address`. Nó cũng chịu lỗi của bộ liên kết, ví dụ cụm "1" bị gán nhầm là token.

Trong evidence, một tên được viết là `<addresses of "...">`. Decimals của token được viết là
`POWER(10, <decimals of "...">)`. Lớp được viết kèm quy ước xếp hạng,
`<addresses of the top 5 members of "..." by calls ...>`, vì đây là quy ước của bộ đánh giá chứ
không phải tri thức về thực thể. Một cụm NIL thành một tên như các tên khác:
- có dòng riêng `-- "X": a name in the question`;
- không gộp với tên khác;
- chỉ điền vào bộ lọc địa chỉ khi không có tên nào khác điền.

## A2: quy ước của KB

Đáp án chuẩn dùng bốn quy ước của KB:
- tập địa chỉ của một thực thể gồm cả các thực thể con, qua `parent_id` và `canonical_id`;
- thành viên của một lớp được gộp lên tổ tiên cao nhất có cùng lớp; nhóm chỉ tính các địa chỉ có
  lớp đó; hợp đồng token bị loại; xếp hạng theo số lần được gọi, hoà thì theo id;
- một tên mà nhiều token cùng mang chỉ token có nhiều địa chỉ gọi nhất (`link.token_stats.callers`),
  như tiên nghiệm của bộ liên kết (11/11 cụm token trùng tên của dev và test; không cặp nào hoà số
  callers, nên quy tắc không cần cách phá hoà);
- trong bộ lọc `from_address` hay `to_address`, một tên chỉ thực thể hoặc ví; trong bộ lọc
  `token_address`, chỉ token. Quy ước này quyết định tên vừa là thực thể vừa là token (Tether, Morpho,
  Chainlink...): đáp án chuẩn theo nó ở 49/49 cụm như vậy có câu SQL trong dev và test (34 thực thể trong
  `to_address`, 15 token trong `token_address`).

Nếu không nêu các quy ước này, A2 không thể khớp đáp án ngay cả khi tra tên đúng (phản biện
20/12/2026: 10/50 cụm thực thể và 28/28 cụm lớp trên dev bị lệch; phản biện 22/12/2026: cụm token trùng
tên như CONDO, DAI, Quant, và tên vừa là thực thể vừa là token trong bộ lọc địa chỉ như Tether, Morpho:
tra theo loại token cho 1 địa chỉ thay vì 9–56). Vì vậy prompt hệ thống của A2 nêu đủ cả bốn. Ví có tên
không cần quy ước riêng: `link.entity_aliases.target_id` của một ví là chính địa chỉ, như DDL ghi.

Kiểm thử `test_the_a2_conventions_give_the_gold_addresses` viết một câu SQL cho mỗi loại tên (thực
thể, lớp, token, ví) chỉ dựa trên lời các quy tắc A2, và các câu này cho đúng đích của đáp án. Thực thể,
token và ví được tra từ chính cụm trong câu (`alias_norm`). Lớp được tra từ mã lớp của đáp án, vì cụm
trong câu là "top 3 bridges" hay "5 giao thức cho vay lớn nhất", không trùng tên nào trong
`entity_aliases`: bỏ "top N" và số nhiều để ra tên lớp là việc của mô hình.
- dev hai tháng: 179/179 (50 thực thể, 28 lớp, 60 token, 41 ví);
- kiểm một lần trên test (chỉ đáp án chuẩn, không có dự đoán): 278/278 (102, 42, 87, 47).

Các dòng ví dụ của bảng `link.*` lấy từ những tên không xuất hiện trong câu hỏi nào của hai bộ đánh
giá (Deribit, Uphold, StarkNet Token, Gala, cex). Kiểm thử
`test_kb_examples_name_nothing_the_benchmarks_ask_about` kiểm điều này.

## Đọc kết quả

- Chỉ chạy với mô hình giai đoạn 1 (3B Q4_K_M, không LoRA). Bộ điều hợp LoRA được huấn luyện trên
  định dạng ký hiệu giữ chỗ.
- So sánh trên 296 câu trả lời được của tập kiểm tra hai tháng. 32 câu không trả lời được (NIL
  theo nhãn chuẩn hoặc không hỗ trợ) được báo riêng: đường cơ sở sinh SQL cho các câu NIL, nên các
  câu này tính là `wrong_decision`.
- Báo cáo theo loại cụm (token, thực thể, ví, lớp, không có tên). A1 không có bảng nào chứa tên
  thực thể, ví hay lớp, nên với các loại đó A1 là cận dưới. A2 là đường cơ sở thực sự.
- Báo thêm bản bỏ 15 câu kiểm tra có prompt mặc định đổi sau ngày 2–3/12/2026. Kết quả mặc định
  0,771 đã lưu được chạy với prompt cũ của 15 câu đó.
- evaluate-sql chấm câu SQL của đường cơ sở mà không thay địa chỉ cho ký hiệu giữ chỗ. Nó đọc chế
  độ từ `*.meta.json` của lần chạy, từ chối chấm nếu thiếu file này, và ghi
  `placeholder_addresses` vào báo cáo.

## Khoá cấu hình

Khoá lúc 2026-12-22 01:34 (giờ máy, +07), sau khi chạy dev và trước mọi lần chạy trên tập kiểm tra. Hai
lần khoá trước bị huỷ sau phản biện việc 09, đều vì A2 thiếu quy ước của KB:
- 2026-12-21 23:52: thiếu quy ước token trùng tên; giới hạn 512 token cũng cắt mất câu trả lời đúng của
  A2 (câu SQL lấy thành viên lớp viết theo quy tắc đã dài 370 token; câu lớp cộng token khoảng 547);
- 2026-12-22 01:03: thiếu quy ước tên vừa là thực thể vừa là token trong bộ lọc địa chỉ.

Từ đây không sửa câu chữ quy tắc, bảng hay cột KB, cách dựng khối
gợi ý của A1/A2, tham số sinh, cũng như hệ thống chính. Nếu buộc phải sửa vì lỗi đường ống thì dựng lại
prompt, chạy lại dev, ghi lý do ở đây và khoá lại **trước** khi chạy tập kiểm tra.

Cấu hình:
- Câu chữ quy tắc: `BASELINE_RULES` trong `src/eth_nl2sql/sql/prompt.py` (SHA256 của file
  `620e75a5a5e13b2b7ce852ecf7c67f7f02e6ce79355b12328d09f5d291cbfcec`).
- Bảng KB của A2 (`KB_TABLES`, hai dòng ví dụ mỗi bảng, lấy từ CSDL hai tháng):
  - `link.entity_aliases`: alias, alias_norm, target_type, target_id;
  - `link.entities`: entity_id, canonical_id, name, parent_id, kind, classes, address_set;
  - `link.entity_addresses`: entity_id, canonical_id, address, name_tag, classes, is_contract;
  - `link.entity_classes`: class_id, name_en, name_vi;
  - `link.token_stats`: address, symbol, name, decimals, callers, calls, transfers.
- Dựng prompt từ bản ghi liên kết đã lưu (`data/linking-multi/{dev,test}.predictions.jsonl`), CSDL
  `data/db/ethereum_2026-09_2026-10.duckdb`, `--class-rank` mặc định (question), như lần chạy hai tháng.
- Mô hình: Qwen2.5-Coder-3B-Instruct Q4_K_M, không bộ điều hợp; llama-server b12032, ngữ cảnh 8.192,
  `-ngl 99 -fa on -np 1 --cache-ram 0`, như `scripts/multi/test.sh`. Tiền tố cố định do `generate-sql`
  tính trên chính file prompt (dev: A1 4.200 token, A2 5.495 token).
- `generate-sql --max-tokens 1024` (hệ thống chính: 512). Đường cơ sở phải tự viết truy vấn tra địa chỉ
  nên câu trả lời dài hơn; luận văn phải nêu khác biệt này. Nhiệt độ 0, seed 0, hỏi lại tối đa một lần
  như hệ thống chính. Lần hỏi lại dài nhất có thể: prompt 5.777 + câu trả lời đầu 1.024 + lỗi và lời
  nhắc (đo được tối đa 60 token) + câu trả lời hỏi lại 1.024, khoảng 7.890, vẫn dưới 8.192 (trên dev,
  lượt dài nhất là 7.793 token); nếu không đủ chỗ, `generate-sql` bỏ lượt hỏi lại chứ không tràn ngữ cảnh.

SHA256 của file prompt:

| File (`data/prompts-multi/`) | SHA256 |
|---|---|
| `dev.predictions.prompts.no-entities.jsonl` | `0d65b26b163a116a04136f9d04c16da32d0256ac4b76bc57813f7ba8dea2396a` |
| `dev.predictions.prompts.kb-tables.jsonl` | `1a905bb72d50fef6aeb4d1d84d33a260de408c1811e2dfeb3ff71b52e57f0970` |
| `test.predictions.prompts.no-entities.jsonl` | `425be542f6a047e1cb001325ec7faf2b889d83d09b1b1d11c97a333483a8e132` |
| `test.predictions.prompts.kb-tables.jsonl` | `2a59f87744670a58021e6644ee010df046df681356fa8bde7fb7eb707093df9c` |

Prompt test được dựng lúc khoá; chưa chạy mô hình nào trên chúng. Prompt A1 không đổi so với lần khoá
trước (cùng SHA256).

### Kết quả dev (3B, giai đoạn 1; việc 09)

Độ dài (token, `count-prompt-tokens --max-tokens 1024`; giới hạn 7.168), 169 prompt SQL ở dev và 312 ở
test cho mỗi bản (đường cơ sở không từ chối câu NIL; hệ thống chính có 158 prompt SQL ở dev):

| | dev | test |
|---|---|---|
| A1 | 4.260–4.452 | 4.252–4.482 |
| A2 | 5.555–5.747 | 5.547–5.777 |

| Cấu hình | 177 câu | 161 câu trả lời được |
|---|---|---|
| Hệ thống chính | 161 (0,910) | 145 (0,901) |
| A1 | 33 (0,186) | 25 (0,155) |
| A2 | 39 (0,220) | 31 (0,193) |

Các lần chạy trước khi khoá được giữ ở `data/predictions/baseline/dev-history/`:
- `max-tokens-512/` (giới hạn 512, chưa có hai quy ước mới): A1 33/177, A2 42/177;
- `before-filter-rule/` (1.024 token, chưa có quy ước bộ lọc địa chỉ): A2 40/177.

A1 không đổi prompt nên cho cùng câu SQL cuối ở 174/177 câu; 3 câu còn lại vẫn sai, vì mô hình lặp truy
vấn lồng nhau tới hết 1.024 token. Prompt hệ thống của A2 đổi ở mỗi lần nên mô hình viết khác ở nhiều câu
(94 câu giữa lần 512 và `before-filter-rule`, 104 câu giữa lần đó và lần khoá). Các câu đổi từ đúng sang
sai đều do mô hình: m00083 tra `entity_aliases` với cột bịa; m00010 lấy `canonical_id` thay cho địa chỉ
và lọc nhầm `from_address`; m00081 bịa cột `entity_aliases.address`. m00156 sai ở lần
`before-filter-rule` (`LIMIT 1`) và đúng lại ở lần khoá. Với 5 câu dev có tên vừa là thực thể vừa là token
trong bộ lọc địa chỉ (m00021, m00028, m00029, m00035, m00042), mô hình không đi qua `token_stats` hay
`target_type`; chỉ m00028 đúng.

Rà lỗi (đọc hết các câu sai của cả hai bản; phản biện độc lập chạy lại cả 177 câu của lần 512 token):
không có lỗi đường ống. Các lỗi đều do mô hình:
- A1: cột bịa (`contracts.symbol`) và địa chỉ bịa (`0x000…0` cho ví có tên). 9 câu SQLGlot không đọc
  được: 4 câu chép nguyên `<addresses of "...">` (m00077, m00084, m00091, m00093), 3 câu bị cắt ở 1.024
  token khi mô hình lặp truy vấn lồng nhau (m00097, m00101, m00107), 2 câu ngoặc lệch (m00061, m00130).
- A2: đọc được bảng `link` (9 câu đúng có dùng `link.*`), nhưng mô hình thường đoán `canonical_id =
  'coinspot-21'` thay vì tra `link.entity_aliases` (DDL ghi rõ `target_id` của một ví là chính địa chỉ),
  bịa cột (`entity_aliases.address`, `t.decimals`) hoặc gắn tiền tố `link.` cho bảng chính
  (`link.tokens_latest`). 45 truy vấn có dùng `entity_aliases`, không câu nào đúng: 39 lỗi thực thi vì
  cột hay bảng bịa, 5 sai kết quả, 1 bị cắt ở 1.024 token. 3 câu SQLGlot không đọc được: 2 bị cắt ở
  1.024 token khi mô hình lặp (m00101, m00122), 1 ngoặc lệch (m00126).

Một điểm yếu có sẵn của bộ kiểm SQL, chung cho mọi cấu hình nên không sửa riêng cho đường cơ sở:
`extract_sql` chỉ bỏ `;` ở cuối, nên câu `SELECT …; -- chú thích` bị coi là `not_a_query` dù DuckDB chạy
được (`src/eth_nl2sql/sql/execution.py`, `extract_sql` và `check`). Trên dev chỉ gặp ở A1 m00057, câu này
vẫn lỗi khi chạy (cột `decimals_int` không có), nên EX không đổi.

Log của llama-server: `data/predictions/baseline/server-3b.dev-kb-tables.log` là log của lần chạy A2
đang khoá (1 lần nạp mô hình, 415 lượt sinh, không lượt nào bị cắt ngữ cảnh). Log của lần chạy A1
(2026-12-22 00:18) bị lần chạy sau ghi đè; số liệu của A1 lấy từ file meta và file dự đoán. Lần chạy tập
kiểm tra ghi log riêng cho mỗi bản.

Thời gian trên GTX 1650 (`wall_seconds` trong file meta của lần chạy): sinh A1 1.305 s, A2 1.089 s cho 177
câu dev; chấm khoảng 250 s mỗi bản. Ước lượng cho tập kiểm tra (328 câu, 312 prompt SQL): A1 khoảng
40 phút, A2 khoảng 34 phút, chấm khoảng 8 phút mỗi bản, tổng khoảng 1,5 giờ. Chưa chạy 1,5B (đường cơ sở
chỉ dùng 3B giai đoạn 1).
