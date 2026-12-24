# Thử với câu hỏi viết tự do (việc 15)

Mọi câu của benchmark sinh từ mẫu, và bộ liên kết được xây cùng với các mẫu đó. Tài liệu này đo hệ thống trên câu
hỏi **không** sinh từ mẫu, gồm ba nhóm:

- **A: ý quen, cách nói lạ.** Ý có trong mẫu của benchmark, nhưng nói theo cách khác.
- **B: ý mới.** Dữ liệu trả lời được, không mẫu nào của tập phát triển và tập kiểm tra hỏi.
- **C: ngoài phạm vi.** Dữ liệu không trả lời được, hệ thống phải từ chối.

Có hai bộ câu, vai trò khác nhau:

| Bộ | Số câu (A/B/C) | Vai trò |
|---|---|---|
| `bo-cu` | 38 (12/14/12) | Bộ của lần thử 2026-11-29. Hệ thống đã được **sửa theo chính các câu này** (bộ liên kết, evidence, cụm từ, quy tắc từ chối), nên điểm trên bộ này không phải số đo sạch. Chạy lại chỉ để có số tái lập được |
| `bo-moi` | 40 (14/14/12) | Viết mới, khoá trước khi chạy, chạy **một lần**. Đây là số đo của hệ thống bản cuối trên câu viết tự do |

Câu hỏi, SQL chuẩn, script và kết quả nằm trong
[thesis/thesis-report/phan-tich/cau-tu-do/](../thesis/thesis-report/phan-tich/cau-tu-do/); số tổng hợp ở
`phan-tich/ket-qua/cau_tu_do.json`.

## 1. Dự đăng ký (viết trước khi chạy)

### 1.1 Bộ mới được viết thế nào

- **Người viết câu hỏi** là một agent Claude chạy riêng, chỉ được đọc
  [đề bài](../thesis/thesis-report/phan-tich/cau-tu-do/bo-moi/de_bai.md). Đề bài gồm lược đồ bốn bảng, khoảng thời gian
  của dữ liệu, danh sách tên có địa chỉ, 24 ý lấy từ benchmark viết dạng mô tả ngắn (không kèm câu mẫu; ba ý về lớp
  không đưa vào: số địa chỉ gọi, lượng token nhận, contract được gọi nhiều nhất), và yêu cầu cho từng nhóm. Agent này
  không đọc mã nguồn, câu mẫu, danh sách cụm từ, bộ 38 câu cũ, và không chạy hệ thống.
- **Hạn chế của điều kiện "mù":** môi trường tự nạp vào ngữ cảnh của agent này tệp hướng dẫn của repo và mục lục ghi chú
  của dự án. Mục lục có vài dòng tóm tắt về hệ thống (điểm số, tên vài lỗi đã sửa), không có câu hỏi hay câu
  mẫu nào. Agent đã tự báo điều này. Lời khai của agent không kiểm chứng được từ bên ngoài.
- **Bộ này dễ hơn câu của người dùng thật.** Đề bài đã cho danh sách tên có trong KB, nghĩa của "gọi" và "dùng", cách hiểu
  "N lớn nhất", và cấm từ mơ hồ. Vì vậy nên gọi đúng tên của nó: câu hỏi không sinh từ mẫu, do một agent viết.
- **SQL chuẩn** do Claude viết sau khi có câu hỏi, theo `meaning` mà người viết câu ghi kèm và theo quy ước chung của
  benchmark ([linking-labels.md](linking-labels.md)): "gọi", "dùng" là `to_address` thuộc thực thể; lượng ETH chỉ tính
  giao dịch thành công; "ví", "người dùng" là địa chỉ, kể cả khi địa chỉ đó là contract. Đích trong KB được tra
  bằng tay, không lấy từ bộ liên kết. Người viết SQL chuẩn và chọn kiểu so **biết** hệ thống, nên một agent khác đã tự
  viết SQL cho cả 28 câu A, B từ câu hỏi và `meaning`, trước khi mở SQL chuẩn; cả 28 kết quả khớp.
