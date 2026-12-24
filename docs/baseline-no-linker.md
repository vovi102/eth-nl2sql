# Đường cơ sở không liên kết thực thể (A1, A2, A3)

Mục đích: đo phần đóng góp của bước phân giải thực thể (bộ liên kết tra tên ra địa chỉ trong KB)
bằng cách bỏ đúng bước đó và giữ phần còn lại của đường ống. Dựng prompt bằng
`build-prompts --entities none` (A1), `--entities kb-tables` (A2) hoặc `--entities retrieved` (A3);
prompt mặc định
(`--entities linked`) giữ nguyên từng byte, có kiểm thử `test_default_prompts_are_unchanged`.

## Giữ gì, bỏ gì

| Thành phần | Mặc định | A1 | A2 | A3 |
|---|---|---|---|---|
| Cụm đề cập và loại của nó (token / thực thể, ví, lớp) | bộ liên kết | giữ | giữ | giữ |
| Nghĩa thuộc tính, bảng chính, khoảng thời gian | bộ liên kết | giữ | giữ | giữ |
| Tra cụm ra đích KB và địa chỉ (`{E1}` → địa chỉ) | bộ liên kết | bỏ | mô hình tự tra trong bảng `link.*` | như A2, thêm khối Candidates (so khớp chuỗi) |
| Mô tả đích (tên KB, số địa chỉ, decimals, thành viên lớp, tập mở) | có | bỏ | bỏ | bỏ |
| Từ chối câu NIL | có | không (không tra thì không biết NIL) | không | không |
| Từ chối nghĩa không hỗ trợ, thời gian ngoài dữ liệu | có | có | có | có |

Ba đường cơ sở vẫn dùng **ranh giới cụm, loại và nghĩa** do bộ liên kết đưa ra; chúng chỉ bỏ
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

## A3: truy hồi bằng so khớp chuỗi (kiểu CodeS, CHESS)

A3 là A2 cộng một khối `### Candidates` đặt sau Evidence và một dòng quy tắc (`CANDIDATES_RULE`): các
ứng viên là tên trong KB trông giống chữ của câu hỏi, tìm bằng so khớp chuỗi, nên có thể sai hoặc
thiếu, và phải kiểm lại trong bảng KB. Đây là phần truy hồi giá trị của CodeS và CHESS đặt vào cùng
đường ống: tìm giá trị CSDL giống chữ trong câu rồi đưa vào prompt. Mã ở `src/eth_nl2sql/sql/retrieval.py`.

Cách dựng (`Retriever`):
- Chỉ mục gồm mọi `alias_norm` của `link.entity_aliases` (thực thể, ví, lớp, token) và mọi symbol, tên
  của `link.token_stats`: 186.577 tên, 185.384 tên dài từ 3 ký tự trở lên được so khớp mờ.
- Với mỗi n-gram 1–5 từ của câu hỏi (từ và dạng chuẩn của B1, `tokenize`):
  - khớp đúng một tên thì tên đó là ứng viên, điểm 100;
  - như phép tra đúng của bộ liên kết, bí danh lớp cũng khớp với các từ đã đưa về số ít (`singular`:
    "bridges" → bridge, "L2s" → l2); phép khớp này cũng hiện là `exact`;
  - thêm 5 tên gần nhất theo `rapidfuzz.fuzz.ratio`, ngưỡng 80 (n-gram từ 3 ký tự). Khớp mờ chạy cả
    khi đã khớp đúng: "bridges" vừa là một token vừa phải ra lớp bridge.
- Bộ lọc duy nhất là danh sách hư từ tiếng Anh và tiếng Việt (`FUNCTION_WORDS`):
  - n-gram chỉ gồm hư từ hoặc chỉ gồm chữ số thì không tra;
  - n-gram có hư từ ở đầu hay cuối thì chỉ tra đúng, không tra mờ, như bộ liên kết ("the mixer" là
    bí danh của Tornado Cash, "chợ NFT", "cho vay" là bí danh lớp).
- Không dùng `STOPWORDS` của bộ liên kết, vì danh sách đó chứa tên trong miền (safe, blur, curve, sky,
  maker). `FUNCTION_WORDS` không chứa tên nhiều từ hay tên thực thể nào. Có 8 tên token một từ trùng hư
  từ (ai, cho, in, la, now, on, they, up): A3 không bao giờ tìm riêng các tên này; không cụm nào của dev
  và test là một trong số đó.
- Mỗi tên giữ lần khớp tốt nhất. Xếp theo điểm, rồi theo số từ của câu được phủ (dài trước), rồi theo
  số đích cùng tên (ít trước, như IDF), rồi theo tên; giữ 10 tên.
- Mỗi dòng hiện tối đa 3 đích theo thứ tự (loại, id): address, class, entity, token. Số đích còn lại
  ghi là `and N more with this name`. Ví dụ:
  `-- "USD Coin" ~ "usd coin" (exact): token 0x…, 0x…, 0x…; and 1,393 more with this name`.

Những gì bộ liên kết có mà A3 không có: tiên nghiệm hoạt động (số địa chỉ gọi), gợi ý loại, từ chỉ loại,
NIL. Với một tên nhiều token cùng mang, các đích hiện ra là các id đầu tiên, không phải token thật;
mô hình phải dùng quy ước "nhiều địa chỉ gọi nhất" của A2 (`link.token_stats.callers`).

