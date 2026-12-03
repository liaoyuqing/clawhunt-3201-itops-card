# -*- coding: utf-8 -*-
"""生成 A4 双面速查卡：PDF 打印稿 + PPTX 可编辑源文件 + PNG 预览图。

用法：python generate.py
输出（artifacts/）：IT-Ops-Quick-Reference-Card.pdf / .pptx / preview-front.png / preview-back.png
内容全部来自 content.py；渲染不含随机量，重复运行产出字节一致。
PPTX 采用按字宽估算的排版引擎，版面超界时直接报错，避免静默溢出。
"""

from __future__ import annotations

import os
import sys

from reportlab import rl_config

rl_config.invariant = 1  # 固定时间戳与文档 ID，保证确定性输出

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

import content as C

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "artifacts")

BODY_PT = 9.0          # 正文基准字号（AC4：不小于 9pt）
NAVY = HexColor("#1B3A5C")
STEEL = HexColor("#2E6E8E")
AMBER = HexColor("#B4622A")
INK = HexColor("#1F2933")
MUTED = HexColor("#55636F")
RULE = HexColor("#C9D4E0")
HEAD_BG = HexColor("#E8EEF5")
ALT_BG = HexColor("#F6F8FB")
NOTE_BG = HexColor("#FFF4E5")
WHITE = colors.white

PAGE_W, PAGE_H = A4
MARGIN = 32
FRAME_W = PAGE_W - 2 * MARGIN

FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
FONT_CANDIDATES = {
    "normal": [("MSYH", "msyh.ttc", 0), ("MSYH", "simhei.ttf", None), ("MSYH", "msyh.ttf", None)],
    "bold": [("MSYHBD", "msyhbd.ttc", 0), ("MSYHBD", "simhei.ttf", None), ("MSYHBD", "msyhbd.ttf", None)],
}

F = FB = "MSYH"


def register_fonts() -> None:
    """注册中文字体：优先微软雅黑，回退黑体，最终回退 reportlab 内置 CJK 字体。"""
    global F, FB
    resolved = {}
    for role, candidates in FONT_CANDIDATES.items():
        for name, filename, sub in candidates:
            path = os.path.join(FONT_DIR, filename)
            if not os.path.exists(path):
                continue
            try:
                if sub is None:
                    pdfmetrics.registerFont(TTFont(name, path))
                else:
                    pdfmetrics.registerFont(TTFont(name, path, subfontIndex=sub))
                resolved[role] = name
                break
            except Exception:  # 字体文件不可用时继续尝试下一个候选
                continue
    if "normal" not in resolved or "bold" not in resolved:
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont

        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        resolved.setdefault("normal", "STSong-Light")
        resolved.setdefault("bold", "STSong-Light")
    pdfmetrics.registerFontFamily(
        resolved["normal"], normal=resolved["normal"], bold=resolved["bold"],
        italic=resolved["normal"], boldItalic=resolved["bold"],
    )
    F, FB = resolved["normal"], resolved["bold"]


def _style(name: str, **kw) -> ParagraphStyle:
    base = dict(fontName=F, fontSize=BODY_PT, leading=BODY_PT + 2.6, textColor=INK,
                alignment=TA_LEFT, wordWrap="CJK")
    base.update(kw)
    return ParagraphStyle(name, **base)


def build_styles() -> None:
    ST.update({
        "section": _style("section", fontName=FB, fontSize=10.5, leading=13, textColor=WHITE),
        "th": _style("th", fontName=FB, leading=11.6, textColor=NAVY),
        "cell": _style("cell", leading=11.9),
        "cell_bold": _style("cell_bold", fontName=FB, leading=11.9, textColor=NAVY),
        "no": _style("no", fontName=FB, leading=11.9, textColor=AMBER),
        "step": _style("step", leading=12.4, leftIndent=27, firstLineIndent=-27, spaceAfter=5.5),
        "note": _style("note", leading=12.0, textColor=HexColor("#5A4632")),
        "check": _style("check", leading=12.4, leftIndent=14, firstLineIndent=-14, spaceAfter=3.5),
    })


ST: dict = {}


