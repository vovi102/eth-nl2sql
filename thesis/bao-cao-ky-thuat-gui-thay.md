# Báo cáo kỹ thuật: hệ thống hỏi đáp Text-to-SQL song ngữ trên dữ liệu Ethereum

**Đề tài đã đăng ký:** Phân tích dữ liệu Blockchain và ứng dụng
**Ngày:** 11/12/2026
**Tài liệu kèm theo:** báo cáo LaTeX 111 trang (6 chương, 3 phụ lục, 43 tài liệu tham khảo); mã nguồn công khai
tại `github.com/vovi102/eth-nl2sql`. Số mục và số bảng trong báo cáo này theo bản LaTeX.

---

## Tóm tắt

Hệ thống nhận câu hỏi tiếng Việt hoặc tiếng Anh về dữ liệu Ethereum, sinh câu SQL, chạy trên DuckDB và trả
kết quả. Toàn bộ chạy trên một máy cá nhân có GPU GTX 1650 4 GB.

Điểm khó nhất là câu hỏi nhắc tới **tên** (Tornado Cash, Coinbase 10, USDT, "các DEX lớn") nhưng cơ sở dữ
liệu chỉ lưu **địa chỉ**. Em giải quyết bằng ba thành phần:

1. Một **bộ liên kết thực thể không dùng mô hình ngôn ngữ**, dựa trên cơ sở tri thức (KB) đã duyệt tay, biến
   tên thành tập địa chỉ.
2. Một **khối gợi ý** sinh tự động, đưa kết quả liên kết vào prompt bằng **ký hiệu giữ chỗ** `{E1}` thay cho
   danh sách địa chỉ.
3. Mô hình nhỏ **Qwen2.5-Coder-Instruct 1,5B và 3B** (lượng tử hoá Q4_K_M), dùng ở hai giai đoạn: chỉ
   prompting (giai đoạn 1), rồi tinh chỉnh LoRA (giai đoạn 2).

Độ chính xác thực thi (EX) trên tập kiểm tra 328 câu:

| Cấu hình | Dữ liệu hai tháng 9–10/2026 | Tháng 9/2026 (kết quả chính trong báo cáo) |
|---|---|---|
| 3B, giai đoạn 1 | 0,771 | 0,768 |
| 3B + LoRA, giai đoạn 2 | 0,808 | 0,814 |
| 1,5B, giai đoạn 1 | 0,662 | 0,613 |
| 1,5B + LoRA, giai đoạn 2 | 0,799 | 0,808 |

Ba kết luận chính:

- **Khối gợi ý là thành phần quyết định.** Bỏ khối gợi ý, EX của 3B giảm từ 0,768 còn 0,015.
- **Ký hiệu giữ chỗ tốt hơn chép thẳng địa chỉ:** 198 so với 180 câu đúng, p = 0,0039.
- **LoRA giúp mô hình dùng tốt khung SQL đã học nhưng không tổng quát hoá sang khung mới.** Ở 4 mẫu cần khung
  SQL chưa gặp, cả hai mô hình sau tinh chỉnh đều đúng 0 câu.

---

## 1. Bài toán

### 1.1. Vì sao Text-to-SQL thông thường không đủ

Câu hỏi "Tornado Cash nhận bao nhiêu ETH trong tuần đầu tháng 9?" có đáp án 17.112,6 ETH trên 3.378 giao
dịch. Để tính được, câu SQL phải lọc theo đủ **63 địa chỉ** của Tornado.Cash. Không bảng nào của bộ dữ liệu
lưu tên ví, tên sàn hay tên giao thức.

Danh sách địa chỉ thiếu hoặc sai không gây lỗi: SQL vẫn chạy và trả một con số sai. Đây là **lỗi im lặng**,
nguy hiểm hơn lỗi cú pháp.

Các phương pháp liên kết giá trị đã khảo sát (ValueNet, CHESS, CodeS) tìm giá trị bằng khớp chuỗi **trong
chính cơ sở dữ liệu**. Cách này sai với Ethereum theo ba cách:

- Tên sàn và giao thức không có trong cơ sở dữ liệu.
- Symbol token bị dùng lại: tháng 9/2026 có **1.200 token** mang symbol USDT, chỉ một là thật.
- Câu hỏi theo lớp ("các DEX lớn") không ứng với giá trị nào.

Ngoài ra, các hệ thống mạnh (CHESS, CHASE-SQL, XiYan-SQL) dùng mô hình lớn và nhiều lượt gọi mỗi câu. Các mô
hình nhỏ đã tinh chỉnh (OmniSQL, SLM-SQL) cần 7B hoặc sinh 64 câu SQL mỗi câu hỏi. Cả hai hướng đều không
chạy được trên GPU 4 GB.

### 1.2. Bốn đặc thù của dữ liệu blockchain (Bảng 3.1)

| Đặc thù | Ví dụ | Thành phần xử lý |
|---|---|---|
| Một thực thể có nhiều địa chỉ | Tornado.Cash: 63 địa chỉ | Thực thể ánh xạ tới tập địa chỉ đóng hoặc mở; ký hiệu giữ chỗ |
| Nhiều bí danh, symbol trùng | "the mixer", "máy trộn Tornado"; 1.200 token USDT; "Uniswap" là giao thức hay token UNI | Bảng bí danh chuẩn hoá, sinh ứng viên, xếp hạng, NIL |
| Tham chiếu theo lớp | "các DEX lớn", "top 3 bridges" | Lớp → thành viên → tập địa chỉ; chọn top-N theo lượt được gọi |
| Thuộc tính nhập nhằng | "khối lượng" của Tornado là ETH nhận; "khối lượng" của USDT là token chuyển | Từ điển nghĩa thuộc tính; loại của đích quyết định nghĩa |

**Tập đóng và tập mở.** Contract của một giao thức liệt kê được đủ, nên câu hỏi về cả giao thức có đáp án
đúng. Sàn tập trung liên tục sinh ví nạp tiền mới, nên tập địa chỉ là tập mở. Bộ đánh giá chỉ hỏi từng ví có
tên của sàn ("Coinbase 10"). Nếu người dùng vẫn hỏi cả sàn, khối gợi ý ghi rõ kết quả là **cận dưới**.

---

## 2. Kiến trúc hệ thống

### 2.1. Đường đi của một câu hỏi (Hình 3.1)