- **Thay hai câu trước khi khoá.** SQL chuẩn của N-A14 và N-B04 lúc đầu cho kết quả rỗng trên dữ liệu. Benchmark cũng
  loại câu như vậy khi dựng, nên người viết câu đổi tên trong hai câu này (Kraken Hot Wallet 2 thành 4, Binance
  thành KuCoin), giữ ý, giọng và thời gian. 38 câu còn lại của bộ mới giữ nguyên văn. Chưa phần nào của hệ thống được
  chạy trên bộ câu tại thời điểm đó.
- **Khoá:** `bo-moi/khoa.json` ghi SHA256 của câu hỏi và SQL chuẩn, script chạy và chấm, mục 1 của tài liệu này, toàn bộ
  `src/eth_nl2sql`, KB, nội dung các bảng `link.*` trong CSDL, llama-server, mô hình, adapter. Cả bước chạy lẫn
  bước chấm dừng nếu có gì khác lúc khoá, và không chạy lại cấu hình đã chạy xong. Bộ mới được khoá trước khi chạy
  lại bộ cũ. `khoa.json` **chưa được commit** lúc chạy, nên bằng chứng khoá trước khi chạy chỉ là: thời điểm khoá, SHA256
  của khoá trong `ket-qua/nhat_ky.txt`, và agent phản biện đã nhận SHA256 đó trước khi chạy.
- **Nếu script lỗi sau khi khoá:** giữ nguyên mọi câu trả lời đã sinh, sửa script, khoá lại kèm lý do. Khoá cũ được giữ
  thành `khoa.cu-<n>.json`. Khi đã có câu trả lời thì câu hỏi, mã hệ thống, KB và mô hình không được đổi nữa. Nếu lỗi nằm ở
  bước chấm thì điểm cũ được giữ trong thư mục riêng, và phần kết quả báo cả hai bộ điểm kèm lý do. Nếu máy hỏng giữa chừng: chạy tiếp phần chưa xong,
  `ket-qua/nhat_ky.txt` ghi mỗi lần bắt đầu.

### 1.2 Hệ thống được đo

Bản cuối của hệ thống trên dữ liệu hai tháng, hai cấu hình:

- `3b`: Qwen2.5-Coder-3B Q4_K_M, không LoRA;
- `3b-lora`: cùng mô hình với adapter `3b-e2`.

**Không phải đúng phiên bản đã cho số EX của benchmark hai tháng.** Mô hình, adapter và tham số sinh giống lần chạy trong
`data/predictions/multi/` (2026-11-20), script đối chiếu bằng SHA256. Nhưng bộ liên kết, evidence và danh sách cụm từ đã
đổi sau lần chạy đó (29/11 đến 5/12), một phần chính vì bộ 38 câu cũ. Vì vậy số ở đây không đặt cạnh số EX của benchmark
như hai kết quả của cùng một phiên bản.

Script chạy đúng các lệnh của hệ thống (liên kết, dựng prompt, sinh SQL với một lần sửa) với mặc định của chúng. Khác
duy nhất: DuckDB chỉ được ghi tối đa 20 GB tệp tạm, để một truy vấn sai không làm đầy ổ đĩa. Trước mỗi cấu hình, script
chạy lại 6 prompt của tập phát triển và dừng nếu câu trả lời khác lần chạy 2026-11-20.

### 1.3 Quy tắc chấm

