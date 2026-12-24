"""Sinh Figure/loss.tex (Hình fig:loss) từ ket-qua/loss_curve.json.

Chạy sau ch5_so_lieu.py, từ thư mục gốc eth-nl2sql/:
    uv run python thesis/thesis-report/phan-tich/ve_loss.py
rồi:  cd thesis/thesis-report/Figure && pdflatex loss.tex
Nguồn gốc: models/lora/{1.5b,3b}-run/run.json -> log_history (loss từng bước, eval_loss cuối
mỗi epoch) và eval_before (mất mát trên tập theo dõi trước bước đầu).
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "ket-qua" / "loss_curve.json").read_text())


def coords(points) -> str:
    return " ".join(f"({s},{l:.6g})" for s, l in points)


ev = {m: [(0, d["eval_before"][m])] + [tuple(p) for p in d["eval"][m]] for m in ("1.5b", "3b")}
tex = rf"""% Nguồn của Hình fig:loss (Chương 5, mục 5.5.1): mất mát huấn luyện từng bước và mất mát trên
% tập theo dõi (98 ví dụ) trước khi huấn luyện và cuối mỗi epoch, cho hai mô hình.
% File này do thesis-report/phan-tich/ve_loss.py sinh ra từ models/lora/{{1.5b,3b}}-run/run.json;
% không sửa tay. Biên dịch riêng:  cd thesis-report/Figure && pdflatex loss.tex
\documentclass[border=4pt]{{standalone}}
\usepackage[utf8]{{vietnam}}
\usepackage{{times}}
\usepackage{{pgfplots}}
\pgfplotsset{{compat=1.18}}
\begin{{document}}
\begin{{tikzpicture}}
\begin{{semilogyaxis}}[
    width=128mm, height=58mm,
    xmin=0, xmax=234, ymin=5e-6, ymax=1,
    xtick={{0,25,50,75,100,117,150,175,200,234}},
    xlabel={{Bước tối ưu}}, ylabel={{Mất mát (thang log)}},
    legend style={{at={{(0.98,0.97)}}, anchor=north east, font=\footnotesize, draw=black!40}},
    legend cell align=left,
    axis lines*=left, ymajorgrids, grid style={{black!12}},
    x tick label style={{font=\footnotesize}}, y tick label style={{font=\footnotesize}},
  ]
  \addplot[black!45, thin] coordinates {{{coords(d["1.5b"])}}};
  \addplot[black, thin] coordinates {{{coords(d["3b"])}}};
  \addplot[black!45, only marks, mark=square*, mark size=2pt] coordinates {{{coords(ev["1.5b"])}}};
  \addplot[black, only marks, mark=*, mark size=2pt] coordinates {{{coords(ev["3b"])}}};
  \draw[densely dashed, black!50] (axis cs:117,5e-6) -- (axis cs:117,1);
  \legend{{{{Huấn luyện (1,5B)}}, {{Huấn luyện (3B)}}, {{Tập theo dõi (1,5B)}}, {{Tập theo dõi (3B)}}}}
\end{{semilogyaxis}}
\end{{tikzpicture}}
\end{{document}}
"""
out = HERE.parent / "Figure" / "loss.tex"
out.write_text(tex)
print("Đã ghi", out)