```
Câu hỏi tiếng Việt / tiếng Anh
  │
  │  BỘ LIÊN KẾT (không dùng mô hình ngôn ngữ; đọc KB trong lược đồ link)
  ├─ B1  Chuẩn hoá câu hỏi (NFC, chữ thường, bỏ dấu, đ → d)
  ├─ B2  Tìm cụm đề cập và sinh ứng viên (bảng bí danh, khớp mờ, biểu thức thời gian, NIL)
  ├─ B3  Phân giải: chấm điểm ứng viên, chọn đích hoặc NIL
  ├─ B4  Mở rộng lớp ("các DEX lớn" → top-N thành viên → tập địa chỉ)
  ├─ B5  Chọn nghĩa thuộc tính ("khối lượng" → lượng ETH hay lượng token)
  │
  ├──► Có cụm NIL, nghĩa không hỗ trợ, thời gian ngoài dữ liệu? → từ chối, KHÔNG gọi mô hình
  │
  │  DỰNG PROMPT
  ├─ B6  Chọn bảng cho phần lược đồ (mặc định: đủ 6 bảng)
  ├─ B7  Prompt = tin nhắn hệ thống + lược đồ + khối gợi ý ({E1}, {E2}...) + câu hỏi
  │
  │  MÔ HÌNH: Qwen2.5-Coder 1,5B/3B, GGUF Q4_K_M, llama.cpp (giai đoạn 2: thêm bộ điều hợp LoRA)
  │
  │  HẬU XỬ LÝ
  └─ B8  Tách SQL → kiểm tra ký hiệu giữ chỗ → kiểm tra cú pháp (SQLGlot)
         → thay {E1} bằng ('0x...', '0x...') → chạy DuckDB (chỉ đọc, 30 giây, 4 GB)
         ↺ lỗi hoặc thiếu ký hiệu giữ chỗ: hỏi lại mô hình đúng 1 lần
  ▼
Kết quả
```

### 2.2. Bốn nguyên tắc thiết kế

| Nguyên tắc | Lý do |
|---|---|
| Bộ liên kết không dùng mô hình ngôn ngữ | Tập tên hệ thống biết là tập đóng (bí danh của thực thể đã duyệt), nên tra từ điển kèm điểm ưu tiên là đủ. Cách này rẻ, tất định, và cho phép đo lỗi liên kết tách khỏi lỗi sinh SQL |
| Một lần gọi mô hình, tối đa một lần hỏi lại | Phù hợp với mô hình 1,5B–3B trên GPU 4 GB |
| SQL cuối chỉ dùng lược đồ `main` | Địa chỉ được chèn dưới dạng danh sách hằng thay vì JOIN với bảng KB. Câu truy vấn không phụ thuộc KB và giữ nguyên tên cột của BigQuery |
| Giai đoạn 1 và 2 dùng chung prompt, runtime, B8 và bộ chấm | Giai đoạn 2 chỉ nạp thêm bộ điều hợp vào đúng file mô hình của giai đoạn 1, nên chênh lệch chỉ đến từ bộ điều hợp |

---

## 3. Dữ liệu

### 3.1. Cơ sở dữ liệu DuckDB (mục 4.1)

- **Nguồn:** `bigquery-public-data.crypto_ethereum`, trích trọn tháng 9/2026 theo UTC thành 64 file Parquet,
  đọc qua BigQuery Storage Read API vì sandbox giới hạn lưu trữ 10 GB. Lượng dữ liệu quét bị tính phí là
  106,0 GB.
- **Sáu trong mười một bảng:** `blocks`, `transactions`, `token_transfers`, `contracts`, `tokens` (lấy từ
  `tokens_latest`), `amended_tokens`. Tháng 9 có 161.234.233 dòng; riêng `token_transfers` có 103,6 triệu
  dòng, gấp khoảng 1,8 lần số giao dịch.
- **Năm bảng bị bỏ và lý do:**
  - `tokens` gốc trùng với `tokens_latest`.
  - `logs` là dữ liệu hex thô, phải giải mã theo từng contract.
  - `traces` (lời gọi nội bộ) vượt ngân sách quét.
  - `balances` và `token_supply_latest` chỉ có giá trị hiện tại, sai cho câu hỏi về tháng 9.
- **Ba lược đồ trong một file DuckDB:** `main` (6 bảng, tên cột như BigQuery), `link` (KB), `meta` (mô tả
  69 cột). Cột `token_transfers.value` giữ kiểu chuỗi vì số nguyên 256 bit dài tới 78 chữ số.
- **Sáu kiểm tra trước khi thay file cơ sở dữ liệu:**
  1. SHA-256 của mọi file Parquet.
  2. **553 giá trị tổng hợp** tính trên BigQuery phải khớp đúng trên DuckDB.
  3. Dấu vân tay mỗi bảng: không giá trị nào bị đổi, mất hay nhân đôi.
  4. Không có dòng treo giữa các bảng.
  5. Mọi cột có mô tả.
  6. Mọi biểu thức SQL trong từ điển nghĩa phải qua `EXPLAIN`.
- **Hai tháng (mục 4.5):** trích thêm tháng 10 (66 file, 121,9 GB), nạp thành file riêng 347.805.562 dòng,
  22,4 GB, mất 25 phút 53 giây. Bảng có thời gian được nối; `contracts` lấy hợp không trùng; `tokens` giữ bản
  mới nhất. Có thêm kiểm tra số block liên tục giữa hai tháng.

### 3.2. Cơ sở tri thức (mục 4.2)

**Nguồn nhãn duy nhất là eth-labels**, bộ nhãn cào từ Etherscan (giấy phép MIT, ghim bản 10/7/2026). Nguồn
này đáng tin về nội dung nhưng yếu về độ phủ:

- 98,4% symbol khớp BigQuery (trên 7.567 token).
- Chỉ 5.870 trong 86.924 địa chỉ có nhãn có hoạt động trong tháng 9.
- Trường `nameTag` đáng tin, còn slug thì không: 5.000 ví "Binance Dep" nằm dưới slug `bilaxy`. Vì vậy thực
  thể được xác định theo tiền tố `nameTag`.

**Phân biệt token thật và token giả** bằng số ví gọi trực tiếp contract. USDT thật có 3.380.088 ví gọi; token
giả mang symbol USDT nhiều nhất chỉ có 53. Số lượt chuyển không phân biệt được hai loại, còn token giả hầu như
không ai gọi.

**Quy trình duyệt.** Bốn file CSV với bốn trạng thái `auto`, `pending`, `approved`, `rejected`. Lớp và thực
thể chỉ được nạp khi đã `approved`. Địa chỉ và bí danh ở trạng thái `auto` hoặc `approved` được nạp khi đích
của chúng đã nạp. Bốn đợt duyệt cho 90 + 53 + 26 = 169 thực thể.

| Thành phần KB | Số lượng | Ghi chú |
|---|---|---|
| Thực thể đã duyệt | 169 / 1.080 ứng viên (15,6%) | Chỉ duyệt thực thể hoạt động cao và thành viên các lớp sẽ hỏi |
| Thực thể tập đóng / tập mở | 125 / 44 | 32 thực thể tập mở là sàn giao dịch |
| Lớp | 21 | Chỉ gồm thành viên không gây tranh cãi (Arbitrum thuộc `layer-2`, không thuộc `bridge`) |
| Địa chỉ | 43.717 | Sinh tự động từ nguồn nhãn, không duyệt từng địa chỉ |
| Bí danh | 47.535 | Sinh tự động từ nguồn nhãn |
| Nghĩa thuộc tính | 36 | 12 đại lượng, 12 điều kiện lọc, 6 phép đếm, 3 chiều nhóm, 3 không hỗ trợ |
| Cụm từ chỉ thuộc tính | 165 | 86 tiếng Việt, 76 tiếng Anh, 3 dùng chung |

