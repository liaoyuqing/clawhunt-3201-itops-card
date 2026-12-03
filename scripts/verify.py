#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把验收标准变成可执行断言。

逐条打印 ACn PASS/FAIL 与证据摘要，末尾打印 SUMMARY passed=N failed=M；
任意一条 FAIL 时进程退出码为 1。

用法：python scripts/verify.py
"""

from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import cardlib as L          # noqa: E402
import content as C          # noqa: E402

RESULTS = []


def record(code: str, ok: bool, detail: str) -> None:
    RESULTS.append((code, bool(ok), detail))
    print("%s %s %s" % (code, "PASS" if ok else "FAIL", detail))


def guarded(code: str, fn) -> None:
    try:
        ok, detail = fn()
    except Exception as exc:                     # 产物缺失或解析失败同样记为 FAIL
        record(code, False, "断言执行异常：%s: %s" % (type(exc).__name__, exc))
        return
    record(code, ok, detail)


def require_artifacts() -> bool:
    missing = [p for p in (L.PDF, L.PPTX) if not os.path.exists(p)]
    if missing:
        for code in ("AC1", "AC2", "AC3", "AC4", "X1", "X2", "X3", "X4", "X5"):
            record(code, False, "缺少产物 %s，请先运行 python generate.py" % os.path.basename(missing[0]))
        return False
    return True


# --------------------------------------------------------------- AC1

def check_ac1():
    rows = C.INSPECTION["rows"]
    names = [r["name"] for r in rows]
    model_ok = (
        len(rows) == 10
        and names == C.INSPECTION_ORDER
        and all(r["check"].strip() and r["threshold"].strip() and r["action"].strip() for r in rows)
        and all(re.search(r"[0-9]", r["threshold"]) for r in rows)   # 阈值须是可核对的量值/成败判据
    )
    front = L.norm(L.page_texts()[0])
    name_hits = {n: front.count(L.norm(n)) for n in names}
    thr_hits = all(front.count(L.norm(r["threshold"])) == 1 for r in rows)
    act_hits = all(front.count(L.norm(r["action"])) == 1 for r in rows)
    header_once = front.count("建议阈值") == 1
    total_names = sum(name_hits.values())
    ok = model_ok and thr_hits and act_hits and header_once and total_names == 10
    detail = ("正面 10 项，每项含检查方式/建议阈值/越界动作：巡检项名共出现 %d 次（各 1 次），"
              "10 条阈值文本全部命中=%s，10 条越界动作全部命中=%s，阈值表头唯一=%s"
              % (total_names, thr_hits, act_hits, header_once))
    return ok, detail


# --------------------------------------------------------------- AC2

def check_ac2():
    steps = C.RECOVERY["steps"]
    labels = [s["label"] for s in steps]
    model_ok = len(steps) == 6 and labels == ["R%d" % i for i in range(1, 7)]
    back = L.section_body(L.norm(L.page_texts()[1]), C.RECOVERY["title"])
    seg = L.segments(back, labels)
    missing = [k for k in labels if not seg.get(k)]
    order = [k for k in labels if seg.get(k)]
    def idx_of(marker):
        for pos, key in enumerate(order):
            if marker in seg[key]:
                return pos
        return None
    i_restore = idx_of("恢复到临时库")
    i_check = idx_of("校验数据")
    i_switch = idx_of("切换生产")
    ordered = (
        i_restore is not None and i_check is not None and i_switch is not None
        and i_restore < i_check < i_switch
    )
    temp_before_switch = (
        i_restore is not None and i_switch is not None and i_restore < i_switch
        and "临时库" in seg[order[i_restore]]
    )
    ok = model_ok and not missing and ordered and temp_before_switch
    detail = ("恢复步骤 %d 条（缺失=%s）；「临时库」在 %s、「校验数据」在 %s、「切换生产」在 %s，"
              "顺序为 %s → %s → %s"
              % (len(steps), missing or "无",
                 order[i_restore] if i_restore is not None else "未定位",
                 order[i_check] if i_check is not None else "未定位",
                 order[i_switch] if i_switch is not None else "未定位",
                 order[i_restore] if i_restore is not None else "-",
                 order[i_check] if i_check is not None else "-",
                 order[i_switch] if i_switch is not None else "-"))
    return ok, detail


# --------------------------------------------------------------- AC3

def check_ac3():
    texts = L.page_texts()
    targets = [("PDF 正面", texts[0]), ("PDF 背面", texts[1]), ("PPTX 源文件", L.pptx_text())]
    sources = L.source_files(ROOT)
    for path in sources:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            targets.append((os.path.relpath(path, ROOT).replace("\\", "/"), fh.read()))
    hits = []
    for label, text in targets:
        for kind, value in L.scan_text(text):
            hits.append("%s:%s=%s" % (label, kind, value))
    ok = not hits
    detail = ("扫描 PDF 2 页 + PPTX 2 页 + 源码文件 %d 个：IPv4/IPv6/密钥形态/回环地址/主机名形态 "
              "命中 %d 处%s" % (len(sources), len(hits), ("（%s）" % "；".join(hits[:5])) if hits else ""))
    return ok, detail


# --------------------------------------------------------------- AC4

def check_ac4():
    sizes = [size for _, size, _, text in L.spans() if text.strip()]
    min_size = min(sizes) if sizes else 0.0
    pages = L.page_count()
    dims = L.page_sizes()
    a4 = all(abs(w - 595.3) < 1.0 and abs(h - 841.9) < 1.0 for w, h in dims)
    embedded = [f for f in L.embedded_fonts() if "YaHei" in f[0] and f[2] in ("ttf", "otf", "ttc")]
    ok = pages == 2 and min_size >= 9.0 - 1e-9 and a4 and len(embedded) >= 1
    detail = ("PDF %d 页（A4=%s），文本 span %d 个，最小字号 %.1fpt，内嵌中文字体 %d 个"
              % (pages, a4, len(sizes), min_size, len(embedded)))
    return ok, detail


# --------------------------------------------------------------- 扩展项

def check_x1():
    steps = C.RENEWAL["steps"]
    labels = [s["label"] for s in steps]
    front = L.norm(L.page_texts()[0])
    body = L.section_body(front, C.RENEWAL["title"])
    seg = L.segments(body, labels)
    ok = len(steps) == 5 and labels == ["C%d" % i for i in range(1, 6)] and all(seg[k] for k in labels)
    ok = ok and all(("C%d" % i) in body for i in range(1, 6))
    detail = "HTTPS 证书续期 %d 步，正面依次出现 C1–C5：%s" % (
        len(steps), "、".join("%s %s" % (s["label"], s["title"]) for s in steps))
    return ok, detail


def check_x2():
    nodes = C.TREE["nodes"]
    labels = [n["label"] for n in nodes]
    back = L.section_body(L.norm(L.page_texts()[1]), C.TREE["title"])
    seg = L.segments(back, labels)
    branches = all("下一分支" in seg[k] and len(seg[k]) > len(k) + 8 for k in labels if seg.get(k))
    ok = (len(nodes) == 5 and labels == ["T%d" % i for i in range(1, 6)]
          and all(seg.get(k) for k in labels) and back.count("下一分支") == 5 and branches)
    detail = ("决策树 %d 个节点（%s），每节点含「下一分支」条件 %d 条，命令类别字段 %d 条"
              % (len(nodes), "、".join(labels), back.count("下一分支"),
                 sum(1 for n in nodes if n["command"].strip())))
    return ok, detail


def check_x3():
    steps = C.INCIDENT["steps"]
    labels = [s["label"] for s in steps]
    back = L.section_body(L.norm(L.page_texts()[1]), C.INCIDENT["title"])
    seg = L.segments(back, labels)
    order = [k for k in labels if seg.get(k)]
    pos = {}
    for key in order:
        for marker in ("吊销", "轮换", "调用日志", "通知相关岗位", "复盘"):
            if marker in seg[key] and marker not in pos:
                pos[marker] = order.index(key)
    want = ["吊销", "轮换", "调用日志", "通知相关岗位", "复盘"]
    ordered = all(m in pos for m in want) and [pos[m] for m in want] == sorted(pos[m] for m in want)
    ok = len(steps) == 5 and labels == ["K%d" % i for i in range(1, 6)] and all(seg.get(k) for k in labels) and ordered
    detail = ("密钥泄露应急 %d 步：%s"
              % (len(steps), " → ".join("%s %s" % (s["label"], s["title"]) for s in steps)))
    return ok, detail


def check_x4():
    runs = L.pptx_runs()
    sizes = [s for _, s, t in runs if t.strip() and s is not None]
    min_size = min(sizes) if sizes else 0.0
    slides = L.pptx_slide_count()
    text = L.pptx_text()
    need = (C.INSPECTION_ORDER + ["T%d" % i for i in range(1, 6)] + ["R%d" % i for i in range(1, 7)]
            + ["K%d" % i for i in range(1, 6)] + ["C%d" % i for i in range(1, 6)])
    missing = [n for n in need if n not in text]
    ok = slides == 2 and min_size >= 9.0 - 1e-9 and not missing
    detail = ("PPTX %d 页，%d 个文本 run，最小字号 %.1fpt，关键编号与 10 项巡检名缺失 %d 个"
              % (slides, len(sizes), min_size, len(missing)))
    return ok, detail


def check_x5():
    texts = L.page_texts()
    targets = [("PDF", texts[0] + texts[1]), ("PPTX", L.pptx_text())]
    for path in L.source_files(ROOT):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            targets.append((os.path.relpath(path, ROOT).replace("\\", "/"), fh.read()))
    hits = []
    for label, text in targets:
        for m in re.finditer(L.FILLER_RE, text, flags=re.IGNORECASE):
            hits.append("%s=%s" % (label, m.group(0)))
    ok = not hits
    detail = "禁用字面量（填充词、伪链接等）命中 %d 处%s" % (
        len(hits), ("（%s）" % "；".join(hits[:5])) if hits else "")
    return ok, detail


def main() -> int:
    print("== 验收对象 ==")
    print("PDF  : %s" % os.path.relpath(L.PDF, ROOT).replace("\\", "/"))
    print("PPTX : %s" % os.path.relpath(L.PPTX, ROOT).replace("\\", "/"))
    if not require_artifacts():
        print("SUMMARY passed=%d failed=%d" % (0, len(RESULTS)))
        return 1
    guarded("AC1", check_ac1)
    guarded("AC2", check_ac2)
    guarded("AC3", check_ac3)
    guarded("AC4", check_ac4)
    guarded("X1", check_x1)
    guarded("X2", check_x2)
    guarded("X3", check_x3)
    guarded("X4", check_x4)
    guarded("X5", check_x5)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = len(RESULTS) - passed
    print("SUMMARY passed=%d failed=%d" % (passed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