A3 chỉ thay bước **phân giải** (tra cụm ra đích KB), không thay cả bộ liên kết. Qua khối Evidence của A2,
A3 vẫn nhận từ bộ liên kết:
- ranh giới và loại của cụm;
- cột lọc của một tên (token hay địa chỉ);
- số N và cửa sổ xếp hạng của câu lớp (`<addresses of the top 4 members of "..." by calls ...>`);
- lỗi cụm của bộ liên kết (m00112: "Ondo" thành thực thể, "SPDR S&P 500 ETF" và "Tokenized" thành tên);
- các quyết định từ chối (nghĩa không hỗ trợ, thời gian ngoài dữ liệu).
Luận văn phải nêu A3 là "bỏ bước phân giải, thay bằng truy hồi chuỗi", không phải "không có bộ liên kết".

Kích thước khối: 10 tên × 3 đích. Với 5 đích, 10 prompt dev vượt 7.168 token (tối đa 7.333). Với 3 đích,
prompt dev dài 6.326–6.856 token (A2: 5.555–5.747), nên lượt hỏi lại còn khoảng 300–800 token cho câu trả
lời đầu và lời lỗi. Một lượt hỏi lại không đủ chỗ thì không gửi; `generate-sql` ghi `repair_skipped` cho
câu đó và đếm trong `summary` của file meta. Đích đúng trong số đích hiện ra: 3 đích 138/179, 2 đích
132/179, 5 đích 143/179 (đo trước khi sửa hư từ và số nhiều).

Độ phủ trên dev hai tháng (179 cụm có đích KB, không tính 12 địa chỉ viết sẵn):
- đích đúng có trong khối: 178/179. Cụm thiếu duy nhất là tên 7 từ "SPDR S&P 500 ETF (Ondo Tokenized)"
  của m00112, dài hơn giới hạn 5 từ (bộ liên kết cũng giới hạn 5 từ);
- đích đúng nằm trong các đích hiện ra: 143/179 (thực thể 50/50, ví 41/41, lớp 28/28, token 24/60). Các
  token còn lại có tên nhiều token cùng mang.

Giới hạn:
- Mọi khớp đúng xếp trên mọi khớp mờ, và nhiều từ thường của câu hỏi là tên token ("receive", "top",
  "October", "many"). Tiêu chí "ít đích trước" đặt tên bị chép nhiều nhất (USDT, ETH, "USD Coin") cuối
  trong các khớp đúng một từ. Trên dev không đích token nào bị mất vì giới hạn 10 tên, nhưng một câu dài
  có thể đẩy tên như vậy ra ngoài. Xếp theo tần suất sẽ là một tiên nghiệm, nên không dùng.
- Thứ tự (loại, id) đặt đích không phải token lên trước. Ở dev, với 4/35 token đúng bị ẩn, mọi dòng chứa
  token đó đều có đích không phải token chiếm chỗ (tên vừa là thực thể vừa là token). Xếp chỉ theo id thì
  chỉ hiện thêm 1 token đúng (m00060, Paxos Gold), nên ảnh hưởng nhỏ.
- File meta của prompt ghi các hằng số, phiên bản rapidfuzz, SHA256 của `FUNCTION_WORDS`, số tên và
  SHA256 của chỉ mục (`index_sha256`, phủ cả `token_stats` của CSDL).

Phản biện (hai vòng) đã sửa: hư từ ở rìa chặn bí danh nhiều từ đúng ("the mixer", "chợ NFT"), thiếu đưa
về số ít cho lớp (5/6 cụm thiếu ở dev là "bridges", "L2s"), ghi lượt hỏi lại không đủ chỗ, và ghi đủ dữ
liệu tái lập vào file meta. Lần chạy dev trước khi sửa bị dừng giữa chừng và không giữ lại.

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

Khoá A1/A2 lúc 2026-12-22 01:34 (giờ máy, +07), sau khi chạy dev và trước mọi lần chạy trên tập kiểm tra.
Khoá lại lúc 2026-12-23 23:40 khi thêm A3 (việc 12, xem cuối mục này); prompt A1/A2 không đổi. Hai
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
| `dev.predictions.prompts.retrieved.jsonl` | `29ab46722d422be21bf104c2acac49d5def8f0e561ac1360da868afc9f6aba69` |
| `test.predictions.prompts.retrieved.jsonl` | `313d5e63b89ea3ee4030417c3d14a699899e936ed07d0bc0058babbac2f0fa2e` |

Prompt test được dựng lúc khoá; chưa chạy mô hình nào trên chúng. Prompt A1 không đổi so với lần khoá
trước (cùng SHA256).

Khoá lại khi thêm A3 (2026-12-23 23:40):
- `prompt.py` đổi vì thêm chế độ `retrieved` (SHA256 mới
  `13cafa856bf3ca20909563b9cc2371060964a79fb2cbba4541eebc3db708fa01`); thêm
  `src/eth_nl2sql/sql/retrieval.py` (`63ee1229ee69975675e18c6cec33b20dfde8339722442341421d040b84d01749`).
- `generation.py` chỉ thêm việc ghi `repair_skipped` (lượt hỏi lại không đủ chỗ) và đếm nó trong
  `summary`; cách sinh không đổi.
- Prompt A1/A2 dev và test giữ nguyên SHA256 ở bảng trên. Kiểm thử `test_baseline_prompts_are_unchanged`
  dựng lại prompt A1/A2 dev và so từng bản ghi với file đã lưu.
- A3 dùng cùng mô hình, máy chủ và tham số sinh như A1/A2 (`--max-tokens 1024`). Tiền tố cố định của A3
  dev là 5.538 token (khối Candidates nằm sau Schema nên không thuộc tiền tố). Lượt dài nhất trên dev là
  7.740 token.

