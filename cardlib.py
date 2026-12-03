# -*- coding: utf-8 -*-
"""产物解析工具：verify.py 与 pytest 共用，避免两边各写一套取数逻辑。"""

from __future__ import annotations

import os
import re

import pymupdf

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(SRC_DIR, "artifacts")
PDF = os.path.join(DIST, "IT-Ops-Quick-Reference-Card.pdf")
PPTX = os.path.join(DIST, "IT-Ops-Quick-Reference-Card.pptx")


def norm(text: str) -> str:
    """去掉全部空白，抵消 PDF 换行与单元格内断行造成的差异。"""
    return re.sub(r"\s+", "", text)


def page_texts(pdf: str = PDF) -> list:
    with pymupdf.open(pdf) as doc:
        return [page.get_text("text") for page in doc]


def page_sizes(pdf: str = PDF) -> list:
    with pymupdf.open(pdf) as doc:
        return [(round(p.rect.width, 1), round(p.rect.height, 1)) for p in doc]


def page_count(pdf: str = PDF) -> int:
    with pymupdf.open(pdf) as doc:
        return doc.page_count


def spans(pdf: str = PDF) -> list:
    """返回 [(页码, 字号, 字体名, 文本)]。"""
    out = []
    with pymupdf.open(pdf) as doc:
        for pno, page in enumerate(doc, start=1):
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        out.append((pno, round(span["size"], 2), span["font"], span["text"]))
    return out


def embedded_fonts(pdf: str = PDF) -> list:
    """返回 [(字体名, 类型, 内嵌标记)]。"""
    out = []
    with pymupdf.open(pdf) as doc:
        for page in doc:
            for font in page.get_fonts(full=True):
                out.append((font[3], font[2], font[1]))
    return out


def segments(text: str, labels: list) -> dict:
    """按编号标签切段：labels 各自首次出现的位置之间即为该编号的正文。"""
    idx = {}
    for label in labels:
        pos = text.find(label)
        if pos >= 0:
            idx[label] = pos
    ordered = sorted(idx.items(), key=lambda kv: kv[1])
    out = {}
    for i, (label, start) in enumerate(ordered):
        end = ordered[i + 1][1] if i + 1 < len(ordered) else len(text)
        out[label] = text[start:end]
    for label in labels:
        out.setdefault(label, "")
    return out


def section_body(text: str, title: str) -> str:
    """去掉小节标题后的正文，避免标题里的编号（如「按 K1 → K5 顺序」）被误当步骤锚点。"""
    key = norm(title)
    pos = text.find(key)
    return text[pos + len(key):] if pos >= 0 else text


def pptx_text(path: str = PPTX) -> str:
    from pptx import Presentation

    prs = Presentation(path)
    chunks = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                chunks.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        chunks.append(cell.text_frame.text)
    return "\n".join(chunks)


def pptx_runs(path: str = PPTX) -> list:
    """返回 [(页序号, 字号或 None, 文本)]。"""
    from pptx import Presentation

    prs = Presentation(path)
    out = []

    def walk(tf, idx):
        for para in tf.paragraphs:
            for run in para.runs:
                size = run.font.size.pt if run.font.size is not None else None
                out.append((idx, size, run.text))

    for idx, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            if shape.has_text_frame:
                walk(shape.text_frame, idx)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        walk(cell.text_frame, idx)
    return out


def pptx_slide_count(path: str = PPTX) -> int:
    from pptx import Presentation

    return len(Presentation(path).slides)


# ---------------------------------------------------------------- 扫描规则

def _parts(*chunk: str) -> str:
    """把字面量拆开拼接，避免校验脚本自身命中被扫描的词形。"""
    return "".join(chunk)


IPV4_RE = r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"
IPV6_RE = (r"(?:[0-9A-Fa-f]{1,4}:){3,7}[0-9A-Fa-f]{0,4}"
           r"|(?:[0-9A-Fa-f]{1,4}::(?:[0-9A-Fa-f]{1,4}:?){0,6}[0-9A-Fa-f]{0,4})")
SECRET_RE = "|".join([
    _parts("s", "k", "-", r"[A-Za-z0-9_-]{16,}"),
    _parts("g", "hp_", r"[A-Za-z0-9]{20,}"),
    _parts("g", "ho_", r"[A-Za-z0-9]{20,}"),
    _parts("c", "ph_", r"[A-Za-z0-9]{20,}"),
    _parts("AK", "IA", r"[0-9A-Z]{12,}"),
    _parts("Bea", "rer ", r"[A-Za-z0-9._-]{8,}"),
    _parts("-" * 5, "BEGIN ", r"[A-Z ]{2,}PRIVATE"),
])
LOCAL_RE = "|".join([
    _parts("local", "host"),
    _parts("127", r"\.", "0", r"\.", "0", r"\.", "1"),
])
HOST_RE = (r"\b(?:[a-z][a-z0-9-]{1,24}\.)+"
           r"(?:internal|local|lan|corp|intra|cluster|svc|example)\b")
FILLER_RE = "|".join([
    _parts("TO", "DO"),
    _parts("place", "holder"),
    _parts("待", "填"),
    _parts("占", "位"),
    _parts("x", "x", "x"),
])

SCAN_RULES = [
    ("IPv4 地址", IPV4_RE),
    ("IPv6 地址", IPV6_RE),
    ("密钥/令牌形态", SECRET_RE),
    ("本地回环地址", LOCAL_RE),
    ("主机名形态", HOST_RE),
]


def scan_text(text: str) -> list:
    hits = []
    for label, pattern in SCAN_RULES:
        for m in re.finditer(pattern, text):
            hits.append((label, m.group(0)))
    return hits


def source_files(root: str) -> list:
    exts = (".py", ".md", ".txt")
    found = []
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "dist", "__pycache__", ".pytest_cache"}]
        for name in files:
            if name.endswith(exts):
                found.append(os.path.join(base, name))
    return sorted(found)