**Thiết kế đáng chú ý:**

- **Thực thể con** trỏ tới thực thể cha (Uniswap V2, V3, V4 là con của Uniswap); hỏi cha thì tính cả con.
- **Lớp gán ở mức thực thể** bởi người duyệt, nên nhãn tự động không ghi đè quyết định duyệt. Ví dụ MetaMask
  không thuộc `dex` dù router của nó mang nhãn `dex` trong nguồn.
- **Mỗi nghĩa thuộc tính** có loại, đối tượng, bảng, biểu thức SQL (chứa `{E}`, `{decimals}`), đơn vị và gợi ý.
  Ví dụ "interacted with" ánh xạ tới `to_address IN {E}` trên bảng `transactions`.

---

## 4. Bộ liên kết thực thể (B1–B5, mục 3.4)

### B1. Chuẩn hoá

Câu được chuẩn hoá NFC. Mỗi từ đi qua đúng hàm đã dùng để chuẩn hoá bí danh: NFKC, chữ thường, đ → d, bỏ
dấu, dấu câu thành khoảng trắng. Nhờ vậy câu gõ không dấu vẫn khớp bí danh có dấu, và "Tornado.Cash" khớp
"tornado cash".

Bước này **chủ ý không quy đổi ký tự đồng dạng** (chữ Kirin trông giống chữ Latinh), để token giả bắt chước
USDT không bị gộp với USDT thật.

### B2. Tìm cụm đề cập và sinh ứng viên

- **Biểu thức chính quy** nhận địa chỉ gõ sẵn (`0x` + 40 ký tự hex), mã giao dịch, số block và biểu thức thời
  gian tiếng Việt/tiếng Anh. Thời gian được đổi thành khoảng nửa mở theo UTC, có thể vắt hai tháng.
- **Tra mọi dãy 1–5 từ** trong bảng bí danh. Khớp chính xác cho điểm 1. Bí danh token kéo theo **mọi** token
  cùng symbol, và việc chọn dồn sang B3.
- **Khớp mờ** bằng RapidFuzz (`fuzz.ratio` ≥ 80, tối đa 10 ứng viên), với bốn giới hạn:
  1. Chỉ áp cho bí danh từ 5 ký tự của thực thể, ví, contract, lớp; **không áp cho token**, vì symbol ngắn và
     một ký tự sai có thể trỏ sang token khác.
  2. Dãy từ trong câu phải dài từ 5 ký tự.
  3. Chữ số phải trùng đúng: "Coinbase 99" không khớp "Coinbase 9".
  4. Dãy không được nhiều từ hơn bí danh.
- **Từ chỉ loại** ("sàn", "ví", "token", "exchange", "wallet") trở thành **gợi ý kiểu** cho B3.
- **NIL sinh trực tiếp** khi khớp bí danh của thực thể chưa duyệt, hoặc khi gặp ví đánh số mà KB không có.
- **Luật cụm dài nhất:** cụm dài hơn thắng; cùng độ dài thì khớp chính xác thắng khớp mờ, khớp mờ thắng NIL.
- **Từ trông giống tên riêng** (viết hoa, có ký tự ngoài ASCII) mà không khớp gì được gom thành cụm NIL. Đây là
  nguồn của lỗi "Rank" ở mục 7.2.

### B3. Phân giải (phương trình 3.1)

```
score(m, t) = s(m, t)                         điểm khớp chuỗi: 1 (chính xác) hoặc 0,8 đến dưới 1 (mờ)
            + b_kiểu                          0,1 với thực thể và lớp; 0,05 với địa chỉ; 0 với token
            + 0,2 · π(t) / max π cùng kiểu     điểm ưu tiên chuẩn hoá về [0; 0,2]
            + 0,5 · h(m, t)                   gợi ý kiểu: +1 hợp, −1 không hợp, 0 không có
            + 0,3 · c(q, t)                   ngữ cảnh: 1 nếu nghĩa thuộc tính trong câu ưu tiên kiểu của t

π(t) = ln(1 + a(t))       a = số ví gọi (token), số giao dịch gửi tới (thực thể, địa chỉ), 0 (lớp)
```

- Hệ thống chọn ứng viên có điểm cao nhất. **Ứng viên đó thành NIL nếu điểm khớp chuỗi s < 0,9.** Ngưỡng áp lên
  điểm khớp chuỗi, không lên tổng điểm, để khớp chính xác luôn được liên kết và các thành phần khác không kéo
  một khớp mờ yếu vượt ngưỡng.
- Logarit nén khoảng cách hàng triệu lần giữa các mức hoạt động. Phép chia đưa thành phần ưu tiên về tối đa
  0,2, nên ưu tiên quyết định giữa các ứng viên khớp như nhau (token cùng symbol) nhưng nhẹ hơn gợi ý kiểu.
- **Ví dụ "Mantle"** (vừa là giao thức vừa là token): câu "gọi Mantle" cho thực thể 1,6 > token 1,2; câu hỏi
  số lượt chuyển của Mantle cho token 1,5 > thực thể 1,3.
- **Vì sao cho phép NIL:** thà trả lời "không nhận ra tên" còn hơn gán nhầm thực thể gần nhất rồi sinh SQL chạy
  được nhưng sai.

### B4. Mở rộng lớp

Cụm lớp được mở rộng để gồm từ chỉ cỡ ("major", "top 3", "lớn nhất", "hàng đầu"). Câu có số thì N lấy theo câu,
không có thì **N = 5**. Thành viên được xếp theo **số giao dịch gửi tới** tập địa chỉ của chúng, trong khoảng
thời gian của câu hỏi. N, lý do chọn N và tên các thành viên được ghi vào khối gợi ý, để cả mô hình lẫn người
đọc thấy hệ thống đã hiểu "lớn" thế nào.

### B5. Nghĩa thuộc tính

165 cụm từ trỏ tới 36 nghĩa. Cụm nhập nhằng ("giá trị", "khối lượng", "volume") đọc thành `token_amount` nếu
câu có token đã liên kết, ngược lại thành `eth_amount`. Có hai **nghĩa ngầm**:

- `tx_success` (`receipt_status = 1`): thêm vào khi câu hỏi lượng ETH mà không nói thành công hay thất bại.
- `of_token` (`token_address IN {E}`): thêm vào khi câu có token mà chưa nói quan hệ "của token".

B5 cũng chính là bước **liên kết lược đồ**: nghĩa quyết định bảng và cột. Vì nghĩa phụ thuộc vào loại của
đích, liên kết thực thể phải chạy trước.

---

## 5. Khối gợi ý, ký hiệu giữ chỗ và hậu xử lý (mục 3.5–3.6)

### 5.1. Cấu trúc prompt

Prompt có hai tin nhắn:

- **Tin nhắn hệ thống** bằng tiếng Anh với 6 quy tắc. Các quy tắc chính: chỉ dùng bảng của lược đồ; thời gian
  theo UTC; **không lọc theo symbol hay tên**; dùng SQL thông dụng; trả lời đúng một khối `sql`; **viết nguyên
  văn ký hiệu giữ chỗ**.
- **Tin nhắn người dùng** gồm lược đồ (6 câu `CREATE TABLE`, mỗi cột có mô tả và hai giá trị ví dụ), khối gợi
  ý và câu hỏi gốc. Phần chung của mọi prompt dài 4.195 token.

### 5.2. Ví dụ thật: câu q00014 của tập phát triển (Phụ lục B)

Câu hỏi: *"How many users interacted with the mixer on September 19?"*

Khối gợi ý do hệ thống sinh:

```sql
### Evidence
-- Table: transactions
-- "the mixer": {E1} = all 63 addresses of Tornado.Cash (protocol; mixer, sanctioned)
-- "How many users": COUNT(DISTINCT from_address)
-- "interacted with": to_address IN {E1} (from_address is the caller; list or count callers by from_address)
-- "on September 19": block_timestamp >= TIMESTAMP '2026-09-19 00:00:00' AND block_timestamp < TIMESTAMP '2026-09-20 00:00:00'
```

Ở bước B3, "the mixer" có một ứng viên là Tornado.Cash với điểm = khớp chuỗi 1 + thưởng kiểu 0,1 + ưu tiên 0,2
+ ngữ cảnh 0,3 = 1,6. "mixer" cũng khớp tên lớp `mixer`, nhưng theo luật cụm dài nhất chỉ "the mixer" được giữ.

Mô hình 3B trả lời đúng ngay lần đầu, sau 82 token:

```sql
SELECT COUNT(DISTINCT from_address) AS users_interacted
FROM transactions
WHERE block_timestamp >= TIMESTAMP '2026-09-19 00:00:00' AND block_timestamp < TIMESTAMP '2026-09-20 00:00:00'
  AND to_address IN {E1};
```

B8 thay `{E1}` bằng 63 địa chỉ của Tornado.Cash lấy từ chính bản ghi liên kết đã dựng prompt. Câu truy vấn
trả về 106 người dùng, trùng với SQL chuẩn.

Mô hình **không cần biết** Tornado.Cash có những địa chỉ nào, và không bao giờ phải chép một chuỗi hex 40 ký tự.

### 5.3. Ba lý do dùng ký hiệu giữ chỗ

| Lý do | Bằng chứng |
|---|---|
| 1. Độ dài prompt | Năm DEX lớn nhất có 4.608 địa chỉ. Với ký hiệu giữ chỗ, prompt trên tập phát triển dài 4.253–4.448 token. Nếu chép địa chỉ, prompt dài nhất lên tới 364.600 token và 40/161 prompt vượt ngữ cảnh 8.192 token (Bảng 3.3) |
| 2. Lỗi chép địa chỉ không để lại dấu vết | Chép sai một ký tự thì SQL vẫn chạy và trả số sai. Với ký hiệu giữ chỗ, lỗi nhìn thấy được: ký hiệu lạ bị B8 báo, ký hiệu bị bỏ sót bị bước kiểm tra ký hiệu giữ chỗ bắt |
| 3. Tách lỗi liên kết khỏi lỗi sinh SQL | `{E1}` trỏ sai đích là lỗi liên kết; trỏ đúng mà dùng sai cột là lỗi sinh SQL. Vì prompt chỉ phụ thuộc bản ghi liên kết, có thể thay bằng nhãn chuẩn để có cấu hình **liên kết chuẩn (oracle)** mà không đổi định dạng prompt |

So với BIRD: khối gợi ý của BIRD do người viết tay, còn khối gợi ý ở đây sinh tự động từ bản ghi liên kết và
KB. So với E-SQL: cùng ý làm giàu câu hỏi, nhưng phần làm giàu đến từ KB chứ không từ chính cơ sở dữ liệu.

### 5.4. Hậu xử lý B8 và vòng hỏi lại

B8 có bốn bước:

1. Tách câu SQL khỏi khối mã.
2. **Kiểm tra ký hiệu giữ chỗ:** mọi `{En}` trong SQL phải có trong bản ghi liên kết, và mọi ký hiệu mà khối gợi
   ý đưa ra phải được dùng.
3. Phân tích cú pháp bằng SQLGlot theo phương ngữ DuckDB.
4. Thay ký hiệu bằng danh sách hằng địa chỉ, chạy DuckDB ở chế độ chỉ đọc, giới hạn 4 GB bộ nhớ và 30 giây.

Mô hình được **hỏi lại đúng một lần** khi không có SQL, có ký hiệu lạ, lỗi cú pháp, không phải truy vấn, lỗi
thực thi, quá giờ, hoặc **chạy được nhưng bỏ sót ký hiệu giữ chỗ** (mô hình tự viết địa chỉ hay lọc theo tên).

### 5.5. Môi trường chạy và tính tất định

- `llama-server` của llama.cpp (bản b12032), ngữ cảnh 8.192 token, giải mã tham lam (nhiệt độ 0, hạt giống 0),
  tối đa 512 token trả lời.
- File GGUF Q4_K_M: 2,10 GB cho 3B, 1,12 GB cho 1,5B. Trọng số 16 bit của 3B khoảng 6,2 GB, vượt GPU 4 GB.
- **Tiền tố cố định.** `llama-server` dùng lại bộ nhớ đệm của prompt trước. Phần được dùng lại thay đổi theo câu
  hỏi trước, làm phép tính dấu phẩy động hơi khác, và đôi khi giải mã tham lam chọn token khác. Vì vậy trước mỗi
  câu, bộ nhớ đệm được đưa về đúng phần chung 4.195 token. Nhờ đó kết quả không phụ thuộc thứ tự chạy: chạy lại
  cấu hình đã chốt trên tập phát triển cho kết quả giống hệt ở 177/177 câu.

---

## 6. Bộ đánh giá và phương pháp đo (mục 4.3, 5.2)

### 6.1. Bộ đánh giá song ngữ

- **505 câu từ 40 mẫu**, chia 8 nhóm: A thực thể tập đóng, B ví/contract có tên, C token, D theo lớp, E nhập
  nhằng, F không có tên hoặc có địa chỉ gõ sẵn, G NIL, H không hỗ trợ. Có 260 câu tiếng Việt và 245 câu tiếng
  Anh; 24 câu NIL và 24 câu không hỗ trợ.
- **Chia theo mẫu, không theo câu:** tập phát triển 14 mẫu (177 câu), tập kiểm tra 26 mẫu (328 câu). Hai câu
  cùng mẫu không bao giờ nằm ở hai tập.
- Mỗi câu có **nhãn liên kết chuẩn**; mỗi câu trả lời được (161 câu phát triển, 296 câu kiểm tra) có thêm
  **SQL chuẩn**. SQL chuẩn viết theo tập con chung của DuckDB và PostgreSQL;
  lượng ETH chỉ tính giao dịch thành công; lượng token cộng bằng `DECIMAL(38,0)` rồi chia một lần cho
  10^decimals.