### Kết quả dev (3B, giai đoạn 1; việc 09 và 12)

Độ dài (token, `count-prompt-tokens --max-tokens 1024`; giới hạn 7.168), 169 prompt SQL ở dev và 312 ở
test cho mỗi bản (đường cơ sở không từ chối câu NIL; hệ thống chính có 158 prompt SQL ở dev):

| | dev | test |
|---|---|---|
| A1 | 4.260–4.452 | 4.252–4.482 |
| A2 | 5.555–5.747 | 5.547–5.777 |
| A3 | 6.326–6.856 | 6.260–6.820 |

| Cấu hình | 177 câu | 161 câu trả lời được |
|---|---|---|
| Hệ thống chính | 161 (0,910) | 145 (0,901) |
| A1 | 33 (0,186) | 25 (0,155) |
| A2 | 39 (0,220) | 31 (0,193) |
| A3 | 52 (0,294) | 44 (0,273) |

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

### Kết quả dev của A3 (việc 12)

Lần chạy 2026-12-23 22:43, `data/predictions/baseline/dev.predictions.prompts.retrieved.*`; log
`dev.retrieved.3b.log`. A3 đúng 52/177 (A2: 39). 15 câu A3 đúng mà A2 sai; 2 câu A2 đúng mà A3 sai
(m00002, m00003: A3 tra `entity_aliases.address`, một cột không có). Theo nhóm (A3 / A2):

| Nhóm | A3 | A2 |
|---|---|---|
| thực thể | 12/42 | 9/42 |
| ví | 6/26 | 0/26 |
| token | 2/26 | 0/26 |
| lớp | 0/28 | 0/28 |
| mơ hồ | 1/15 | 0/15 |
| không có tên | 23/24 | 22/24 |
| không hỗ trợ | 8/8 | 8/8 |
| NIL | 0/8 | 0/8 |

Tên mà nhiều token cùng mang (bước 5 của việc 12): 54 cụm token của dev có tên dùng chung, tức tên chuẩn
hoá ứng với từ 2 địa chỉ trở lên trong `tokens_by_norm` (2 đến 1.832 token mỗi tên; "Tether USD" có
1.832). Bộ liên kết chọn đúng token 52/54 nhờ tiên nghiệm; hệ thống chính đúng 42/54 câu. A2 đúng 0/54 và
A3 đúng 1/54 (m00074). Không câu nào của A2 hay A3 dùng `token_stats.callers` như quy ước "nhiều địa chỉ gọi
nhất" đã nêu trong quy tắc. Trong 54 câu này, 23 truy vấn A3 chép địa chỉ từ khối Candidates, 7 truy vấn có
địa chỉ token đúng và 1 truy vấn đúng kết quả. Trên cả 169 câu SQL, A3 chép địa chỉ từ khối Candidates vào
45 truy vấn, 25 truy vấn có địa chỉ đúng của đáp án (token, ví hay địa chỉ của thực thể), 9 truy vấn đúng.

Kết luận, với mô hình 3B: tìm thấy tên không phải chỗ nghẽn (178/179 đích đúng có trong khối; thực thể
50/50 và lớp 28/28 hiện ra, nhưng chỉ 12/42 câu thực thể và 0/28 câu lớp đúng). Phần bộ liên kết đóng góp
gồm (a) chọn đích giữa các tên dùng chung (token: 52/54 so với 1/54) và (b) đưa sẵn tập địa chỉ (cây thực
thể, thành viên lớp) qua `{E1}` để mô hình không phải tự viết truy vấn tra KB. Ngoài nhóm token, (b) là
phần lớn hơn: lỗi hàng đầu của A2 và A3 là cột bịa trên bảng `link.*`.

Rà lỗi (đọc hết các lỗi thực thi, so các câu A2/A3 lệch nhau): không có lỗi đường ống. 80 câu lỗi thực
thi đều do mô hình:
- cột không có: `address` 36 câu (thường tra `entity_aliases.address`; A2 cũng có 29 lỗi kiểu này, nên
  không do định dạng khối Candidates), `decimals` 12, `entity_id` 10, `block_timestamp` 6, `address_norm`
  3, mỗi loại 1 câu: `canonical_id`, `value`, `amount`, `classes`, `name_en`;
- 3 câu dùng `link.token_stats.calls` trong `ORDER BY` mà không nối bảng;
- 2 câu đặt hàm gộp trong `WHERE`, 2 câu gọi bảng `tokens`/`tokens_latest` không có, 1 câu
  `power(BIGINT, VARCHAR)`.
Ngoài 80 câu đó: 2 câu SQLGlot không đọc được (câu trả lời lặp tới 1.024 token: m00105 lặp 'GRT', m00109
lặp truy vấn con), 1 câu quá thời gian. 3 câu bỏ lượt hỏi lại vì không đủ chỗ
(m00099, m00105, m00109: lượt hỏi lại cần 7.408–7.561 token + 1.024); `summary.repair_skipped` = 3. Đây là
bất lợi riêng của A3: cả ba câu đều là câu lớp có câu trả lời đầu chạm giới hạn 1.024 token, và với prompt dài
như A2 (khoảng 5.700 token) thì lượt hỏi lại vừa. Ảnh hưởng lên EX gần như bằng 0 (câu lớp 0/28 ở cả A2 và
A3; lượt hỏi lại của A3 chỉ chạy được 4/84).
Câu lớp vẫn 0/28: mô hình tìm đúng mã lớp (lớp hiện ra ở cả 28 câu) nhưng không viết được truy vấn gộp
thành viên theo quy ước.

