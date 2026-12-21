"""docs/GameDesign.md → docs/GameDesign.html (읽기용 한 파일 페이지, 왼쪽 목차).

사용: python docs/tools/md2html.py [입력.md] [출력.html]
"""
import sys
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent.parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else DOCS / "GameDesign.md"
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".html")

md = markdown.Markdown(extensions=["tables", "fenced_code", "toc", "sane_lists"],
                       extension_configs={"toc": {"toc_depth": "2-3"}})
body = md.convert(src.read_text(encoding="utf-8"))
title = next((line[2:].strip() for line in src.read_text(encoding="utf-8").splitlines()
              if line.startswith("# ")), src.stem)

CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:"Pretendard","Malgun Gothic",system-ui,sans-serif;line-height:1.7;color:#1f2328;background:#f6f8fa}
nav{position:fixed;top:0;left:0;bottom:0;width:260px;overflow-y:auto;padding:24px 16px;background:#fff;border-right:1px solid #d0d7de;font-size:14px}
nav ul{list-style:none;padding-left:12px;margin:0}nav>div>ul{padding-left:0}
nav a{color:#57606a;text-decoration:none;display:block;padding:2px 0}nav a:hover{color:#0969da}
main{margin-left:260px;max-width:960px;padding:40px 48px;background:#fff;min-height:100vh}
h1{border-bottom:2px solid #d0d7de;padding-bottom:8px}h2{margin-top:2.2em;border-bottom:1px solid #d0d7de;padding-bottom:4px}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:14px}
th,td{border:1px solid #d0d7de;padding:6px 10px;text-align:left;vertical-align:top}
th{background:#f6f8fa}tr:nth-child(even) td{background:#fbfcfd}
code{background:#eff1f3;padding:1px 5px;border-radius:4px;font-size:90%}
pre{background:#f6f8fa;padding:12px;border-radius:6px;overflow-x:auto}pre code{background:none;padding:0}
blockquote{margin:0;padding:0 1em;color:#57606a;border-left:4px solid #d0d7de}
@media (max-width:800px){nav{position:static;width:auto;border-right:0;border-bottom:1px solid #d0d7de}main{margin-left:0;padding:24px}}
"""

html = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{CSS}</style></head>
<body><nav><strong>목차</strong>{md.toc}</nav><main>{body}</main></body></html>
"""
dst.write_text(html, encoding="utf-8", newline="\n")
print(f"생성: {dst}")