- **Kiểm chứng mỗi câu:** nhãn đúng định dạng; SQLGlot phân tích được ở hai phương ngữ; chạy được trong 10 giây
  và cho kết quả khác rỗng. Lần sinh loại 62 ứng viên.
- **Ưu tiên mềm (thiên lệch chọn mẫu có chủ đích).** Ở lần sinh đầu, chỉ 13/60 câu kiểm tra phân biệt được lỗi
  bỏ điều kiện giao dịch thành công, vì ví có tên hầu như không có giao dịch thất bại mang ETH. Bộ sinh thay
  những câu đó bằng câu cùng mẫu nếu một trong 20 ứng viên phân biệt được lỗi, nâng lên 46/60. Kết quả về lỗi
  này phải đọc kèm lưu ý đó.

### 6.2. Độ đo

- **EX (độ chính xác thực thi):** tỉ lệ câu có kết quả trùng SQL chuẩn. Với câu NIL và câu không hỗ trợ, so
  **quyết định từ chối**. Câu trả lời được mà bị từ chối tính là sai, và ngược lại.
- **Phép so kết quả** là lựa chọn của đồ án: so multiset các dòng (không xét thứ tự dòng), không xét tên và thứ
  tự cột nhưng phải đúng số cột, sai số tương đối 10⁻⁶. Với câu top-k, tập k dòng đầu được kiểm.
- **Kiểm tra bộ chấm:**
  - Dùng SQL chuẩn làm dự đoán cho 1,000 trên cả hai tập.
  - Bọc SQL chuẩn để đảo thứ tự dòng và đổi tên cột vẫn đúng 161/161 câu.
  - Đổi 10¹⁸ thành 10¹⁷ làm sai cả 72 câu liên quan.
- **Liên kết:** precision, recall, F1 của cụm đề cập (đúng vị trí, loại, đích), accuracy@1, recall@5, tỉ lệ
  nhận ra NIL, lớp và N, F1 của nghĩa thuộc tính.
- **So sánh cặp bằng kiểm định McNemar dạng chính xác**, có ý nghĩa khi p < 0,05.

### 6.3. Trình tự thực nghiệm và chống rò rỉ

| Bước | Ngày | Việc |
|---|---|---|
| S0 | 4/11 | Chốt cấu hình giai đoạn 1 trên tập phát triển |
| S1–S2 | 5/11 | Tạo dữ liệu huấn luyện |
| S3 | 22:42 ngày 5/11 | Đóng băng dữ liệu và cấu hình huấn luyện (SHA-256) |
| S4 | 00:24 ngày 6/11 | Chạy tập kiểm tra giai đoạn 1, một lần duy nhất |
| S5–S6 | 7–8/11 | Huấn luyện LoRA, chọn điểm lưu trên tập phát triển |
| S7 | 8/11 | Thí nghiệm lượng tử hoá |
| S8 | 8–9/11 | Chạy tập kiểm tra giai đoạn 2, một lần duy nhất |

Dữ liệu huấn luyện bị đóng băng **trước** khi em nhìn thấy kết quả kiểm tra giai đoạn 1. Tập kiểm tra không bao
giờ được tải lên Kaggle.

---

## 7. Giai đoạn 2: tinh chỉnh LoRA (mục 3.7, 4.4)

### 7.1. Dữ liệu huấn luyện

- **30 mẫu mới** chỉ dùng để huấn luyện, thuộc nhóm A–F. Không có câu NIL hay không hỗ trợ, vì khi đó mô hình
  không được gọi.
- **2.000 câu** sinh với hạt giống 20261104. Mỗi câu đi qua **chính bộ liên kết** (không dùng nhãn chuẩn), và
  prompt được dựng bằng đúng hàm của B6–B7, để prompt huấn luyện giống hệt prompt lúc suy luận.
- **Bộ lọc L1** chỉ giữ câu khi bộ liên kết quyết định sinh SQL, ký hiệu giữ chỗ trùng nhãn chuẩn về đích,
  thứ tự và N, và SQL chuẩn chạy với địa chỉ của bản ghi cho cùng kết quả. Còn lại **1.968 câu** (98,4%;
  981 tiếng Việt, 987 tiếng Anh), trong đó 1.870 câu để huấn luyện và 98 câu để theo dõi mất mát.
- **20 thực thể giữ riêng** không xuất hiện trong prompt huấn luyện nào, để kiểm tra bộ điều hợp có chỉ giúp
  thực thể đã thấy hay không.
- **Chín kiểm tra rò rỉ R1–R9:** R1–R3 làm bộ sinh dừng khi vi phạm; R4 và R8 loại câu; R5 ghi lại quan hệ
  gần giữa mẫu huấn luyện và mẫu đánh giá; R6 là quy tắc tải lên Kaggle; R7 đóng băng dữ liệu bằng SHA-256; R9
  là kiểm thử tự động.
- **Mẫu gần và mẫu xa.** Hai mẫu "gần" nhau khi chỉ khác một điểm (chiều gửi/nhận, thành công/thất bại,
  ngày/giờ...). Mẫu kiểm tra là mẫu gần nếu có ít nhất một mẫu huấn luyện gần nó. Tập kiểm tra có 13 mẫu gần
  (180 câu) và 9 mẫu xa (116 câu). Em chủ ý giữ các mẫu huấn luyện gần tập kiểm tra và báo cáo tách hai phần.

### 7.2. Cấu hình huấn luyện (Bảng 3.4)

| Tham số | Giá trị |
|---|---|
| Hạng r, hệ số α, dropout | 16, 32, 0,05 |
| Lớp được gắn LoRA | `q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj` |
| Tham số huấn luyện | 18,5 triệu (1,5B, khoảng 1,2%); 29,9 triệu (3B, khoảng 1,0%) |
| Tốc độ học | 2·10⁻⁴, lịch cosine, khởi động 5% |
| Lô | 1 ví dụ, tích luỹ gradient 16 bước |
| Số vòng | 2 epoch, 234 bước |
| Độ dài chuỗi tối đa | 6.144 token |
| Phần cứng | Kaggle T4 16 GB, fp16 (T4 không hỗ trợ bf16) |
| Thời gian | 4,46 giờ (1,5B), 7,79 giờ (3B); tổng 16,66 giờ GPU |

- **Mất mát chỉ tính trên phần trả lời.** Token của prompt bị che. Phần trả lời chỉ dài 25–141 token (trung vị
  89) trong khi mỗi ví dụ dài hơn 4.200 token, nên logits chỉ được tính ở phần trả lời để tiết kiệm bộ nhớ.
- **Mục tiêu không phải học thuộc địa chỉ:** địa chỉ của đích đã liên kết không bao giờ có trong prompt.
- **Triển khai:** bộ điều hợp được chuyển sang GGUF 16 bit và nạp chồng lên đúng file Q4_K_M của giai đoạn 1.
- **Kiểm tra hệ số 0:** nạp bộ điều hợp với hệ số 0 cho kết quả giống hệt giai đoạn 1 ở 177/177 câu, chứng tỏ
  việc nạp không làm đổi runtime.