Log của llama-server: `server-3b.dev-retrieved.log` chứa cả lần chạy trước khi sửa theo phản biện (bị
dừng giữa chừng) và lần chạy này: 541 lượt sinh của cả hai lần, không lượt nào bị cắt ngữ cảnh. Lần chạy này có 253 lượt
(169 lượt đầu, 84 lượt hỏi lại).

Thời gian: sinh A3 2.479 s cho 177 câu dev (14,3 s mỗi câu, A2 6,2 s), chủ yếu vì phần prompt
không nằm trong bộ nhớ đệm dài hơn: trung bình mỗi lượt 696 token phải tính so với 120 ở A2 (prompt A3 dài
hơn A2 804–1.228 token). Câu trả lời chỉ dài hơn khoảng 11% (157 so với 142 token mỗi lượt). Ước lượng tập kiểm tra: A3 khoảng 75 phút; cả
ba bản kể cả chấm khoảng 3 giờ.

## Việc 10: dự đăng ký

Ghi lúc 2026-12-24 00:02 (+07), trước mọi lần chạy mô hình trên prompt test của A1, A2, A3; khi ghi
chưa có file dự đoán test nào của đường cơ sở. Mục này không sửa sau khi có số; nếu phải sửa thì ghi
thêm bên dưới, có giờ và lý do.

Dữ liệu và tập câu:
- Mỗi bản A1, A2, A3 chạy đúng một lần trên tập kiểm tra hai tháng (328 câu) bằng
  `scripts/baseline/test.sh`, cấu hình ở mục "Khoá cấu hình". Hệ thống chính không chạy lại; kết quả của
  nó là file đã lưu `data/predictions/multi/test.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.ex-details.jsonl`
  (0,771 trên 328 câu).
- Tập so sánh chính: 296 câu trả lời được (`gold_sql` khác rỗng; 22 mẫu). Tập kiểm độ vững: 281 câu, bỏ
  15 câu có prompt mặc định đổi sau ngày 2–3/12 (`CHANGED_AFTER_DEC_2` trong `kiem_dinh_theo_mau.py`).
  32 câu không trả lời được báo riêng, không đưa vào phép kiểm.

Phép kiểm:
- Kiểm định chính: hoán vị đảo dấu chính xác theo mẫu (`p_hoan_vi` của `kiem_dinh_theo_mau.py`), hai
  phía, α = 0,05. McNemar chính xác theo câu, khoảng tin cậy bootstrap theo mẫu, kiểm định dấu và
  Durkalski chỉ để đối chiếu.
- Bốn phép so sánh chính: mặc định → A2, mặc định → A3, A2 → A3, A1 → A2. Kết luận dựa trên p hoán vị
  đã hiệu chỉnh Holm trên bốn phép này (tập 296 câu); p chưa hiệu chỉnh cũng được báo. Lý do chọn Holm:
  có bốn kết luận rút ra cùng lúc, và Holm không cần giả định về tương quan giữa các phép kiểm.
  Mặc định → A1 và mọi phép tính theo nhóm hay theo mẫu gần/xa là phân tích phụ, chỉ mô tả.

Cách đọc kết quả (ΔEX = EX của bản sau trừ bản trước, trên 296 câu):
1. Một đường cơ sở **thấp hơn hệ thống chính rõ rệt** khi ΔEX < 0, p Holm < 0,05 trên 296 câu, và trên
   281 câu ΔEX vẫn < 0 với p hoán vị < 0,05. Khi đó kết quả là bằng chứng cho bước phân giải thực thể
   (tra cụm ra đích KB và tập địa chỉ), không phải cho cả bộ liên kết: đường cơ sở vẫn nhận cụm, loại và
   nghĩa từ bộ liên kết.
2. A2 hoặc A3 **gần hệ thống chính** khi ΔEX ≥ −0,05 (khoảng 15 câu trên 296). Khi đó kết luận phải đổi
   thành: phần quyết định là quy ước trong khối gợi ý (A2) hoặc truy hồi chuỗi (A3), không phải bước phân
   giải; báo đúng như vậy. Ngưỡng 5 điểm lớn hơn mức thay đổi không có ý nghĩa theo mẫu đã gặp giữa các
   cấu hình của hệ thống chính (ví dụ 3B GĐ1 → GĐ2 trên 328 câu kiểm tra hai tháng: 0,771 → 0,808,
   ΔEX 0,037, p hoán vị 0,41).
3. Các trường hợp còn lại (ΔEX < −0,05 nhưng không đạt điều kiện 1, hoặc 296 và 281 câu cho kết luận
   khác nhau) được báo là **không kết luận được**, không coi là bằng chứng cho bên nào.
4. A1 → A2 và A2 → A3: p Holm < 0,05 với ΔEX > 0 nghĩa là thêm bảng KB (A2) hoặc khối truy hồi (A3) giúp
   có ý nghĩa; không đạt thì báo "không có bằng chứng" thêm thành phần đó giúp, không báo là "không giúp".
   ΔEX < 0 có ý nghĩa thì báo là làm hại.

Dự đoán từ dev (để đối chiếu, không ràng buộc): A1 ≤ A2 ≤ A3, cả ba thấp hơn hệ thống chính nhiều (dev
trả lời được: 0,155, 0,193, 0,273 so với 0,901); nhóm lớp gần 0 ở cả ba bản; nhóm token gần 0 ở A2 và A3
vì tên dùng chung; nhóm không có tên gần hệ thống chính.