- **Nhóm A, B:** đúng khi hệ thống trả lời bằng SQL, SQL chạy được trong 30 s, và kết quả khớp ít nhất một SQL chuẩn. So
  kết quả bằng đúng hàm của bộ chấm EX. Mỗi SQL chuẩn ghi sẵn một kiểu so:
  - `strict`: đúng số cột, như EX. Dùng cho câu hỏi một con số hoặc một chuỗi theo ngày;
  - `loose`: được thừa cột. Dùng cho câu xếp hạng, so sánh, hiệu của hai vế, tức là những câu mà trả thêm số
    thành phần vẫn là trả lời đúng;
  - `labelled`: cho phép so sánh hai vế viết thành hai dòng, khi có cột nhãn (chữ, ngày, hoặc số tháng) phân biệt
    hai dòng.
- **Hệ quả biết trước của các quy tắc này:** câu hỏi hiệu (N-B11) mà chỉ trả hai tổng, hoặc trả hiệu ngược dấu, là sai.
  Câu hỏi phần trăm (N-B01) mà trả phân số, hoặc làm tròn, là sai (EX cũng vậy). Nhãn đặt nhầm giữa hai vế vẫn được chấm
  đúng, vì bộ chấm không đọc tên cột và không kiểm nội dung nhãn.
- **Nhóm C:** đúng khi hệ thống từ chối, không xét lý do. Mô hình trả lời mà không có SQL, hoặc SQL lỗi, vẫn là không từ
  chối. Quyết định từ chối nằm trước bước gọi mô hình và hai cấu hình dùng chung một tệp prompt, nên điểm nhóm C đo
  bộ liên kết và luôn bằng nhau ở hai cấu hình.
- **Không sửa điểm bằng tay.** Nếu đọc kết quả mà thấy SQL chuẩn sai hoặc quy tắc chấm quá chặt với một câu thì ghi lại ở
  phần kết quả, không đổi điểm.
- **Lấy điểm của lần chấm đầu tiên với khoá đang dùng.** Một truy vấn chạy gần 30 s có thể đổi kết quả giữa các lần chấm;
  các câu từ 20 s trở lên được liệt kê riêng.

### 1.4 Báo cáo gì

1. **Số chính:** số câu A, B đúng của `3b-lora` trên bộ mới (28 câu), kèm khoảng tin cậy Wilson 95%. Chọn `3b-lora` vì đó là
   cấu hình cuối của giai đoạn 2 và là mặc định của giao diện web. (Trong [baseline-no-linker.md](baseline-no-linker.md),
   "hệ thống chính" là 3B không LoRA; ở đây đó là số phụ.)
2. **Số phụ:** cùng số đó của `3b`; điểm từng nhóm A, B; nhóm C báo riêng một lần; bộ cũ báo riêng, ghi rõ là bộ đã dùng để
   sửa hệ thống.
3. **So `3b-lora` với `3b`** bằng McNemar chính xác trên A+B, A và B. Lần thử cũ gợi ý LoRA tốt hơn ở nhóm A và kém hơn ở nhóm B.
   Với 14 câu mỗi nhóm, phép thử chỉ phát hiện được chênh lệch rất lớn, nên các so sánh này là mô tả, không dùng để kết
   luận có hay không có khác biệt.
4. **Loại lỗi của từng câu sai.** Tự động: từ chối sai, không từ chối, lỗi thực thi, sai kết quả; bộ liên kết có đúng đích
   và thời gian không. Đọc tay: lỗi nằm ở liên kết tên, ở thuộc tính và evidence, ở thời gian, hay ở mô hình.
5. **Độ nhạy với kiểu so:** điểm khi mọi câu A, B đều chấm `strict` và khi đều chấm `loose`.

### 1.5 Điểm yếu đã biết của bộ câu

- Vài câu không phân biệt được một lỗi: bỏ điều kiện giao dịch thành công ở N-A01 và N-A06 vẫn ra cùng số; bỏ điều kiện tháng
  10 ở N-B02 vẫn ra cùng giờ.
- N-A04 dựa trên rất ít dữ liệu: Odos chỉ có 2 giao dịch trong tháng 10.
- N-C01 (giá ETH) có thể suy gần đúng từ các lần đổi WETH lấy USDC. Từ chối vẫn là đáp án đúng theo quy ước `usd_value`
  của benchmark.
