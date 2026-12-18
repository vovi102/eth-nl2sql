# Báo cáo đồ án

Mã nguồn LaTeX và tài liệu viết của đồ án dùng repo này.

| Thư mục / file | Nội dung |
|---|---|
| `thesis-report/` | Quyển đồ án (mẫu SoICT, tiếng Việt). `phan-tich/` là script lấy số liệu từ repo, `nguon-so-lieu.md` ghi nguồn của từng con số, `tltk-kiem-chung.md` ghi kiểm chứng tài liệu tham khảo. |
| `bao-cao-tom-tat/` | Báo cáo tóm tắt. |
| `bao-cao-ky-thuat/` | Báo cáo kỹ thuật. |
| `bao-cao-gui-thay.md`, `bao-cao-ky-thuat-gui-thay.md` | Báo cáo gửi giảng viên hướng dẫn. |

Build (cần TeX Live, backend bibtex): trong từng thư mục chạy
`latexmk -pdf -interaction=nonstopmode -outdir=build main.tex`, PDF ở `build/main.pdf`.