Dừng và báo, không tự sửa rồi chạy lại, nếu gặp lỗi đường ống làm sai kết quả: ví dụ prompt hay file
liên kết không phải bản đã khoá, bộ chấm thay địa chỉ cho ký hiệu giữ chỗ ở câu SQL của đường cơ sở,
lượt sinh bị cắt ngữ cảnh, hay số câu, mã câu của file dự đoán không khớp tập kiểm tra. Lỗi máy (server
chết, mất điện) thì chỉ chạy tiếp hoặc chạy lại đúng bản đó và ghi lý do ở đây.

## Việc 10: kết quả tập kiểm tra

### Lần chạy

`scripts/baseline/test.sh`, một lần duy nhất, bắt đầu 2026-12-24 00:16:14 và kết thúc 02:50:15 (154 phút),
không lỗi máy, không chạy lại bản nào. Trước đó script được gọi thử nhiều lần (00:08–00:15): `--check`,
tham số sai, và `--rerun-after-crash` khi không có gì để chạy lại. Các lần này đều dừng ở phần kiểm điều
kiện, không gọi mô hình. Log ở `data/predictions/baseline/test.log`, tóm tắt kiểm tra ở
`test.summary.json`.

| Bản | Sinh | Chấm xong | Thời gian sinh | Giây mỗi câu (`seconds_per_question`) | Lượt sinh (log server) | Lượt dài nhất |
|---|---|---|---|---|---|---|
| A1 | 00:16:25–00:50:45 | 01:01:59 | 2.057 s | 5,3 | 757 | 6.462 token |
| A2 | 01:02:37–01:34:04 | 01:39:29 | 1.882 s | 5,6 | 759 | 7.768 token |
| A3 | 01:40:06–02:46:04 | 02:50:13 | 3.955 s | 12,4 | 774 | 7.280 token |

Hệ thống chính (lần chạy hai tháng 2026-11-20, `--max-tokens 512`): 1.459 s, 4,9 s mỗi câu. Cột "Chấm
xong" là giờ ghi file `.ex.log` (chấm A1 khoảng 11 phút, A2 5 phút, A3 4 phút).

Script kiểm sau mỗi bản và đều đạt (`checks_failed` rỗng):
- file meta khớp cấu hình khoá: SHA256 của prompt bằng bảng khoá, file liên kết, mô hình, b12032
  (`b1-dde879b`), ngữ cảnh 8.192, không LoRA, `--max-tokens 1024`, nhiệt độ 0, seed 0, giới hạn SQL 30 s;
- không câu nào bị bỏ (`skipped` 0), mã câu của file dự đoán và file chấm trùng tập kiểm tra theo đúng thứ
  tự;
- báo cáo chấm ghi `placeholder_addresses` của đường cơ sở (không thay địa chỉ);
- log server không có lượt nào bị cắt ngữ cảnh (`truncated = 1`);
- `repair_skipped` = 0 ở cả ba bản. Ở A3 trên tập kiểm tra, không lượt hỏi lại nào bị bỏ vì thiếu chỗ (dev: 3).

Mỗi bản quyết định 312 câu SQL và 16 câu không hỗ trợ. Không bản nào từ chối câu NIL (đúng thiết kế), nên
16 câu NIL là `wrong_decision`.

### EX

Số liệu: `thesis/thesis-report/phan-tich/duong_co_so.py` → `ket-qua/duong_co_so.json`; kiểm định:
`kiem_dinh_theo_mau.py` → `ket-qua/kiem_dinh_theo_mau.json` (mục `duong_co_so`; các mục khác không đổi).
`duong_co_so.py` tính lại các số dev bằng cùng mã và dừng nếu chúng khác số đã ghi ở các mục dev ở trên;
lần chạy cuối khớp hết.

| Cấu hình | 328 câu | 296 trả lời được | 281 (bỏ 15 câu đã đổi) | 32 không trả lời được |
|---|---|---|---|---|
| Hệ thống chính | 253 (0,771) | 221 (0,747) | 214 (0,762) | 32/32 |
| A1 | 56 (0,171) | 40 (0,135) | 40 (0,142) | 16/32 |
| A2 | 79 (0,241) | 63 (0,213) | 63 (0,224) | 16/32 |
| A3 | 80 (0,244) | 64 (0,216) | 64 (0,228) | 16/32 |

Kiểm định chính (296 câu, 22 mẫu; p hoán vị đảo dấu theo mẫu, Holm trên bốn phép chính):

| So sánh | ΔEX | Câu tốt lên / xấu đi | Mẫu tốt lên / xấu đi | p hoán vị | p Holm | CI 95% (bootstrap theo mẫu) | McNemar |
|---|---|---|---|---|---|---|---|
| mặc định → A2 | −0,534 | 3 / 161 | 0 / 16 | 3,1·10⁻⁵ | 9,2·10⁻⁵ | [−0,683; −0,374] | 6,3·10⁻⁴⁴ |
| mặc định → A3 | −0,530 | 5 / 162 | 0 / 20 | 1,9·10⁻⁶ | 7,6·10⁻⁶ | [−0,667; −0,392] | 1,1·10⁻⁴¹ |
| A2 → A3 | +0,003 | 31 / 30 | 4 / 5 | 1 | 1 | [−0,118; 0,120] | 1 |
| A1 → A2 | +0,078 | 24 / 1 | 6 / 1 | 0,031 | 0,0625 | [0,020; 0,145] | 1,5·10⁻⁶ |
| mặc định → A1 (phụ) | −0,612 | 0 / 181 | 0 / 18 | 7,6·10⁻⁶ | — | [−0,756; −0,452] | 6,5·10⁻⁵⁵ |