def section_bar(text: str) -> Table:
    t = Table([[Paragraph(text, ST["section"])]], colWidths=[FRAME_W], rowHeights=[17])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), STEEL),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 2.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def grid_table(header, rows, widths, extra=None) -> Table:
    data = [[Paragraph(h, ST["th"]) for h in header]]
    data.extend(rows)
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, STEEL),
        ("GRID", (0, 1), (-1, -1), 0.4, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.2),
        ("TOPPADDING", (0, 0), (-1, -1), 4.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.4),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
    ]
    for idx in range(2, len(data), 2):
        style.append(("BACKGROUND", (0, idx), (-1, idx), ALT_BG))
    if extra:
        style.extend(extra)
    t.setStyle(TableStyle(style))
    return t


def step_para(label: str, title: str, body: str, style_key: str = "step") -> Paragraph:
    return Paragraph(
        '<font name="%s" color="#B4622A">%s</font> <font name="%s" color="#1B3A5C">%s</font>：%s'
        % (FB, label, FB, title, body), ST[style_key])


def note_box(text: str) -> Table:
    t = Table([[Paragraph(text, ST["note"])]], colWidths=[FRAME_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NOTE_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, AMBER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]))
    return t


def front_flow() -> list:
    flow = [Spacer(1, 1), section_bar(C.INSPECTION["title"]), Spacer(1, 5)]
    rows = [
        [Paragraph(i["no"], ST["no"]),
         Paragraph(i["name"], ST["cell_bold"]),
         Paragraph(i["check"], ST["cell"]),
         Paragraph(i["threshold"], ST["cell"]),
         Paragraph(i["action"], ST["cell"])]
        for i in C.INSPECTION["rows"]
    ]
    flow.append(grid_table(C.INSPECTION["header"], rows, [22, 82, 162, 124, 141]))
    flow.append(Spacer(1, 10))
    flow.append(section_bar(C.RENEWAL["title"]))
    flow.append(Spacer(1, 5))
    flow.extend(step_para(s["label"], s["title"], s["body"]) for s in C.RENEWAL["steps"])
    flow.append(Spacer(1, 9))
    flow.append(section_bar(C.LEVELS["title"]))
    flow.append(Spacer(1, 5))
    rows = [
        [Paragraph(r["level"], ST["no"]),
         Paragraph(r["rule"], ST["cell"]),
         Paragraph(r["action"], ST["cell"])]
        for r in C.LEVELS["rows"]
    ]
    flow.append(grid_table(C.LEVELS["header"], rows, [42, 208, 281]))
    flow.append(Spacer(1, 9))
    flow.append(note_box(
        "使用说明：巡检优先只读命令，处置动作须登记变更单；阈值取近 30 天 P95 作为基线，"
        "每季度复核一次；单项抖动先观察，连续两天越界才升级，避免误判。"))
    return flow


def back_flow() -> list:
    flow = [Spacer(1, 1), section_bar(C.TREE["title"]), Spacer(1, 4)]
    rows = [
        [Paragraph(n["label"], ST["no"]),
         Paragraph('<font name="%s" color="#1B3A5C">%s</font><br/>%s' % (FB, n["name"], n["signal"]),
                   ST["cell"]),
         Paragraph(n["command"], ST["cell"]),
         Paragraph('<font name="%s" color="#2E6E8E">下一分支：</font>%s' % (FB, n["next"]), ST["cell"])]
        for n in C.TREE["nodes"]
    ]
    flow.append(grid_table(C.TREE["header"], rows, [30, 112, 198, 191]))
    flow.append(Spacer(1, 9))
    flow.append(section_bar(C.RECOVERY["title"]))
    flow.append(Spacer(1, 5))
    flow.extend(step_para(s["label"], s["title"], s["body"]) for s in C.RECOVERY["steps"])
    flow.append(Spacer(1, 10))
    flow.append(section_bar(C.INCIDENT["title"]))
    flow.append(Spacer(1, 5))
    flow.extend(step_para(s["label"], s["title"], s["body"]) for s in C.INCIDENT["steps"])
    flow.append(Spacer(1, 10))
    flow.append(section_bar(C.POST_RECOVERY["title"]))
    flow.append(Spacer(1, 5))
    flow.extend(Paragraph(item, ST["check"]) for item in C.POST_RECOVERY["items"])
    return flow