- **Quy tắc chốt trước khi huấn luyện:** chọn điểm lưu có EX phát triển cao hơn (bằng nhau thì lấy epoch 2);
  huấn luyện tối đa 2 lần và lần 2 chỉ để sửa lỗi đường ống đã chứng minh; không chỉnh siêu tham số theo tập phát
  triển; báo cáo kể cả khi kết quả âm.

---

## 8. Kết quả chi tiết (Chương 5)

### 8.1. Bộ liên kết (Bảng 5.2, tập kiểm tra tháng 9)

| Độ đo | Kết quả |
|---|---|
| Cụm đề cập P / R / F1 | 0,974 / 0,990 / 0,982 |
| Accuracy@1 của đích | 0,990 (287/290) |
| Recall@5 | 0,997 (289/290) |
| Cụm NIL nhận ra | 16/16 |
| Cụm lớp đúng cả lớp và N | 42/42 |
| F1 nghĩa thuộc tính | 0,967 |

Trên dữ liệu hai tháng, F1 cụm đề cập là 0,972, và cả 33 câu vắt tháng được đọc đúng khoảng thời gian.

**Lỗi trên tập kiểm tra:**

- **Lỗi "Rank":** 5 câu tiếng Anh có câu thứ hai "Rank by transaction count." Chữ "Rank" viết hoa không khớp bí
  danh nào nên bị gom thành cụm NIL, và hệ thống từ chối cả 5 câu trả lời được.
- **Sai loại:** "Tether Gold" và "Blur" là token nhưng bị đọc thành thực thể; "Morpho" là giao thức nhưng bị đọc
  thành token.
- **Nghĩa:** 37/296 câu có tập nghĩa lệch nhãn chuẩn. Ví dụ "lượt chuyển" ở mẫu `token_largest_transfer` bị
  đọc thành phép đếm.

Bộ liên kết đã đóng băng trước khi chạy tập kiểm tra, nên các lỗi này được báo cáo mà không sửa.

### 8.2. Giai đoạn 1: chọn cấu hình trên tập phát triển (Bảng 5.3)

| Bước | EX phát triển (3B) |
|---|---|
| Lần chạy đầu | 0,729 |
| Thêm kiểm tra ký hiệu giữ chỗ (17 câu tốt lên, 0 xấu đi) | 0,825 |
| Tiền tố cố định (không đổi EX, làm kết quả lặp lại được) | 0,825 |
| Thêm quy tắc chiều gửi/nhận vào tin nhắn hệ thống | **bị bỏ**: số câu bỏ sót ký hiệu tăng từ 21 lên 78 |
| Thêm hai gợi ý riêng gắn với nghĩa | 0,847 → 0,887 |
| Bỏ các câu có kết quả hoà ở `LIMIT` | **0,898** |

Con số 0,898 là lạc quan, vì tập phát triển đã được dùng để chỉnh.

### 8.3. Giai đoạn 1: thí nghiệm bỏ thành phần trên tập kiểm tra (Bảng 5.4)

| Cấu hình (3B) | EX | So với mặc định (tốt hơn / kém hơn) | p |
|---|---|---|---|
| Mặc định | **0,768** | | |
| Bỏ kiểm tra ký hiệu giữ chỗ | 0,665 | mặc định hơn 34 / 0 | < 0,0001 |
| Bỏ khối gợi ý | **0,015** | mặc định hơn 247 / 0 | < 0,0001 |
| Chép thẳng địa chỉ (261 câu vừa ngữ cảnh) | 180 câu đúng, so với 198 | ký hiệu giữ chỗ hơn 27 / 9 | 0,0039 |
| Lược đồ rút gọn | 0,802 | 20 / 9 | 0,061 |
| Liên kết chuẩn (oracle) | 0,790 | 9 / 2 | 0,065 |
| 1,5B, mặc định | 0,613 | 3B hơn 63 / 12 | < 0,0001 |

Đọc bảng này:

- **Kiểm tra ký hiệu giữ chỗ bắt được lỗi im lặng.** Ở lần thử đầu, 42 câu bỏ sót ký hiệu; 41 câu viết địa chỉ
  cụ thể, trong đó 37 câu chép **giá trị ví dụ trong lược đồ**. Kiểm tra sửa 34 câu và không làm sai câu nào.
- **Khối gợi ý mang cả tên lẫn quy ước.** Khi bỏ khối gợi ý, ngay nhóm F (không cần tên) cũng sai 43/48 câu, vì
  thiếu điều kiện giao dịch thành công ngầm, thiếu phép chia 10¹⁸, dùng sai cột giá gas.
- **Chép thẳng địa chỉ:** 67 câu vượt ngữ cảnh. Trên 261 câu còn lại, 23 câu chép địa chỉ không phân tích được.
- **Liên kết chuẩn chỉ hơn 0,021 và chưa có ý nghĩa.** Bộ liên kết chỉ còn thiếu ít; phần lớn lỗi nằm ở bước
  sinh SQL.
- **1,5B lệch ngôn ngữ** (tiếng Việt 0,533, tiếng Anh 0,698); 3B cân bằng (0,751 và 0,786).

### 8.4. Giai đoạn 2 (Bảng 5.6–5.8)

Trên tập phát triển: 1,5B tăng từ 0,599 lên 0,960; 3B từ 0,898 lên 0,977. Số này lạc quan, vì các mẫu huấn
luyện được viết sau khi đã thấy tập phát triển.

Trên tập kiểm tra tháng 9:

| Cấu hình | Giai đoạn 1 | Giai đoạn 2 | Tốt lên / xấu đi | p | Mẫu gần (180) | Mẫu xa (116) |
|---|---|---|---|---|---|---|
| 3B, mặc định | 0,768 | **0,814** | 27 / 12 | 0,024 | 157 → 172 | 63 → 63 |
| 3B, liên kết chuẩn | 0,790 | 0,823 | 26 / 15 | 0,117 | 158 → 175 | 69 → 63 |
| 1,5B, mặc định | 0,613 | **0,808** | 64 / 0 | < 0,0001 | 117 → 170 | 52 → 63 |

**Quan sát:**

- **Sau tinh chỉnh hai mô hình gần như bằng nhau:** 267 và 265 câu đúng, p = 0,5.
- **Hai thành phần của giai đoạn 1 hết tác dụng.** Không câu nào bỏ sót ký hiệu giữ chỗ nữa. Vòng hỏi lại được
  gọi ở 34 câu nhưng không sửa được câu nào, vì mô hình lặp lại đúng câu SQL cũ.
- **Với 3B, mức tăng nằm hoàn toàn ở mẫu gần:** mẫu gần 16 tốt lên / 1 xấu đi (p = 0,0003); mẫu xa 11 / 11
  (p = 1). Mô hình **đổi** câu làm đúng ở mẫu xa chứ không **thêm**.
