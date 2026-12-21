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

Đáp án chuẩn dùng hai quy ước của KB:
- tập địa chỉ của một thực thể gồm cả các thực thể con, qua `parent_id` và `canonical_id`;
- thành viên của một lớp được gộp lên tổ tiên cao nhất có cùng lớp; nhóm chỉ tính các địa chỉ có
  lớp đó; hợp đồng token bị loại; xếp hạng theo số lần được gọi, hoà thì theo id.

Nếu không nêu hai quy ước này, A2 không thể khớp đáp án ngay cả khi tra tên đúng (phản biện
20/12/2026: 10/50 cụm thực thể và 28/28 cụm lớp trên dev bị lệch). Vì vậy prompt hệ thống của A2
nêu đủ cả hai quy ước.

Kiểm thử `test_the_a2_conventions_give_the_gold_addresses` viết hai câu SQL chỉ dựa trên lời các
quy tắc A2, và hai câu này cho đúng tập địa chỉ của đáp án:
- 78/78 cụm thực thể và lớp của dev hai tháng;
- kiểm một lần trên test: 144/144.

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

(Điền ở việc 09, trước khi chạy tập kiểm tra: SHA256 của các file prompt dev và test, giờ khoá.)