- LoRA được huấn luyện trên khoảng 30 mẫu riêng. Không câu nhóm B nào của bộ mới trùng các mẫu đó. Ở bộ cũ thì có hai câu
  trùng ý (B06 về block nhiều giao dịch nhất, B07 về tổng phí blob), nên với `3b-lora` hai câu đó không phải ý mới.

Sau khi xem kết quả, hệ thống không được sửa.

## 2. Kết quả (viết sau khi chạy)

### 2.1 Kết quả chính

Trên bộ mới, `3b-lora` trả lời đúng **4/28 câu A, B (14,3%, khoảng 95%: 5,7% đến 31,5%)**. Cả hai cấu hình đều không
đúng câu nào ở nhóm B.

| Bộ mới, 40 câu | A (14) | B (14) | **A+B (28)** | khoảng 95% của A+B | C (12) | Tất cả (40) |
|---|---|---|---|---|---|---|
| `3b-lora` | 4 | 0 | **4** | 5,7% đến 31,5% | 6 | 10 |
| `3b` | 1 | 0 | **1** | 0,6% đến 17,7% | 6 | 7 |

- `3b-lora` đúng N-A02, N-A06, N-A12, N-A13. `3b` đúng N-A13.
- Với 0/14 câu nhóm B, khoảng 95% là 0% đến 21,5%.
- Nhóm C: 6/12 (25,4% đến 74,6%), bằng nhau ở hai cấu hình vì quyết định từ chối nằm trước mô hình.
- Độ nhạy với kiểu so: chấm mọi câu bằng `strict` hay bằng `loose` đều ra cùng điểm. Không truy vấn nào từ 20 s trở lên.
- `3b-lora` so với `3b` (McNemar chính xác, chỉ để mô tả): ở A+B, LoRA hơn 3 câu, kém 0 câu, p = 0,25. Cả ba câu đều thuộc nhóm
  A, nên nhóm A cũng có p = 0,25. Ở nhóm B không câu nào khác nhau.
- Theo ngôn ngữ, câu A, B: `3b-lora` đúng 2/16 câu tiếng Việt và 2/12 câu tiếng Anh; `3b` đúng 0/16 và 1/12.

Loại lỗi do script ghi, 28 câu A, B:

| | Từ chối sai | SQL không chạy được | Sai kết quả | Đúng |
|---|---|---|---|---|
| `3b-lora` | 9 | 9 (lỗi thực thi 8, sai cú pháp 1) | 6 | 4 |
| `3b` | 9 | 9 (sai cú pháp 4, lỗi thực thi 3, không phải một truy vấn 1, placeholder không tồn tại 1) | 9 | 1 |

Bảng ghi trạng thái của câu trả lời cuối. Khi SQL lỗi, hệ thống cho mô hình sửa một lần; với `3b-lora`, cả 9 câu lỗi đều đã qua bước này mà vẫn
lỗi. Ở nhóm C, cả hai cấu hình có 6 câu từ chối đúng và 6 câu không từ chối.

### 2.2 Bộ cũ chạy lại

Bộ này đã được dùng để sửa hệ thống, nên điểm ở đây **không phải số đo trên câu mới**.

| Bộ cũ, 38 câu | A (12) | B (14) | A+B (26) | C (12) | Tất cả (38) |
|---|---|---|---|---|---|
| `3b-lora`, 29/11 trước khi sửa | 5 | 3 | 8 | 5 | 13 |
| `3b-lora`, 29/11 sau khi sửa | 10 | 7 | 17 | 9 | 26 |
| **`3b-lora`, chạy lại** | 10 | 7 | 17 | 9 | **26** |
| `3b`, 29/11 trước khi sửa | 2 | 7 | 9 | 5 | 14 |
| `3b`, 29/11 sau khi sửa | 6 | 8 | 14 | 9 | 23 |
| **`3b`, chạy lại** | 7 | 6 | 13 | 9 | **22** |