class CardDoc(BaseDocTemplate):
    def __init__(self, path: str):
        BaseDocTemplate.__init__(
            self, path, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
            topMargin=88, bottomMargin=40,
            title="IT 运维速查卡（A4 双面）", author="IT 运维交付组",
            subject="日常巡检 / 故障排查 / 数据库恢复 / 密钥泄露应急",
            creator="card-generator", invariant=1,
        )
        frame = Frame(MARGIN, 40, FRAME_W, PAGE_H - 88 - 40,
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="body")
        self.addPageTemplates([PageTemplate(id="card", frames=[frame], onPage=self._decorate)])

    def _decorate(self, canv, doc) -> None:
        canv.saveState()
        band_h = 74
        canv.setFillColor(NAVY)
        canv.rect(0, PAGE_H - band_h, PAGE_W, band_h, stroke=0, fill=1)
        canv.setFillColor(AMBER)
        canv.rect(0, PAGE_H - band_h - 3, PAGE_W, 3, stroke=0, fill=1)
        canv.setFillColor(WHITE)
        canv.setFont(FB, 15)
        canv.drawString(MARGIN, PAGE_H - 38, C.CARD["title"])
        canv.setFillColor(HexColor("#D6E2F0"))
        canv.setFont(F, BODY_PT)
        canv.drawString(MARGIN, PAGE_H - 54, C.CARD["subtitle"])
        canv.drawString(MARGIN, PAGE_H - 67, C.CARD["edition"])
        canv.setFont(FB, BODY_PT)
        canv.setFillColor(AMBER)
        canv.drawRightString(PAGE_W - MARGIN, PAGE_H - 38,
                             "正面 / FRONT" if doc.page == 1 else "背面 / BACK")
        canv.drawRightString(PAGE_W - MARGIN, PAGE_H - 54, "第 %d 页 / 共 2 页" % doc.page)
        canv.setStrokeColor(RULE)
        canv.setLineWidth(0.6)
        canv.line(MARGIN, 32, PAGE_W - MARGIN, 32)
        canv.setFillColor(MUTED)
        canv.setFont(F, BODY_PT)
        canv.drawString(MARGIN, 21, C.CARD["footer_front"] if doc.page == 1 else C.CARD["footer_back"])
        canv.setFont(FB, BODY_PT)
        canv.setFillColor(NAVY)
        canv.drawRightString(PAGE_W - MARGIN, 21, "内部培训材料 · 虚构示例")
        canv.restoreState()


def build_pdf(path: str) -> None:
    import pymupdf

    doc = CardDoc(path)
    doc.build(front_flow() + [PageBreak()] + back_flow())
    with pymupdf.open(path) as d:
        if d.page_count != 2:
            raise SystemExit("PDF 页数应为 2，实际 %d：版面溢出，请精简内容或调整栏宽" % d.page_count)


# ------------------------------------------------------------------ PPTX

CM = 28.3465  # 1cm = 28.3465pt


def estimate_lines(text: str, width_pt: float, size: float = BODY_PT) -> int:
    """按字符宽度贪心估算换行数（余量 4%），用于给 PPTX 行高留足空间。"""
    lines, cur = 1, 0.0
    limit = width_pt * 0.96
    for ch in text:
        if ch == "\n":
            lines += 1
            cur = 0.0
            continue
        w = stringWidth(ch, F, size)
        if cur + w > limit:
            lines += 1
            cur = w
        else:
            cur += w
    return lines