- **Chín mẫu xa chia hai nhóm:**
  - 5 mẫu ghép được từ thành phần đã học (đếm, trung bình, nhóm theo ngày) đúng hết sau tinh chỉnh.
  - 4 mẫu cần khung SQL chưa gặp (top-k theo `to_address`, lấy một dòng lớn nhất kèm mã giao dịch) đúng **0 câu**.
    3B mất 11 câu mà giai đoạn 1 đã làm đúng.
- **Thực thể giữ riêng:** 3B tăng từ 20 lên 25 trên 27 câu (5 / 0). Không thấy dấu hiệu bộ điều hợp chỉ giúp
  thực thể đã thấy, đúng như thiết kế (địa chỉ đến từ khối gợi ý, không từ trọng số).

**Ba kiểu lỗi ở mẫu xa cần khung mới (Hình 5.2):**

1. `token_top_receivers`: mô hình chép nguyên dòng gợi ý còn `{E}` chưa gắn vào `WHERE` (12/13 câu). Bộ điều hợp
   đã "học" rằng mỗi dòng gợi ý là một điều kiện phải chép.
2. `address_largest_eth_sent`: mô hình gọi cột mã giao dịch là `transaction_hash` (tên cột của bảng
   `token_transfers`) thay vì `hash`.
3. `class_top_contracts`: mô hình dùng khung top-k theo `token_address` của dữ liệu huấn luyện.

Em không huấn luyện lại, vì đây là khung SQL thiếu trong dữ liệu huấn luyện chứ không phải lỗi đường ống đã
chứng minh, và quy tắc chốt trước không cho phép.

### 8.5. Lượng tử hoá (Bảng 5.9, chỉ tập phát triển, một lần thử)

| Mô hình 3B | Q4_K_M (llama.cpp, cục bộ) | fp16 (Transformers, T4) |
|---|---|---|
| Mô hình gốc | 0,768 | 0,531 |
| Có bộ điều hợp | 0,977 | 0,949 (fp16 sai thêm 5 câu, p = 0,0625) |

Không thấy việc chạy bộ điều hợp học trên fp16 bằng file Q4_K_M làm giảm EX. Kết quả fp16 thấp hơn ở mô hình
gốc là ngược kỳ vọng. Giả thuyết (chưa kiểm chứng): prompt được chỉnh trên chính Q4_K_M nên lợi ích gắn với
runtime đó. Phép so này lẫn cả runtime và phần cứng.

### 8.6. Hai tháng (Bảng 5.10)

| Cấu hình | EX hai tháng | EX tháng 9 |
|---|---|---|
| 3B | 0,771 | 0,768 |
| 3B + LoRA | 0,808 | 0,814 |
| 1,5B | 0,662 | 0,613 |
| 1,5B + LoRA | 0,799 | 0,808 |

- KB giữ nguyên; điểm ưu tiên và xếp hạng lớp được đếm lại trên hai tháng.
- Bộ đánh giá hai tháng sinh lại từ cùng 40 mẫu với hạt giống mới. Đây là **lần rút câu thứ hai trên cùng mẫu**,
  không phải một tập kiểm tra sạch.
- Mức tăng của 3B nhờ LoRA: 26 / 14, p = 0,081, chưa có ý nghĩa thống kê.
- Một lỗi liên kết mới lộ ra: tên dài 6–7 từ vượt cửa sổ 5 từ của B2.

### 8.7. Khoảng cách giữa tập phát triển và tập kiểm tra

EX của 3B giảm 0,130 ở giai đoạn 1 và 0,163 ở giai đoạn 2 khi chuyển từ tập phát triển sang tập kiểm tra. Có hai
nguyên nhân: tập phát triển đã được nhìn khi chỉnh, và tập kiểm tra có mẫu cần kỹ năng mà tập phát triển và dữ
liệu huấn luyện không có. Phần lớn khoảng cách nằm ở mẫu xa: mẫu xa của tập kiểm tra đạt 0,543, mẫu xa của tập
phát triển đạt 0,974 (giai đoạn 1).

---

## 9. Phần làm thêm sau bản báo cáo ngày 22/11

### 9.1. Giao diện web hỏi đáp

- **Kiến trúc:** backend FastAPI và frontend Next.js. Người dùng chọn một trong bốn cấu hình (3B, 3B + LoRA,
  1,5B, 1,5B + LoRA), gõ câu hỏi, và xem kết quả liên kết, khối gợi ý, câu SQL, bảng kết quả.
- **Mỗi cấu hình chạy như lúc thực nghiệm:** một tiến trình `llama-server` cho mỗi mô hình; giai đoạn 2 nạp bộ
  điều hợp bằng `--lora`. Em đã thử đổi bộ điều hợp theo từng yêu cầu trên một server, nhưng llama.cpp cấp phát
  lại bộ đệm khi đổi bộ điều hợp và server bị lỗi CUDA hai lần trong khoảng 30 lần đổi, nên bỏ cách đó.
- **Tiền tố cố định** của phần chung prompt được lưu ra đĩa và nạp lại khi đổi mô hình, nên câu trả lời trên giao
  diện giống hệt lúc thực nghiệm. Kiểm tra 92 lượt hỏi trên câu của tập phát triển, với cả bốn mô hình, cho
  kết quả giống hệt các lần chạy đã đóng băng ở 92/92 lượt (prompt, câu trả lời và SQL).
- **Biểu đồ:** kết quả tự suy ra một trong 7 loại biểu đồ (đường, cột, cột chồng, thanh, tỉ trọng, phân tán,
  histogram) dựa trên hình dạng của bảng kết quả.
- Giao diện mặc định chạy trên dữ liệu hai tháng. Phần này chưa được mô tả trong báo cáo LaTeX.

### 9.2. Thử với câu hỏi viết tự do

Em viết tay 38 câu hỏi khác mẫu và chạy qua giao diện, chia ba nhóm: A (12 câu cùng ý với mẫu nhưng diễn đạt
lạ), B (14 câu ghép ý mới), C (12 câu ngoài phạm vi, hệ thống phải từ chối).

| Cấu hình | A | B | C | Tổng |
|---|---|---|---|---|
| 3B + LoRA | 5/12 | 3/14 | 5/12 | 13/38 |
| 3B | 2/12 | 7/14 | 5/12 | 14/38 |

Kết quả lặp lại hiện tượng ở mục 8.4: LoRA giỏi hơn ở cách hỏi gần mẫu (nhóm A) nhưng kém hơn ở câu ghép ý mới
(nhóm B).

Phần lớn lỗi đến từ bộ liên kết và khối gợi ý, không từ mô hình:

- Từ tiếng Việt thông dụng khớp mờ vào tên token ("tốn" → TON, "Giờ" → Gio).
- Cột thời gian luôn là `block_timestamp`, nên câu hỏi về block (cột `timestamp`) nhận khối gợi ý sai.
- Thiếu cụm từ ("xài", "tiền gas", "theo từng ngày"); "năm 2024" chưa được đọc là thời gian.
- Câu hỏi ngoài thời gian dữ liệu (tháng 8, tháng 12) hoặc ngoài chủ đề vẫn sinh SQL và trả 0.