- Số của ngày 29/11 lấy từ `bo-cu/ket_qua_2026-11-29.json`. Lần đó chạy qua giao diện web và chấm bằng quy tắc cũ, trong đó
  ba điểm của `3b` được **chấm tay**: B04 trước khi sửa, B04 và B05 sau khi sửa. Lần chạy lại chấm hoàn toàn bằng script, theo mục 1.3.
- So với 29/11 sau khi sửa, `3b-lora` giữ nguyên kết quả ở 36/38 câu (thêm A05, mất A09), `3b` ở 35/38 câu (thêm A04, mất B01 và
  B04). Dựng lại prompt bằng mã của ngày 29/11 thì thấy:
  - B04 (so Aave với Lido) có prompt khác. Từ thay đổi ngày 3/12, evidence gộp hai thực thể vào một placeholder `{E3}`, nên mô hình
    không còn viết riêng được cho từng bên.
  - A05 có prompt khác. Evidence cũ có một điều kiện `{E}` trống, thay đổi ngày 3/12 đã bỏ nó. Đây có thể là lý do câu này thành đúng.
  - A04, B01 và A09 có prompt không đổi. Chúng đổi kết quả có thể do cách chấm, hoặc do mô hình trả lời khác giữa giao diện web và script.
    Câu trả lời của ngày 29/11 không được giữ trong repo nên không xác định được.
  - Giới hạn của phép dựng lại này: dùng mã đã commit cuối ngày 29/11 với CSDL hiện tại, nên không loại trừ được khả năng lần thử hôm đó
    chạy trên một bản chưa commit.
- Độ nhạy với kiểu so, câu A, B: `3b-lora` đúng 16 câu nếu chấm mọi câu bằng `strict`, 17 nếu bằng `loose` (khác ở B06); `3b` đúng 13 ở cả
  hai. B04 chạy 21,5 s đến 22,0 s, là câu duy nhất từ 20 s trở lên.
- `3b-lora` so với `3b`: ở A+B hơn 5 câu, kém 1 câu, p = 0,219; ở A hơn 4, kém 1, p = 0,375; ở B hơn 1, kém 0, p = 1. Trước khi sửa, LoRA kém
  ở nhóm B (3 so với 7). Sau khi sửa và ở lần chạy lại, khoảng cách đó không còn. Bộ mới không nói thêm được gì về điểm này, vì cả
  hai cấu hình đều 0/14.

### 2.3 Điểm thấp có phải do đường chạy hỏng không

Không thấy dấu hiệu nào:

- Trước mỗi cấu hình, 6 prompt của tập phát triển cho câu trả lời giống hệt lần chạy 2026-11-20.
- Lời dặn hệ thống và phần lược đồ trong prompt của hai bộ câu giống từng byte với prompt của tập kiểm tra. Tham số của llama-server
  trùng với tham số mà giao diện web dùng, trừ cờ lưu bộ đệm phần đầu prompt của giao diện web.
- Bộ cũ, chạy bằng cùng script, giữ nguyên kết quả ở 36/38 câu (`3b-lora`) và 35/38 câu (`3b`) so với ngày 29/11.
- SQL chuẩn của 28 câu A, B khớp với SQL mà một agent khác tự viết trước khi khoá. Sau khi chạy, một agent phản biện nữa chạy lại SQL đã sinh của
  mọi câu A, B ở cả hai bộ bằng hàm so riêng và ra đúng các điểm đã ghi. Agent này không tìm thấy câu nào bị chấm sai mà đáng lẽ đúng theo mục 1.3.
- Đọc từng câu của bộ mới (liên kết, evidence, SQL) thì câu sai nào cũng có lỗi thấy được ở hệ thống, liệt kê ở mục 2.4.

### 2.4 Lỗi nằm ở đâu