Trên 281 câu, hướng và mức ý nghĩa không đổi: mặc định → A2 −0,537 (p hoán vị 6,1·10⁻⁵), mặc định → A3
−0,534 (3,8·10⁻⁶), A2 → A3 +0,004 (1), A1 → A2 +0,082 (0,031; Holm 0,0625), mặc định → A1 −0,619
(1,5·10⁻⁵). 15 câu bị bỏ không có câu nào A1, A2 hay A3 đúng.

### Đọc theo dự đăng ký

1. **A2 và A3 thấp hơn hệ thống chính rõ rệt** (quy tắc 1): ΔEX −0,534 và −0,530, p Holm 9,2·10⁻⁵ và
   7,6·10⁻⁶ trên 296 câu; trên 281 câu ΔEX vẫn âm với p hoán vị 6,1·10⁻⁵ và 3,8·10⁻⁶. Đây là bằng chứng
   cho **bước phân giải thực thể** (tra cụm ra đích KB và tập địa chỉ), không phải cho cả bộ liên kết: cả
   ba đường cơ sở vẫn nhận cụm, loại và nghĩa từ bộ liên kết.
2. Quy tắc 2 (gần hệ thống chính, ΔEX ≥ −0,05) không áp dụng: khoảng cách là 53 điểm, trong khi ngưỡng
   là 5.
3. **A1 → A2: không có bằng chứng** việc thêm bảng KB giúp. ΔEX +0,078, 24 câu tốt lên và 1 câu xấu đi,
   p hoán vị 0,031 nhưng p Holm 0,0625 > 0,05. Theo dự đăng ký, báo là "không có bằng chứng", không báo
   là "không giúp".
4. **A2 → A3: không có bằng chứng** khối truy hồi giúp. ΔEX +0,003, 31 câu tốt lên và 30 câu xấu đi,
   p = 1. Trên dev, A3 hơn A2 8,1 điểm (15 câu tốt lên, 2 xấu đi, p hoán vị 0,0625). Trên tập
   kiểm tra, A3 đúng nhiều hơn A2 ở nhóm ví (18 so với 3/39) và thực thể (20 so với 15/70), ít hơn ở nhóm
   không có tên (22 so với 41/48); đây là mô tả, không kiểm định.

So với dự đoán từ dev:
- A1 ≤ A2 ≤ A3: đúng (0,135 ≤ 0,213 ≤ 0,216);
- cả ba thấp hơn hệ thống chính nhiều: đúng;
- nhóm lớp gần 0 ở cả ba: đúng (0/42);
- nhóm token gần 0 ở A2, A3: đúng (1/52 mỗi bản);
- nhóm không có tên gần hệ thống chính: đúng với A1 (38/48) và A2 (41/48, bằng hệ thống chính), **sai với
  A3** (22/48).

### Phân tích phụ (mô tả, không kiểm định)

Theo nhóm (câu đúng / số câu):

| Nhóm | Hệ thống chính | A1 | A2 | A3 |
|---|---|---|---|---|
| token | 32/52 | 2/52 | 1/52 | 1/52 |
| thực thể | 62/70 | 0/70 | 15/70 | 20/70 |
| ví | 25/39 | 0/39 | 3/39 | 18/39 |
| lớp | 31/42 | 0/42 | 0/42 | 0/42 |
| mơ hồ | 30/45 | 0/45 | 3/45 | 3/45 |
| không có tên | 41/48 | 38/48 | 41/48 | 22/48 |
| NIL | 16/16 | 0/16 | 0/16 | 0/16 |
| không hỗ trợ | 16/16 | 16/16 | 16/16 | 16/16 |

Mẫu gần / xa (296 câu; 180 câu thuộc mẫu gần, 116 câu thuộc mẫu xa):
- hệ thống chính: 155/180 (0,861) và 66/116 (0,569);
- A1: 11/180 và 29/116;
- A2: 25/180 và 38/116;
- A3: 25/180 và 39/116.
Ở cả ba đường cơ sở, tỉ lệ đúng của mẫu xa cao hơn mẫu gần. Một phần là do 3 trong 4 mẫu không có tên là
mẫu xa. Bỏ nhóm không có tên thì còn (gần / xa): A1 2/168 và 0/80, A2 13/168 và 9/80, A3 24/168 và 18/80.

Theo mẫu, A3 so với A2:
- A3 hơn ở `address_eth_received` (8 so với 0 /13) và `address_tx_sent_count` (8 so với 0 /13): A3 chép
  đúng địa chỉ ví từ khối Candidates;
- A3 hơn ở `entity_daily_calls` (5 so với 0 /14) và `entity_failed_calls` (8 so với 6 /14);
- A3 kém ở `literal_eth_received` (1 so với 12 /12), `daily_avg_gas_price` (1 so với 5 /12),
  `blob_tx_count` (8 so với 12 /12), `entity_call_count` (5 so với 7 /14) và `address_largest_eth_sent`
  (2 so với 3 /13).

A3 sai 26/48 câu của nhóm không có tên. Prompt A2 và A3 chỉ khác nhau ở khối Candidates và dòng quy tắc
của nó, nên phần chênh giữa hai bản đến từ phần thêm này; cơ chế cụ thể thì chưa thử riêng. Các câu sai:
- 12 câu dùng bảng `link.*` dù câu hỏi không có tên nào (10 `literal_eth_received`, 2 `blob_tx_count`); A2
  không có câu nào như vậy. Khối Candidates của cả 12 câu có từ thường khớp đúng với tên token ("Địa", "chỉ",
  "ETH", "receive", "first", "dịch"), đúng giới hạn đã ghi ở mục A3;
