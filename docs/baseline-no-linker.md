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