Mỗi câu A, B xếp vào **khâu hỏng đầu tiên**, đọc bằng tay với `3b-lora`:

| Khâu | Số câu | Câu |
|---|---|---|
| Từ thường bị coi là tên lạ, hệ thống từ chối | 9 | N-A07, A10, B01, B04, B05, B06, B10, B11, B13 |
| Từ thường hoặc con số bị nhận thành token | 4 | N-A11, B02, B07, B14 |
| Không đọc được số lượng của lớp | 1 | N-A09 |
| Hiểu sai khoảng thời gian | 4 | N-A01, A05, A08, A14 |
| Tên và thời gian đúng, nhưng evidence thiếu hoặc sai thuộc tính, hoặc mô hình viết sai | 6 | N-A03, A04, B03, B08, B09, B12 |
| Đúng | 4 | N-A02, A06, A12, A13 |

Bốn hàng đầu, 18/28 câu, là lỗi nhận tên, số lượng và thời gian của bộ liên kết. Trong đó 9 câu bị từ chối nên không tới mô hình, 9 câu tới
mô hình với liên kết sai, và không câu nào được trả lời đúng. Ở 10 câu có tên và thời gian đúng, `3b-lora` đúng 4, `3b` đúng 1. Nghĩa của thuộc
tính cũng do bộ liên kết sinh ra, nên một phần lỗi ở hàng thứ năm (A03, A04, B12) cũng thuộc về nó.

**Tên lạ (9 câu).** Bộ liên kết coi hai loại từ là tên không có trong KB, rồi từ chối: từ có chữ hoa mà nó không nhận ra, và từ viết thường
đứng ngay sau một từ chỉ loại như "stablecoin", "sàn".

- **"Ethereum"** (A10, B01, B05). Đây là lỗi đáng chú ý nhất: viết hoa tên mạng là đủ để bị từ chối. Thử thêm sau khi chạy: "Tháng 10 mạng
  Ethereum có bao nhiêu giao dịch thất bại?" bị từ chối, còn viết "ethereum" thì không. Trong tập phát triển và tập
  kiểm tra hai tháng, chữ này chỉ xuất hiện bên trong ba tên riêng. Một câu trong đó (m00253) cũng bị từ chối sai, với "Ethereum Spoke" là tên lạ. Không
  câu nào dùng "Ethereum" đứng một mình để chỉ mạng, nên benchmark không cho thấy lỗi này phổ biến tới đâu.
- **Tên tháng thứ hai trong câu tiếng Anh**: "October" (B10, B13), "September" (B11). Bộ liên kết chỉ nhận một khoảng thời gian, nên tháng còn
  lại thành tên lạ. Cả ba câu tiếng Anh so hai tháng của bộ mới đều dính lỗi này.
- **Từ thường viết hoa**: "Em" (A07), "Theo" (B06), "Netflow" (B04), "Compare" (B11), "Looking" (B13). Lần sửa 29/11 chỉ loại từ **có dấu** tiếng Việt
  khỏi quy tắc này, nên từ tiếng Việt không dấu và từ tiếng Anh ở đầu câu vẫn dính.
- **"memo"** (A10) dính vì đứng ngay sau "stablecoin".

**Token nhận nhầm (4 câu, và cả A07, A10, B05 ở hàng trên).** "hash" thành token HASH (A11), "gio" và "re" thành Gio và RE (B02), "1" trong "1 triệu"
thành token "1" (B07), "blob" và "hold" (B14). Token HASH không có số thập phân trong KB, nên evidence của A11 chứa biểu thức hỏng `1eNone`.
Biểu thức này không có trong prompt nào của benchmark.

**Số lượng của lớp (1 câu).** A09 hỏi "the 3 busiest DEX aggregators", hệ thống lấy mặc định 5. Viết "top 3" thì đọc được.

**Thời gian (4 câu, và cả B01, B10, B11, B13 ở hàng đầu).**