def build_pptx(path: str) -> None:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Cm, Pt

    prs = Presentation()
    prs.slide_width = Cm(21)
    prs.slide_height = Cm(29.7)
    blank = prs.slide_layouts[6]
    LEFT = 1.1
    WIDTH = 18.8
    BOTTOM_LIMIT = 27.9

    def rgb(h: str) -> RGBColor:
        return RGBColor.from_string(h.replace("#", ""))

    def rect(slide, x, y, w, h, color):
        box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Cm(x), Cm(y), Cm(w), Cm(h))
        box.fill.solid()
        box.fill.fore_color.rgb = rgb(color)
        box.line.fill.background()
        box.shadow.inherit = False
        return box

    def band(slide, title, tag):
        rect(slide, 0, 0, 21, 2.6, "1B3A5C")
        rect(slide, 0, 2.6, 21, 0.12, "B4622A")
        tf = slide.shapes.add_textbox(Cm(LEFT), Cm(0.22), Cm(15.4), Cm(2.2)).text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = title
        r.font.size = Pt(15)
        r.font.bold = True
        r.font.name = "Microsoft YaHei"
        r.font.color.rgb = rgb("FFFFFF")
        for text in (C.CARD["subtitle"], C.CARD["edition"]):
            q = tf.add_paragraph()
            q.space_before = Pt(1.5)
            rr = q.add_run()
            rr.text = text
            rr.font.size = Pt(BODY_PT)
            rr.font.name = "Microsoft YaHei"
            rr.font.color.rgb = rgb("D6E2F0")
        t = slide.shapes.add_textbox(Cm(15.6), Cm(0.5), Cm(4.2), Cm(0.8)).text_frame
        t.word_wrap = False
        p = t.paragraphs[0]
        p.alignment = PP_ALIGN.RIGHT
        r = p.add_run()
        r.text = tag
        r.font.size = Pt(BODY_PT)
        r.font.bold = True
        r.font.name = "Microsoft YaHei"
        r.font.color.rgb = rgb("B4622A")

    def section(slide, y, text):
        bar = rect(slide, LEFT, y, WIDTH, 0.62, "2E6E8E")
        tf = bar.text_frame
        tf.word_wrap = True
        tf.margin_left = Cm(0.2)
        tf.margin_top = Cm(0.02)
        tf.margin_bottom = Cm(0.02)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = text
        r.font.size = Pt(10.5)
        r.font.bold = True
        r.font.name = "Microsoft YaHei"
        r.font.color.rgb = rgb("FFFFFF")
        return y + 0.62

    def cell_rows(text, width_cm):
        return sum(estimate_lines(seg, (width_cm - 0.26) * CM) for seg in text.split("\n"))

    def table_height(header, rows, widths, line_h=12.2, pad=7.0):
        n = max(cell_rows(h, w) for h, w in zip(header, widths))
        total = n * line_h + pad
        for row in rows:
            n = max(cell_rows(v, w) for v, w in zip(row, widths))
            total += n * line_h + pad
        return total / CM

    def table(slide, y, header, rows, widths, height):
        shape = slide.shapes.add_table(len(rows) + 1, len(header), Cm(LEFT), Cm(y),
                                       Cm(sum(widths)), Cm(height))
        tbl = shape.table
        for i, w in enumerate(widths):
            tbl.columns[i].width = Cm(w)
        for j, h in enumerate(header):
            cell = tbl.cell(0, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb("E8EEF5")
            write_cell(cell, h, bold=True, color="1B3A5C")
        for i, row in enumerate(rows, start=1):
            for j, value in enumerate(row):
                cell = tbl.cell(i, j)
                if i % 2 == 0:
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = rgb("F6F8FB")
                color = "B4622A" if j == 0 else ("1B3A5C" if j == 1 else "1F2933")
                write_cell(cell, value, bold=(j == 0), color=color, center=(j == 0))
        return y + height

    def write_cell(cell, value, bold=False, color="1F2933", center=False):
        cell.margin_left = Cm(0.13)
        cell.margin_right = Cm(0.13)
        cell.margin_top = Cm(0.06)
        cell.margin_bottom = Cm(0.06)
        tf = cell.text_frame
        tf.word_wrap = True
        for k, line in enumerate(value.split("\n")):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            p.line_spacing = 1.1
            if center:
                p.alignment = PP_ALIGN.CENTER
            r = p.add_run()
            r.text = line
            r.font.size = Pt(BODY_PT)
            r.font.name = "Microsoft YaHei"
            r.font.bold = bold
            r.font.color.rgb = rgb(color)

    def steps(slide, y, items, gap_extra=0.24):
        for s in items:
            text = s["label"] + "  " + s["title"] + "：" + s["body"]
            lines = estimate_lines(text, (WIDTH - 0.05) * CM)
            h = (lines * 12.6 + 6) / CM
            tb = slide.shapes.add_textbox(Cm(LEFT + 0.05), Cm(y), Cm(WIDTH - 0.05), Cm(h))
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = 0
            tf.margin_top = 0
            tf.margin_bottom = 0
            p = tf.paragraphs[0]
            p.line_spacing = 1.12
            for chunk, bold, color in ((s["label"] + "  ", True, "B4622A"),
                                       (s["title"] + "：", True, "1B3A5C"),
                                       (s["body"], False, "1F2933")):
                r = p.add_run()
                r.text = chunk
                r.font.size = Pt(BODY_PT)
                r.font.bold = bold
                r.font.name = "Microsoft YaHei"
                r.font.color.rgb = rgb(color)
            y = y + h + gap_extra / 2
        return y

    def checklist(slide, y, items):
        for item in items:
            lines = estimate_lines(item, (WIDTH - 0.1) * CM)
            h = (lines * 12.6 + 4) / CM
            tb = slide.shapes.add_textbox(Cm(LEFT + 0.1), Cm(y), Cm(WIDTH - 0.1), Cm(h))
            tf = tb.text_frame
            tf.word_wrap = True
            tf.margin_left = 0
            tf.margin_top = 0
            p = tf.paragraphs[0]
            p.line_spacing = 1.12
            r = p.add_run()
            r.text = item
            r.font.size = Pt(BODY_PT)
            r.font.name = "Microsoft YaHei"
            r.font.color.rgb = rgb("1F2933")
            y = y + h + 0.08
        return y

    def footer(slide, text):
        tb = slide.shapes.add_textbox(Cm(LEFT), Cm(28.35), Cm(WIDTH), Cm(0.6))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = text
        r.font.size = Pt(BODY_PT)
        r.font.name = "Microsoft YaHei"
        r.font.color.rgb = rgb("55636F")

    # ---- 第 1 页：正面
    s1 = prs.slides.add_slide(blank)
    band(s1, C.CARD["title"], "正面 / FRONT")
    y = section(s1, 3.0, C.INSPECTION["title"])
    rows = [[i["no"], i["name"], i["check"], i["threshold"], i["action"]] for i in C.INSPECTION["rows"]]
    widths = [1.2, 3.1, 5.4, 4.3, 4.8]
    y = table(s1, y + 0.14, C.INSPECTION["header"], rows, widths,
              table_height(C.INSPECTION["header"], rows, widths))
    y = section(s1, y + 0.4, C.RENEWAL["title"])
    y = steps(s1, y + 0.12, C.RENEWAL["steps"])
    y = section(s1, y + 0.32, C.LEVELS["title"])
    rows = [[r["level"], r["rule"], r["action"]] for r in C.LEVELS["rows"]]
    widths = [1.6, 7.0, 10.2]
    y = table(s1, y + 0.14, C.LEVELS["header"], rows, widths,
              table_height(C.LEVELS["header"], rows, widths))
    footer(s1, C.CARD["footer_front"])
    if y > BOTTOM_LIMIT:
        raise SystemExit("PPTX 第 1 页内容高度 %.2fcm 超过 %.2fcm" % (y, BOTTOM_LIMIT))

    # ---- 第 2 页：背面
    s2 = prs.slides.add_slide(blank)
    band(s2, "会员空间平台 · IT 运维速查卡（背面）", "背面 / BACK")
    y = section(s2, 3.0, C.TREE["title"])
    rows = [[n["label"], n["name"] + "\n" + n["signal"], n["command"], "下一分支：" + n["next"]]
            for n in C.TREE["nodes"]]
    widths = [1.3, 4.4, 6.7, 6.4]
    y = table(s2, y + 0.14, C.TREE["header"], rows, widths,
              table_height(C.TREE["header"], rows, widths))
    y = section(s2, y + 0.32, C.RECOVERY["title"])
    y = steps(s2, y + 0.1, C.RECOVERY["steps"], 0.2)
    y = section(s2, y + 0.26, C.INCIDENT["title"])
    y = steps(s2, y + 0.1, C.INCIDENT["steps"], 0.2)
    y = section(s2, y + 0.26, C.POST_RECOVERY["title"])
    y = checklist(s2, y + 0.12, C.POST_RECOVERY["items"])
    footer(s2, C.CARD["footer_back"])
    if y > BOTTOM_LIMIT:
        raise SystemExit("PPTX 第 2 页内容高度 %.2fcm 超过 %.2fcm" % (y, BOTTOM_LIMIT))

    prs.save(path)


def build_previews(pdf_path: str) -> list:
    import pymupdf

    made = []
    with pymupdf.open(pdf_path) as doc:
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=110)
            out = os.path.join(DIST, "preview-front.png" if i == 1 else "preview-back.png")
            pix.save(out)
            made.append(out)
    return made


def main() -> int:
    os.makedirs(DIST, exist_ok=True)
    register_fonts()
    build_styles()
    pdf_path = os.path.join(DIST, "IT-Ops-Quick-Reference-Card.pdf")
    pptx_path = os.path.join(DIST, "IT-Ops-Quick-Reference-Card.pptx")
    build_pdf(pdf_path)
    build_pptx(pptx_path)
    previews = build_previews(pdf_path)
    for path in [pdf_path, pptx_path] + previews:
        print("%-46s %8d bytes" % (os.path.basename(path), os.path.getsize(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
