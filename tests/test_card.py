# -*- coding: utf-8 -*-
"""验收标准的 pytest 版本：与 scripts/verify.py 同一套解析工具，断言更细。

运行：python -m pytest -q
"""

from __future__ import annotations

import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import cardlib as L          # noqa: E402
import content as C          # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def artifacts():
    for path in (L.PDF, L.PPTX):
        assert os.path.exists(path), "缺少产物 %s，请先运行 python generate.py" % path


@pytest.fixture(scope="session")
def pages():
    return L.page_texts()


@pytest.fixture(scope="session")
def front(pages):
    return L.norm(pages[0])


@pytest.fixture(scope="session")
def back(pages):
    return L.norm(pages[1])


# ------------------------------------------------------------------ AC1

def test_ac1_inspection_has_exactly_ten_items():
    assert len(C.INSPECTION["rows"]) == 10
    assert [r["name"] for r in C.INSPECTION["rows"]] == C.INSPECTION_ORDER


def test_ac1_every_item_has_check_threshold_and_action():
    for row in C.INSPECTION["rows"]:
        assert row["check"].strip(), row["name"]
        assert row["threshold"].strip(), row["name"]
        assert row["action"].strip(), row["name"]
        assert any(ch.isdigit() for ch in row["threshold"]), row["name"]


def test_ac1_each_item_rendered_once_with_its_threshold(front):
    assert front.count("建议阈值") == 1
    for row in C.INSPECTION["rows"]:
        assert front.count(L.norm(row["name"])) == 1, row["name"]
        assert front.count(L.norm(row["threshold"])) == 1, row["threshold"]
        assert front.count(L.norm(row["action"])) == 1, row["action"]


def test_ac1_no_eleventh_item_hides_in_front(front):
    rendered = sum(front.count(L.norm(n)) for n in C.INSPECTION_ORDER)
    assert rendered == 10


# ------------------------------------------------------------------ AC2

def test_ac2_recovery_has_six_steps():
    labels = [s["label"] for s in C.RECOVERY["steps"]]
    assert labels == ["R1", "R2", "R3", "R4", "R5", "R6"]


def test_ac2_temp_db_verified_before_switch(back):
    body = L.section_body(back, C.RECOVERY["title"])
    labels = [s["label"] for s in C.RECOVERY["steps"]]
    seg = L.segments(body, labels)
    assert all(seg[k] for k in labels), "恢复步骤未完整渲染"

    idx_restore = next(i for i, k in enumerate(labels) if "临时库" in seg[k])
    idx_switch = next(i for i, k in enumerate(labels) if "切换生产" in seg[k])
    assert idx_restore < idx_switch, "「临时库」步骤须早于「切换」"
    assert "校验数据" in seg[labels[idx_restore + 1]]
    assert body.index("临时库") < body.index("切换生产")


# ------------------------------------------------------------------ AC3

def test_ac3_no_ip_hostname_or_secret_in_products(pages):
    for label, text in (("front", pages[0]), ("back", pages[1]), ("pptx", L.pptx_text())):
        assert L.scan_text(text) == [], label


def test_ac3_no_ip_hostname_or_secret_in_sources():
    files = L.source_files(ROOT)
    assert files, "未找到可扫描的源码文件"
    for path in files:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            hit = L.scan_text(fh.read())
        assert hit == [], "%s: %s" % (path, hit)


# ------------------------------------------------------------------ AC4

def test_ac4_pdf_is_two_a4_pages():
    assert L.page_count() == 2
    for width, height in L.page_sizes():
        assert abs(width - 595.3) < 1.0 and abs(height - 841.9) < 1.0


def test_ac4_min_font_size_is_at_least_nine_pt():
    sizes = [size for _, size, _, text in L.spans() if text.strip()]
    assert sizes, "PDF 没有可提取的文本层"
    assert min(sizes) >= 9.0 - 1e-9, min(sizes)


def test_ac4_chinese_font_is_embedded():
    embedded = [f for f in L.embedded_fonts() if "YaHei" in f[0] and f[2] in ("ttf", "otf", "ttc")]
    assert embedded, "未检测到内嵌中文字体"
    text = "".join(L.page_texts())
    assert "磁盘使用率" in L.norm(text)


# ------------------------------------------------------------------ 扩展断言

def test_x1_certificate_renewal_five_steps(front):
    body = L.section_body(front, C.RENEWAL["title"])
    for i in range(1, 6):
        assert ("C%d" % i) in body
    assert [s["label"] for s in C.RENEWAL["steps"]] == ["C1", "C2", "C3", "C4", "C5"]


def test_x2_tree_has_five_nodes_each_with_next_branch(back):
    body = L.section_body(back, C.TREE["title"])
    labels = [n["label"] for n in C.TREE["nodes"]]
    assert labels == ["T1", "T2", "T3", "T4", "T5"]
    seg = L.segments(body, labels)
    assert back.count("下一分支") == 5
    for key in labels:
        assert "下一分支" in seg[key], key


def test_x3_incident_five_steps_in_required_order(back):
    body = L.section_body(back, C.INCIDENT["title"])
    labels = [s["label"] for s in C.INCIDENT["steps"]]
    assert labels == ["K1", "K2", "K3", "K4", "K5"]
    seg = L.segments(body, labels)
    for key in labels:
        assert seg[key], key
    positions = [body.index(m) for m in ["吊销", "轮换", "调用日志", "通知相关岗位", "复盘"]]
    assert positions == sorted(positions)


def test_x4_pptx_is_editable_two_slides_with_nine_pt():
    assert L.pptx_slide_count() == 2
    runs = [(size, text) for _, size, text in L.pptx_runs() if text.strip()]
    assert runs
    assert min(size for size, _ in runs) >= 9.0 - 1e-9
    text = L.pptx_text()
    for name in C.INSPECTION_ORDER:
        assert name in text, name


def test_x5_no_filler_words():
    targets = [L.page_texts()[0] + L.page_texts()[1], L.pptx_text()]
    for path in L.source_files(ROOT):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            targets.append(fh.read())
    for text in targets:
        assert not [m.group(0) for m in re.finditer(L.FILLER_RE, text, flags=re.IGNORECASE)]


def test_x6_generation_is_deterministic(tmp_path):
    import hashlib
    import generate

    generate.register_fonts()
    generate.build_styles()
    out = tmp_path / "again.pdf"
    generate.build_pdf(str(out))
    digest = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    assert digest(str(out)) == digest(L.PDF)