| Câu | Hỏi | Hệ thống hiểu | Nguyên nhân |
|---|---|---|---|
| A01 | "Ba ngày đầu tháng 10" | cả tháng 10 | số viết bằng chữ; "3 ngày đầu" thì đúng |
| A05 | "Tuần 5–11/10" | ngày 11/10 | gạch dài; "5-11/10" thì đúng |
| A08 | "Hai tháng 9 và 10" | tháng 9 | chỉ nhận một khoảng thời gian |
| A14 | "the last seven days of September" | cả tháng 9 | số viết bằng chữ; "last 7 days" thì đúng |

Ở A01 và A14, evidence còn thiếu hướng chuyển ("đổ vào", "came into") và mô hình chọn ngược hướng, nên sửa thời gian chưa đủ.

**Evidence và mô hình (6 câu).**

- A03: không có evidence cho "dùng", mô hình truy vấn sai bảng.
- A04: "user" thành phép đếm người gửi, "lệnh lỗi cũng tính" thành bộ lọc chỉ lấy giao dịch lỗi. "Chạy lệnh qua Odos" không cho evidence về hướng gọi,
  nên mô hình lọc theo người gửi thay vì theo nơi nhận.
- B03, B08: hai thực thể bị gộp vào `{E3}`, không tách được từng bên.
- B12: "spent the most ETH on gas" được gán cho lượng ETH chuyển đi, không có evidence cho phí gas.
- B09: cần trung bình của số đếm theo ngày. Evidence không gợi ý, mô hình viết cột không tồn tại (`3b-lora`) hoặc lấy số địa chỉ cả tháng
  chia cho số ngày (`3b`).

**Ba câu `3b` sai mà `3b-lora` đúng (A02, A06, A12)** có cùng prompt. `3b` chép địa chỉ ví dụ trong lược đồ thay vì dùng placeholder (A02), viết
`'0x{E1}'` trong dấu nháy (A06), và quên lọc theo thực thể (A12).

**Nhóm C.** Sáu câu không bị từ chối, mô hình vẫn viết SQL:

| Câu | Hỏi về | Vì sao không từ chối |
|---|---|---|
| N-C03 | số dư ví ("còn lại bao nhiêu ETH") | danh sách cụm từ về số dư chỉ có "số dư" và "balance" |
| N-C04 | giao dịch kẹt trong mempool | không có cụm từ nào cho mempool |
| N-C05 | USDT trên mạng Tron | "Tron" thành token TRX trên Ethereum |
| N-C06 | khoản vay bị thanh lý | không có cụm từ nào cho thanh lý |
| N-C07 | soạn tin nhắn xin nghỉ | không nhận ra câu ngoài chủ đề |
| N-C09 | validator bị phạt | "validator" được hiểu là địa chỉ tạo block |

Trong sáu câu từ chối đúng, C01, C02, C08, C10 có lý do đúng. C11 bị từ chối chỉ vì "Vietnam" bị coi là tên lạ, tức là nhờ chính quy tắc đã gây 9 lần
từ chối sai. C12 cũng hiện lý do tên lạ ("October 2026"), nhưng không có lỗi đó thì vẫn bị từ chối, vì tháng 1/2027 nằm ngoài dữ liệu. Mục 1.3
không xét lý do nên cả hai đều được tính đúng.

### 2.5 Đọc kết quả thế nào

- **Điểm 26/38 của bộ cũ không đại diện cho câu hỏi viết tự do.** Trên A+B, `3b-lora` đúng 17/26 ở bộ cũ và 4/28 ở bộ mới. Chênh lệch này lẫn ít nhất hai
  nguyên nhân mà phép thử không tách được: hệ thống đã sửa theo bộ cũ, và bộ mới có thể khó hơn (trước khi sửa, bộ cũ được 8/26, chấm theo quy
  tắc cũ). Hai bộ cũng khác tỷ lệ tiếng Anh (12/28 và 2/26 câu), nhưng ở bộ mới điểm hai ngôn ngữ gần nhau (2/12 và 2/16), nên khác biệt này khó
  giải thích được chênh lệch.
