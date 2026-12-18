# Báo cáo tiến độ và kết quả đồ án

**Đề tài đã đăng ký:** Phân tích dữ liệu Blockchain và ứng dụng
**Nội dung thực hiện:** hệ thống hỏi đáp Text-to-SQL song ngữ Việt–Anh trên dữ liệu Ethereum, chạy trên máy
cá nhân bằng mô hình ngôn ngữ nhỏ.
**Ngày:** 11/12/2026

## 1. Tóm tắt

- Hệ thống nhận câu hỏi tiếng Việt hoặc tiếng Anh, sinh câu SQL, chạy trên cơ sở dữ liệu Ethereum hai tháng
  (9 và 10/2026, 347,8 triệu dòng) và trả kết quả.
- Mô hình là Qwen2.5-Coder 1,5B và 3B, lượng tử hoá 4 bit, chạy trên GPU GTX 1650 4 GB.
- Trên tập kiểm tra 328 câu với dữ liệu hai tháng, mô hình 3B đúng 77,1% câu; sau tinh chỉnh LoRA đúng 80,8%.
  Mô hình 1,5B tăng từ 66,2% lên 79,9%.
- Báo cáo LaTeX đã hoàn chỉnh: 111 trang, 6 chương, 3 phụ lục, 43 tài liệu tham khảo. Mã nguồn công khai tại
  `github.com/vovi102/eth-nl2sql`.

## 2. Bài toán

Dữ liệu Ethereum công khai, nhưng cơ sở dữ liệu chỉ lưu địa chỉ, không lưu tên. Câu hỏi "Tornado Cash nhận
bao nhiêu ETH trong tuần đầu tháng 9?" chỉ trả lời được khi biết đủ 63 địa chỉ của Tornado.Cash. Nếu danh sách
địa chỉ sai, câu SQL vẫn chạy và trả về một con số sai mà người hỏi không nhận ra.

Các phương pháp Text-to-SQL hiện có tìm giá trị bằng cách khớp chuỗi trong chính cơ sở dữ liệu. Cách này không
dùng được ở đây vì hai lý do:

- Tên sàn giao dịch và giao thức không nằm trong cơ sở dữ liệu.
- Tháng 9/2026 có 1.200 token cùng mang ký hiệu USDT, chỉ một token là thật.

Ngoài ra, phần lớn các phương pháp đó cần mô hình lớn và nhiều lượt gọi, không chạy được trên máy cá nhân.

## 3. Cách làm

Mỗi câu hỏi đi qua bốn bước:

1. **Liên kết thực thể (không dùng mô hình ngôn ngữ).** Bộ liên kết tìm các tên riêng trong câu ("Tornado
   Cash", "USDT", "các DEX lớn") và tra trong cơ sở tri thức đã duyệt để lấy danh sách địa chỉ. Bộ liên kết
   chấm điểm ứng viên, ưu tiên token có nhiều hoạt động, và trả về "không tìm thấy" (NIL) khi tên không có
   trong cơ sở tri thức.
2. **Khối gợi ý với ký hiệu giữ chỗ.** Kết quả liên kết được đưa vào prompt dưới dạng ký hiệu `{E1}`, không
   chép danh sách địa chỉ. Một câu hỏi về "năm DEX lớn nhất" có tới 4.608 địa chỉ, chép vào sẽ vượt ngữ cảnh
   của mô hình.
3. **Sinh SQL.** Mô hình được gọi một lần cho mỗi câu, và hỏi lại tối đa một lần nếu SQL lỗi.
4. **Thực thi.** Hệ thống thay `{E1}` bằng danh sách địa chỉ thật rồi chạy SQL trên DuckDB.

Đồ án có hai giai đoạn:

- **Giai đoạn 1:** chỉ viết prompt, không huấn luyện.
- **Giai đoạn 2:** tinh chỉnh LoRA chính hai mô hình đó trên 1.968 câu huấn luyện (GPU T4 của Kaggle), giữ
  nguyên prompt, môi trường chạy và cách chấm.

## 4. Dữ liệu và bộ đánh giá

| Thành phần | Quy mô |
|---|---|
| Cơ sở dữ liệu DuckDB | 6 bảng; tháng 9: 161,2 triệu dòng, khớp BigQuery ở 553 giá trị tổng hợp; hai tháng 9–10: 347,8 triệu dòng |
| Cơ sở tri thức | 169 thực thể và 21 lớp đã duyệt tay; 43.717 địa chỉ và 47.535 bí danh sinh tự động; 36 nghĩa thuộc tính |
| Bộ đánh giá | 505 câu song ngữ từ 40 mẫu: 177 câu phát triển, 328 câu kiểm tra; có SQL chuẩn và nhãn liên kết chuẩn; gồm câu NIL và câu không hỗ trợ |
| Dữ liệu huấn luyện | 1.968 câu từ 30 mẫu riêng, không trùng mẫu với tập kiểm tra; 20 thực thể giữ riêng không xuất hiện khi huấn luyện |

Tập phát triển và tập kiểm tra chia theo mẫu câu hỏi. Mẫu của tập kiểm tra được chia tiếp thành "mẫu gần"
(có khung SQL giống mẫu huấn luyện) và "mẫu xa" (khung SQL chưa gặp khi huấn luyện).

## 5. Kết quả chính

Độ đo chính là độ chính xác thực thi (EX): tỉ lệ câu mà SQL sinh ra trả về đúng kết quả của SQL chuẩn.

### 5.1. Sinh SQL trên tập kiểm tra (328 câu)

| Cấu hình | Dữ liệu hai tháng | Tháng 9 (kết quả chính trong báo cáo) |
|---|---|---|
| 3B, chỉ prompt | 0,771 | 0,768 |
| 3B + LoRA | 0,808 | 0,814 |
| 1,5B, chỉ prompt | 0,662 | 0,613 |
| 1,5B + LoRA | 0,799 | 0,808 |

### 5.2. Bộ liên kết thực thể

Trên tập kiểm tra tháng 9: F1 nhận diện tên riêng 0,982, chọn đúng thực thể ở 287/290 tên (0,990), nhận ra cả
16/16 tên không có trong cơ sở tri thức. Trên dữ liệu hai tháng, F1 là 0,972.

### 5.3. Thành phần nào quyết định kết quả (tháng 9, mô hình 3B)

| Thử nghiệm | Kết quả |
|---|---|
| Bỏ khối gợi ý | EX giảm từ 0,768 còn 0,015: khối gợi ý là thành phần quyết định |
| Ký hiệu giữ chỗ so với chép thẳng địa chỉ | 198 so với 180 câu đúng trên 261 câu, p = 0,0039 (kiểm định McNemar) |
| Dùng nhãn liên kết chuẩn thay cho bộ liên kết | 0,790 so với 0,768, chưa có ý nghĩa thống kê: lỗi còn lại chủ yếu nằm ở bước sinh SQL |

### 5.4. Nhận định

- Mô hình nhỏ chạy cục bộ trả lời đúng phần lớn câu hỏi có tên riêng, khi việc tìm địa chỉ được giao cho bộ
  liên kết dựa trên cơ sở tri thức.
- LoRA giúp mô hình 1,5B rõ rệt (64 câu tốt lên, 0 câu xấu đi): sau tinh chỉnh, 1,5B ngang 3B.
- Với 3B, LoRA chỉ giúp ở mẫu gần (157 → 172 trên 180 câu); ở mẫu xa số câu đúng giữ nguyên 63/116. Ở 4 mẫu
  xa cần khung SQL chưa gặp, cả hai mô hình sau tinh chỉnh đều đúng 0 câu. Nói cách khác, LoRA dạy mô hình dùng
  tốt các khung SQL đã học, nhưng không tổng quát hoá sang khung mới.

## 6. Phần làm thêm sau bản báo cáo ngày 22/11

1. **Giao diện web hỏi đáp chạy cục bộ.** Người dùng gõ câu hỏi, xem kết quả liên kết, câu SQL và bảng kết
   quả; kết quả có thể vẽ thành 7 loại biểu đồ (đường, cột, cột chồng, thanh, tỉ trọng, phân tán, histogram).
   Giao diện chạy trên dữ liệu hai tháng. Phần này chưa được mô tả trong báo cáo.
2. **Thử với câu hỏi diễn đạt khác mẫu.** Em thử 38 câu hỏi viết tự do qua giao diện. Ban đầu 3B + LoRA chỉ
   đúng 13/38 câu, phần lớn lỗi do bộ liên kết và khối gợi ý chứ không do mô hình. Sau khi bổ sung quy tắc cho
   bộ liên kết và khối gợi ý, 3B + LoRA đúng 26/38 câu, 3B không LoRA đúng 23/38 câu. Đây là phép thử không
   chính thức, không thay kết quả trên bộ đánh giá.
3. **Bổ sung quy tắc cho câu hỏi về nhiều token hoặc nhiều thực thể cùng lúc**, và cho câu xếp hạng không nêu
   địa chỉ (ví dụ "20 ví gửi nhiều giao dịch nhất"). Các quy tắc này làm thay đổi prompt của 13 câu kiểm tra
   tháng 9 và 15 câu kiểm tra hai tháng; kết quả không chạy lại. Báo cáo đã ghi rõ ngoại lệ này ở mục 3.1.

## 7. Hạn chế đã nêu trong báo cáo

- Mức tăng của 3B nhờ LoRA chưa vững về thống kê: p = 0,024 theo EX chính thức, p = 0,060 khi tính số đo phụ,
  và p = 0,081 trên dữ liệu hai tháng.
- Bộ đánh giá sinh từ mẫu câu, không phải câu hỏi thật của người dùng. Hai mẫu "lớn nhất" có lỗi ở SQL chuẩn;
  em giữ nguyên và báo cáo thêm một số đo phụ.
- Bộ liên kết đọc nhầm chữ "Rank" ở đầu câu thành tên riêng (5 câu bị từ chối), và cắt tên dài hơn 5 từ.
- Sàn giao dịch tập trung có tập địa chỉ không đầy đủ, nên kết quả về sàn chỉ là cận dưới.
- Mỗi cấu hình chỉ chạy một lần; không hiệu chỉnh cho nhiều phép so sánh.

## 8. Xin ý kiến thầy

1. **Tên đề tài:** báo cáo giữ tên đã đăng ký và nêu phạm vi thu hẹp ngay đầu Chương 1. Cách này đã phù hợp
   chưa, hay em cần làm thủ tục điều chỉnh tên đề tài?
2. **Tài liệu tham khảo dạng trang web:** 12/43 mục là đặc tả và tài liệu phần mềm (Ethereum Yellow Paper,
   ERC-20, llama.cpp, PEFT, nhãn Etherscan...). Hướng dẫn của trường hạn chế trích dẫn trang web; thầy có chấp
   nhận các mục này không?
3. **Khai báo công cụ hỗ trợ:** báo cáo chưa có mục khai báo việc dùng công cụ hỗ trợ. Khoa có yêu cầu mục này
   không, và nên đặt ở đâu?
4. **Kho mã công khai:** kho chưa có file giấy phép, và có chứa tên nhãn địa chỉ lấy từ Etherscan (qua
   eth-labels, giấy phép MIT). Em có nên thêm giấy phép, hay giới hạn quyền truy cập kho?
5. **Demo:** có nên đưa giao diện web vào báo cáo, hoặc demo trong buổi bảo vệ không?

## 9. Việc còn lại

- Viết lời cảm ơn.
- Điền thông tin bìa: họ tên, email, ngành, học hàm học vị và họ tên giảng viên hướng dẫn, khoa, tháng năm.
- Ký trang tóm tắt.
- Chuẩn bị slide bảo vệ.