Sau khi sửa (từ tiếng Việt có dấu không bao giờ được đọc thành tên token hay cụm NIL; đọc "năm YYYY"; cột thời
gian riêng cho block; từ chối khi thời gian nằm ngoài dữ liệu hoặc không nhận ra gì; thêm cụm từ):

- 3B + LoRA: 13 → **26/38**.
- 3B: 14 → **23/38**.

Hai số này đo trước khi thêm các quy tắc ở mục 9.3. Đây là phép thử không chính thức, trên câu hỏi em tự viết;
nó không thay kết quả trên bộ đánh giá.

### 9.3. Quy tắc gắn ký hiệu giữ chỗ cho câu hỏi dạng biểu đồ

- **Nhiều token hoặc nhiều thực thể trong một câu** (ví dụ so sánh USDT và USDC): hệ thống sinh thêm một ký hiệu
  gộp, ví dụ `{E3}` = `{E1}` ∪ `{E2}`, và khối gợi ý dùng `col IN {E3}`. Hai cách khác đã thử và bỏ:
  - `(col IN {E1} OR col IN {E2})`: mô hình bỏ dấu ngoặc dù được nhắc, nên SQL chạy được nhưng sai im lặng.
  - `IN ({E1}, {E2})`: mô hình viết `IN {E1}, {E2}`, gây lỗi cú pháp.
- **Câu xếp hạng không nêu địa chỉ** (ví dụ "20 ví gửi nhiều giao dịch nhất"): trước đây khối gợi ý có ký hiệu
  `{E}` không gắn với đích nào. Nay hệ thống nhận dạng câu xếp hạng và ghi "one row per from_address, GROUP BY
  from_address".

**Lưu ý về tính hợp lệ:** quy tắc thứ hai làm đổi prompt của 13 câu kiểm tra tháng 9 và 15 câu kiểm tra hai
tháng. Prompt của tập phát triển và dữ liệu huấn luyện không đổi. Kết quả ở mục 8 được chạy với prompt trước các
bổ sung này và **không chạy lại**. Báo cáo LaTeX đã ghi rõ ngoại lệ này ở mục 3.1.

---

## 10. Hạn chế và đe doạ tính hợp lệ (mục 5.8.5)

**Bên trong:**

1. Tập phát triển được dùng để chỉnh, nên số trên tập phát triển là lạc quan.
2. Mẫu huấn luyện viết sau khi thấy tập phát triển; em chủ ý giữ 9 mẫu huấn luyện gần tập kiểm tra.
3. Giai đoạn 2 chạy sau khi đã thấy kết quả kiểm tra giai đoạn 1; không có tập kiểm tra sạch thứ hai.
4. Ưu tiên mềm làm bộ đánh giá bắt lỗi bỏ điều kiện thành công nhiều hơn câu hỏi chọn ngẫu nhiên.
5. Mỗi cấu hình chạy một lần. Trên tập phát triển, dao động giữa các lần chạy khoảng 9 câu.
6. SQL chuẩn của hai mẫu "lớn nhất" trả cả mã giao dịch lẫn số lượng, trong khi 10/26 câu chỉ hỏi số lượng. Với
   số đo phụ tính cho trường hợp này, mức tăng của 3B thành 27 / 14, **p = 0,060**.
7. SQL chuẩn và dự đoán dùng cùng tập địa chỉ của KB, nên EX không phát hiện được địa chỉ KB bỏ sót.
8. Không hiệu chỉnh cho nhiều phép so sánh.

**Bên ngoài:**

- Bộ đánh giá sinh từ 40 mẫu, không phải câu hỏi thật của người dùng.
- Hai tháng dữ liệu, sáu bảng, một chuỗi khối; KB và dữ liệu huấn luyện dựa trên tháng 9.
- 169 thực thể; sàn giao dịch chỉ có cận dưới.
- Hai mô hình cùng họ Qwen2.5-Coder.
- Chưa hỗ trợ câu so sánh hai khoảng thời gian (bộ liên kết chỉ giữ một biểu thức thời gian mỗi câu).

---

## 11. Hướng phát triển

| Vấn đề | Hướng giải quyết |
|---|---|
| Mẫu xa cần khung SQL mới | Thêm các khung còn thiếu vào dữ liệu huấn luyện, nhưng phải đo trên một tập kiểm tra mới |
| Lỗi bộ liên kết | Xử lý từ viết hoa đầu câu; nới cửa sổ cho tên dài; thử biểu diễn vector đa ngữ thay khớp mờ |
| Sàn giao dịch là tập mở | Gom cụm ví nạp tiền bằng luồng tiền (ví nạp → ví nóng); dùng 19.027 ví "Bitget Dep" có nhãn để đo độ bao phủ |
| Bộ đánh giá sinh từ mẫu | Thu thập câu hỏi thật; sửa SQL chuẩn của hai mẫu "lớn nhất" |
| Phạm vi dữ liệu | Cập nhật KB theo tháng mới; hỗ trợ câu so sánh hai khoảng; thêm bảng `logs`, `traces` |

---

## 12. Xin ý kiến thầy

1. **Tên đề tài:** báo cáo giữ tên đã đăng ký và nêu phạm vi thu hẹp ngay đầu Chương 1. Cách này đã phù hợp
   chưa, hay em cần làm thủ tục điều chỉnh tên đề tài?
2. **Tài liệu tham khảo dạng trang web:** 12/43 mục là đặc tả và tài liệu phần mềm (Ethereum Yellow Paper,
   ERC-20, llama.cpp, PEFT, nhãn Etherscan...). Hướng dẫn của trường hạn chế trích dẫn trang web; thầy có chấp
   nhận các mục này không?
3. **Khai báo công cụ hỗ trợ:** báo cáo chưa có mục khai báo việc dùng công cụ hỗ trợ. Khoa có yêu cầu mục này
   không, và nên đặt ở đâu?
4. **Kho mã công khai:** kho chưa có file giấy phép, và có chứa tên nhãn địa chỉ lấy từ Etherscan (qua
   eth-labels, giấy phép MIT). Em có nên thêm giấy phép, hay giới hạn quyền truy cập kho?
5. **Giao diện web và phép thử câu hỏi tự do (mục 9):** có nên đưa vào báo cáo, hoặc demo trong buổi bảo vệ
   không?
6. **Kết quả sau các quy tắc mới (mục 9.3):** em có nên chạy lại tập kiểm tra với prompt mới không? Nếu chạy
   lại, đó là lần thứ ba nhìn tập kiểm tra, nên em đang giữ kết quả cũ và ghi rõ ngoại lệ.

## 13. Việc còn lại

- Viết lời cảm ơn.
- Điền thông tin bìa: họ tên, email, ngành, học hàm học vị và họ tên giảng viên hướng dẫn, khoa, tháng năm.
- Ký trang tóm tắt.
- Chuẩn bị slide bảo vệ.