- 11 câu `daily_avg_gas_price` không dùng `link.*`, sai vì thiếu cột ngày trong kết quả. A2 cũng sai kiểu này
  ở 7/12 câu;
- 3 câu còn lại không dùng `link.*`: 2 `blob_tx_count` sai kết quả, 1 `literal_eth_received` lỗi cột
  `token_address`.

Dev không có ba mẫu này (các mẫu không có tên của dev là `literal_tx_sent_count` và `top_block_producers`), nên
dev không cho thấy chỗ kém này.

Dùng bảng `link.*` (truy vấn SQL cuối, 312 câu mỗi bản):

| | A2 | A3 |
|---|---|---|
| Truy vấn dùng `link.*` | 205 | 212 |
| … trong đó đúng | 21 | 25 |
| Bảng (số truy vấn) | `entity_addresses` 130, `entity_aliases` 72, `token_stats` 21, `entity_classes` 21, `entities` 11; gắn nhầm `link.` cho tên không thuộc schema này: `amended_tokens` 10, `tokens_latest` 1, `tokens` 1 | `entity_addresses` 136, `entity_aliases` 92, `token_stats` 32, `entity_classes` 24, `entities` 14 |
| Truy vấn dùng `callers` | 0 | 0 |

Tập địa chỉ tra ra so với nhãn chuẩn. Phép đo tính trên 248 câu trả lời được có cụm đích KB (thực thể, ví,
lớp, token). Tập địa chỉ của một câu SQL gồm ba nguồn:
- kết quả của từng SELECT con, chạy riêng (kèm WITH của câu ngoài);
- phép nối với bảng `link.*`, dựng lại thành truy vấn riêng chỉ giữ các điều kiện trên bảng `link.*`;
- danh sách địa chỉ viết sẵn.
Một cụm là "khớp" khi một tập trong số đó bằng đúng tập địa chỉ của nhãn chuẩn.

"Khớp" nghĩa là câu SQL có tra ra đúng tập; nó không nói tập đó được dùng đúng chỗ. Phép đo có ba giới
hạn:
- Không xét cột lọc. Ví dụ A3 m00280 tính là khớp với một địa chỉ viết sẵn trong bộ lọc `to_address`, trong
  khi nhãn chuẩn lọc `from_address`.
- Phép nối dựng lại bỏ các điều kiện trên bảng chính, `LIMIT` và `GROUP BY`. Ví dụ A2 m00248 tính là khớp,
  dù phép nối với `tokens` trong câu thật làm mất địa chỉ đó.
- Truy vấn con tương quan (như `IN (SELECT from_address FROM link.entity_addresses …)`, trong đó
  `from_address` gắn với bảng ngoài) không chạy riêng được, nên tính là "không". Điều này đúng, vì câu đó
  không tra tập nào (A2 m00212, m00218, m00219).

| | A2 | A3 |
|---|---|---|
| Câu mà mọi cụm đều khớp | 25/248 | 49/248 |
| … trong đó đúng EX | 22 | 41 |
| Câu đúng EX (trong 248 câu) | 22 | 42 |
| Cụm khớp: thực thể | 18/94 | 30/94 |
| Cụm khớp: ví | 6/39 | 24/39 |
| Cụm khớp: token | 1/87 | 1/87 |
| Cụm khớp: lớp | 0/42 | 0/42 |

Mọi câu đúng EX của A2 đều có mọi cụm khớp. Ở A3 chỉ có một ngoại lệ: m00215 lấy địa chỉ của riêng thực thể
Balancer, không gồm thực thể con, mà vẫn ra đúng số. Khi tra đúng thì đa số câu đúng: A2 22/25, A3 41/49.
Hệ thống chính đúng 180/248 câu này. Điều này phù hợp với kết quả chính (quy tắc 1), nhưng chỉ là tương
quan: các câu có cụm khớp phần lớn thuộc các mẫu ví và thực thể, không có câu lớp nào.
Phép nối dựng lại mới thêm khớp ở 6 cụm mỗi bản; các khớp còn lại đến từ SELECT con hoặc từ địa chỉ viết
sẵn (A3: 23 cụm, chép từ khối Candidates).

Tên mà nhiều token cùng mang (tên chuẩn hoá ứng với từ 2 địa chỉ trở lên trong `tokens_by_norm`): 84 cụm
token trong 84 câu, 2 đến 1.832 token mỗi tên.
- Bộ liên kết chọn đúng token ở 82/84 cụm. Số câu đúng EX: hệ thống chính 58, A1 2, A2 1, A3 0.
- Không truy vấn nào của A2 hay A3 dùng `callers`.
- 12 truy vấn A3 chép địa chỉ từ khối Candidates; không truy vấn nào trong đó có địa chỉ token đúng.
- Trên cả 312 câu SQL, A3 chép địa chỉ từ khối Candidates vào 59 truy vấn: 24 truy vấn có địa chỉ của nhãn
  chuẩn, 17 truy vấn đúng.

Độ phủ truy hồi của A3 (278 cụm có đích KB trên tập kiểm tra):
- đích đúng có trong khối: 277/278. Cụm thiếu duy nhất là token "01" của m00391: n-gram chỉ gồm chữ số
  không được tra, đúng thiết kế;