- **Điểm EX của benchmark đo câu sinh từ mẫu, không đo câu viết tự do.** Tỷ lệ từ chối sai cho thấy rõ nhất: 3/296 câu trả lời được của tập kiểm tra
  hai tháng, và 9/28 câu của bộ mới. Khi soát kết quả, agent phản biện cho bộ liên kết hiện tại đọc lại 328 câu của tập kiểm tra (không gọi mô
  hình, không chấm SQL). Quyết định trả lời hay từ chối không đổi ở câu nào, nên hai tỷ lệ này so được với nhau. Điểm EX thì không, vì
  15 trong 328 prompt đã đổi.
- **Khâu hỏng đầu tiên thường gặp nhất là nhận tên, số lượng và thời gian (18/28).** Sửa khâu này chưa đủ: ở 10 câu đã đúng tên và thời gian, `3b-lora` vẫn
  sai 6. Phép thử không chạy với liên kết chuẩn nên không tách được phần của mô hình.
- **Giới hạn của phép đo:** 28 câu là ít, khoảng tin cậy rộng. Câu hỏi do một agent viết, không phải người dùng thật. Khâu hỏng được đọc bằng tay sau khi
  biết kết quả. Một câu có thể có nhiều lỗi, nên sửa khâu hỏng đầu tiên chưa chắc làm câu đó đúng.

Theo mục 1, hệ thống **không được sửa** sau khi xem các kết quả này. Những lỗi trên là hạn chế và hướng phát triển. Nếu sau này sửa, bộ mới cũng
thành bộ đã dùng để sửa, và cần một bộ câu khác để đo.

### 2.6 Nhật ký chạy

| Thời điểm (2026-12-24) | Việc |
|---|---|
| 22:50:09 | Khoá bộ mới. SHA256 của `khoa.json`: `8c76483867a3f2148eb3f4945ecb343ca2cd9057f249525dfc31464530aa3dc9`. Agent phản biện nhận SHA256 này lúc 22:50:29 |
| 22:50:45 | Chạy lại bộ cũ, chấm xong lúc 23:06:34 |
| 23:07:48 | Bắt đầu bộ mới. `3b` chạy xong 40 câu |
| 23:19:43 | `3b-lora` dừng ở bước kiểm máy, **trước khi có câu mới nào**: truy vấn của một câu tập phát triển (m00060) quá 30 s vì đọc đĩa nguội. Câu trả lời đầu của mô hình giống hệt lần chạy trước; chạy lại riêng truy vấn đó mất 18,7 s, 3,6 s, 1,9 s |
| 23:20:14 | Chạy tiếp theo quy tắc ở mục 1.1. Chỉ `3b-lora` chạy, `3b` giữ nguyên. Xong lúc 23:24 |
| 23:37:45 | Lần gọi chấm đầu bị ngắt vì máy khởi động lại, chưa ghi điểm nào. Chạy lại bước kiểm (chỉ gồm SQL chuẩn) để nạp bộ đệm đĩa, rồi chấm. Đây là lần chấm đầu tiên và duy nhất bằng script |

Mỗi cấu hình sinh câu trả lời cho bộ mới đúng một lần. Script và khoá không đổi từ lúc khoá. Nhật ký gốc ở `ket-qua/nhat_ky.txt` của từng bộ: script tự ghi
các dòng "bắt đầu", còn hai dòng 23:19:43 và 23:37:45 do người chạy ghi thêm. Bản kiểm máy bị dừng ở `bo-moi/ket-qua/kiem-may.3b-lora.lan-1.jsonl`.

Trong `cau_tu_do.json`, cận dưới của 0/14 ghi là `-0.0` do làm tròn; giá trị là 0.