- đích đúng nằm trong các đích hiện ra: 207/278 (thực thể 102/102, ví 47/47, lớp 42/42, token 16/87).

### Rà lỗi: đường ống hay mô hình

Không thấy lỗi đường ống. Đã kiểm:
- tính toàn vẹn của lần chạy (mục "Lần chạy");
- prompt A2/A3 mô tả bảng `link.*` và bảng chính đúng với CSDL: `link.token_stats` có thật,
  `amended_tokens` ở schema `main`, `link.entity_aliases` có `target_id` chứ không có `address`;
- mọi loại kết quả khác `correct` và `wrong_result` của cả ba bản.

Lỗi thực thi (A1 93 câu, A2 121, A3 140) đều do mô hình:
- A1: chủ yếu `contracts.symbol` (cột không có: `symbol` 48) và tham chiếu `block_timestamp` mơ hồ (23);
- A2, A3: cột bịa, hàng đầu là `address` (49 và 60; thường là `entity_aliases.address`);
  `ORDER BY link.token_stats.calls` mà không nối bảng (15 và 13); `link.amended_tokens` (A2: 10).

Danh sách đầy đủ ở `loi_thuc_thi` của `duong_co_so.json`.

Các loại kết quả còn lại:
- **`parse`**: A1 10, A2 4, A3 1.
  - Mô hình chép nguyên `<addresses of "...">` vào SQL: A1 6 câu (m00224, m00232, m00293, m00394,
    m00410, m00414), A2 1 câu (m00336).
  - Mô hình lặp tới hết 1.024 token: A1 m00365, m00393, m00413; A2 m00241, m00379.
  - SQL sai cú pháp: m00243 ở A1 và A2; A3 m00357 (`LIMIT` đặt trước `AND`).
- **`timeout`** (giới hạn 30 s, giống hệ thống chính): A1 3 câu, A3 2 câu. Cả 5 câu vẫn sai nếu có đủ thời
  gian, nên EX không đổi:
  - A1 m00346, m00353 (gộp `token_transfers` cả tháng 9 trong truy vấn con): chạy được trong giới hạn ở lượt
    sinh nhưng quá 30 s khi chấm. Chạy lại sau đó mất 13 s và 11 s, ra 128.463 (chuẩn 54.513) và 64.082
    (chuẩn 220.494).
  - A1 m00369 (gộp trên cả bảng `token_transfers`): kết quả chỉ gồm hợp đồng token có lượt chuyển, còn 5 địa
    chỉ của đáp án đều không phải token như vậy.
  - A3 m00358, m00366: truy vấn con tương quan. `link.entity_classes` không có `entity_id`, nên cột này gắn với
    bảng ngoài và điều kiện lớp chỉ còn là "có lớp tên đó hay không". Truy vấn tương đương cho 0 (chuẩn
    8.092; không lớp nào tên 'layer-2') và 1.012.958 (chuẩn 35.229; lấy mọi địa chỉ thực thể).
- **`not_a_query`** (A1 m00246, m00385; A2 m00246): điểm yếu đã biết của `extract_sql`
  (`SELECT …; -- chú thích`). Bỏ chú thích rồi chạy lại thì cả ba vẫn lỗi cột (`decimals_int`,
  `decimals`), nên EX không đổi.
- **`wrong_decision`** 16 mỗi bản: 16 câu NIL, đúng thiết kế.

Một tính chất của bộ đánh giá ảnh hưởng mọi cấu hình, không riêng đường cơ sở: đáp án chuẩn của
`address_largest_eth_sent` và `token_largest_transfer` trả cả hash cùng lượng (đã ghi ở
`docs/benchmark.md`).
- Câu trả về đúng lượng nhưng thiếu hash: hệ thống chính 7 câu, A3 4 câu (m00277, m00279, m00283,
  m00285), A1 và A2 0 câu.
- Nếu tính các câu này là đúng, mặc định → A3 đổi từ −0,530 thành −0,541 (228 và 68 câu đúng trên 296).
  Kết luận không đổi.

### Kết luận

Với mô hình 3B giai đoạn 1, bỏ bước phân giải thực thể làm EX trên 296 câu trả lời được giảm từ 0,747
xuống 0,213 (A2: mô hình tự tra bảng KB, có đủ quy ước của KB) hay 0,216 (A3: thêm truy hồi bằng so khớp
chuỗi kiểu CodeS, CHESS). Mức giảm có ý nghĩa sau hiệu chỉnh Holm và giữ nguyên trên 281 câu.

Phân tích phụ (mô tả, không kiểm định) phù hợp với kết quả đó:
- Đường cơ sở tra đúng mọi tập địa chỉ ở ít câu: 25/248 (A2) và 49/248 (A3). Trong các câu này, phần lớn đúng
  EX (22 và 41).
  - Lớp: 0/42 cụm khớp.
  - Tên mà nhiều token cùng mang: 1 câu đúng ở A2, 0 ở A3, trong khi bộ liên kết chọn đúng 82/84 cụm.
- Truy hồi chuỗi có đích đúng trong khối ở 277/278 cụm. So với A2, A3 đúng nhiều hơn ở nhóm ví (18 so với
  3/39) và ít hơn ở nhóm không có tên (22 so với 41/48).

Hai phép so sánh chính còn lại:
- A2 → A3 (+0,003, p Holm 1): không có bằng chứng khối truy hồi giúp EX.
- A1 → A2 (+0,078, p Holm 0,0625): không có bằng chứng thêm bảng KB giúp EX.
