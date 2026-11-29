"""Build the six OcrPage fixtures and their expected outputs (order 1914).

Every contract below is fictional: company and person names start with the word
for "example" plus invented wording, and all amounts are invented. The script
writes, per fixture,
  tests/fixtures/doc9/<id>.pages.json     the OcrPage[] input (geometry only)
  tests/fixtures/doc9/<id>.expected.json  the hand-authored expectation:
        clause_nos, clause_headings, removed_texts, kept_line_count,
        full_text, 50 char_map sample points, expected table grids.
The expectation is derived from the authored line roles (which lines are running
headers, which line is a page number, where a paragraph continues across pages),
never from the implementation under test.

Run:  python tools/make_fixtures.py
"""
from __future__ import annotations

import json
import math
import os
import re

PAGE_W = 595.0
PAGE_H = 842.0
HEADER_Y = 36.0
KEEP_TOP_Y = 52.0
FOOTER_Y = 792.0
PAGENO_Y = 808.0
BODY_Y = 110.0
STEP = 26.0
LINE_H = 14.0
MERGE = "merge"
TERMINALS = (chr(12290), chr(65294), ".", chr(65307), ";")
NEWLINE = chr(10)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "tests", "fixtures", "doc9"))


def line(text, y, height=LINE_H, x0=64.0, width=None):
    if width is None:
        width = max(120.0, min(470.0, 11.0 * len(text)))
    return {"text": text,
            "bbox": [round(x0, 2), round(y, 2),
                     round(x0 + width, 2), round(y + height, 2)]}


def shear_span(x0, y0, x1, y1, angle_deg):
    """Rotated scan: the box drifts in y across the page width."""
    if not angle_deg:
        return [x0, y0, x1, y1]
    slope = math.tan(math.radians(angle_deg))
    mid = (x0 + x1) / 2.0 - PAGE_W / 2.0
    dy = slope * mid
    return [x0, round(y0 + dy, 2), x1, round(y1 + dy, 2)]


def char_weight(ch):
    """Relative advance width used to lay out a synthetic glyph box."""
    if ch.isascii():
        if ch in "il.,:;'|!":
            return 0.45
        if ch.isupper() or ch.isdigit():
            return 0.62
        return 0.55
    if ch in "，。、；：（）「」“”":
        return 1.0
    return 1.0


def glyph_boxes(text, x0, y0, x1, y1, angle_deg=0.0):
    """Per-character boxes for one line: advances follow char_weight, then the
    whole box is sheared exactly like the line box so the fixture stays
    geometrically consistent with the skewed scan."""
    weights = [char_weight(ch) for ch in text]
    total = sum(weights) or 1.0
    span = x1 - x0
    boxes = []
    cursor = 0.0
    for ch, weight in zip(text, weights):
        left = x0 + span * (cursor / total)
        cursor += weight
        right = x0 + span * (cursor / total)
        boxes.append({"text": ch,
                      "bbox": shear_span(round(left, 2), y0, round(right, 2), y1,
                                         angle_deg)})
    return boxes


def table_spec(y0, x0, col_widths, row_heights, texts, merges=()):
    xs = [x0]
    for w in col_widths:
        xs.append(xs[-1] + w)
    ys = [y0]
    for h in row_heights:
        ys.append(ys[-1] + h)
    cells = []
    covered = set()
    for row, col, row_span, col_span in merges:
        cells.append({"text": texts[row][col],
                      "bbox": [xs[col], ys[row], xs[col + col_span],
                               ys[row + row_span]]})
        for rr in range(row, row + row_span):
            for cc in range(col, col + col_span):
                covered.add((rr, cc))
    for rr, row in enumerate(texts):
        for cc, text in enumerate(row):
            if (rr, cc) in covered:
                continue
            cells.append({"text": text,
                          "bbox": [xs[cc], ys[rr], xs[cc + 1], ys[rr + 1]]})
    return {"bbox": [xs[0], ys[0], xs[-1], ys[-1]],
            "cells": cells,
            "_texts": texts,
            "_merges": list(merges)}


def expected_grid(texts, merges=()):
    rows = len(texts)
    cols = max(len(r) for r in texts)
    grid = [["" for _ in range(cols)] for _ in range(rows)]
    for rr, row in enumerate(texts):
        for cc, text in enumerate(row):
            grid[rr][cc] = text
    for row, col, row_span, col_span in merges:
        grid[row][col] = texts[row][col]
        for rr in range(row, row + row_span):
            for cc in range(col, col + col_span):
                if (rr, cc) != (row, col):
                    grid[rr][cc] = ""
    return grid

CONTRACTS = []

CONTRACTS.append({
    "id": "contract-01-article",
    "title": "服务合同（第一条 / 第N条）",
    "clause_nos": ["1", "2", "3", "4", "5", "6", "7"],
    "pages": [
        {
            "header": "示例云仓科技有限公司",
            "pageno": "第 1 页 / 共 3 页",
            "body": [
                "会员空间服务合同",
                "合同编号：示例-2026-001",
                "甲方：示例星海智能科技有限公司",
                "乙方：示例云仓科技有限公司",
                "第一条 服务内容",
                "乙方向甲方提供会员空间平台使用服务，包括资源对接、活动场地与服务档案管理。",
                "乙方应按约定提供平台账号、操作培训与年度服务报告。",
                "第二条 服务期限",
                "服务期限自 2026 年 3 月 1 日起至 2027 年 2 月 28 日止。",
                "服务期满前三十日，双方可协商续约。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "第 2 页 / 共 3 页",
            "body": [
                "第三条 服务费用",
                "首年服务费为 336000 元，以分记账合计 33600000 分，甲方应于合同生效后十日",
                "内支付。第二年服务费按上一年度实际使用席位数据实结算。",
                "第四条 知识产权与保密",
                "乙方应保证交付的平台功能不侵犯任何第三方权利，并",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "第 3 页 / 共 3 页",
            "body": [
                (MERGE, "在合同期内持续提供版本升级与缺陷修复服务。"),
                "甲方不得将平台账号转借第三方使用。",
                "第五条 违约责任",
                "任何一方违约，应向对方支付合同总额百分之十的违约金。",
                "第六条 争议解决",
                "因本合同引起的争议，双方应协商解决；协商不成的，提交示例仲裁委员会仲裁。",
                "第七条 其他",
                "本合同一式两份，双方各执一份，自双方盖章之日起生效。",
            ],
        },
    ],
})

CONTRACTS.append({
    "id": "contract-02-cn-item",
    "title": "物资采购合同（一、二、编号；页脚；只出现 1 页的附件页眉）",
    "clause_nos": ["1", "2", "3", "4", "5", "6"],
    "pages": [
        {
            "header": "示例云仓科技有限公司",
            "footer": "内部资料 请勿外传",
            "pageno": "第 1 页 / 共 4 页",
            "body": [
                "会员空间物资采购合同",
                "合同编号：示例-2026-014",
                "一、采购标的",
                "甲方向乙方采购会议室显示设备 12 台、签到终端 4 台，型号见附件一。",
                "二、交付时间与地点",
                "乙方应于 2026 年 4 月 20 日前将全部设备送至甲方指定场地。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "footer": "内部资料 请勿外传",
            "keep_top": ["附件一 设备清单"],
            "pageno": "第 2 页 / 共 4 页",
            "body": [
                "三、验收标准",
                "设备到货后由甲方在五个工作日内完成开箱验收，验收标准以附件二为准。",
                "四、价款与支付",
                "合同总价为 128000 元，以分记账合计 12800000 分，验收合格后十五日内付清。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "footer": "内部资料 请勿外传",
            "pageno": "第 3 页 / 共 4 页",
            "body": [
                "五、质量保证",
                "设备保修期为验收合格之日起十二个月，保修期内非人为损坏由乙方免费更换。",
                "六、其他约定",
                "本合同未尽事宜，双方另行签订补充协议，补充协议与本合同具有同等效力。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "footer": "内部资料 请勿外传",
            "pageno": "第 4 页 / 共 4 页",
            "body": [
                "本合同自双方签字盖章之日起生效，一式两份。",
                "甲方：示例星海智能科技有限公司",
                "乙方：示例云仓科技有限公司",
            ],
        },
    ],
})

CONTRACTS.append({
    "id": "contract-03-dotted",
    "title": "运营服务协议（1. / 1.1 / 1.1.1 编号 + 付款节点表）",
    "clause_nos": ["1", "1.1", "1.1.1", "1.2", "2", "2.1", "2.2", "3", "3.1",
                   "3.2", "4"],
    "pages": [
        {
            "header": "示例云仓科技有限公司",
            "pageno": "第 1 页 / 共 3 页",
            "body": [
                "会员空间运营服务协议",
                "协议编号：示例-2026-031",
                "1. 总则",
                "1.1 目的",
                "本协议约定乙方向甲方提供会员空间日常运营、活动策划与资源对接服务。",
                "1.1.1 服务对象",
                "服务对象为甲方已签约的会员企业，不包含未签约的意向客户。",
                "1.2 术语",
                "会员指与甲方签订会员协议的企业法人，席位指平台内可独立登录的账号。",
                "2. 服务内容与标准",
                "2.1 日常运营",
                "乙方每周提供不少于三次现场运营支持，并提交运营周报。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "第 2 页 / 共 3 页",
            "body": [
                "2.2 活动策划",
                "乙方每季度策划不少于两场会员活动，活动方案需提前十日提交甲方确认。",
                "3. 服务费用与结算",
                "3.1 计价方式",
                "服务费按季度结算，每季度 96000 元，以分记账合计 9600000 分。",
                "3.2 付款节点",
                "付款节点见下表。",
            ],
            "tables": [
                {"y": 300.0, "x": 80.0, "cols": [140.0, 150.0, 150.0],
                 "rows": [30.0, 26.0, 26.0, 26.0],
                 "texts": [["付款节点", "付款比例", "付款金额（分）"],
                           ["协议生效", "40%", "3840000"],
                           ["第二季度首月", "30%", "2880000"],
                           ["服务期满", "30%", "2880000"]],
                 "merges": []},
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "第 3 页 / 共 3 页",
            "body": [
                "4. 附则",
                "本协议自双方签字之日起生效，有效期一年。",
            ],
        },
    ],
})

CONTRACTS.append({
    "id": "contract-04-skew-article",
    "title": "数据委托处理协议（Article N + （一）（二）；三页分别倾斜 1.2 / 0.8 / -1.6 度）",
    "skew": {1: 1.2, 2: 0.8, 3: -1.6},
    "clause_nos": ["1", "2", "2.1", "2.2", "3", "4"],
    "pages": [
        {
            "header": "示例云仓科技有限公司",
            "pageno": "Page 1 of 3",
            "body": [
                "会员数据委托处理协议",
                "协议编号：示例-2026-047",
                "Article 1 委托事项",
                "甲方委托乙方在其会员空间平台内处理会员企业的基础登记数据。",
                "Article 2 处理要求",
                "（一）乙方应按甲方书面指示处理数据，不得超范围使用。",
                "（二）乙方应保存处理记录，保存期限不少于三年。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "Page 2 of 3",
            "body": [
                "Article 3 安全保障",
                "乙方应采取加密传输、访问审计与最小授权措施，并在事件发生后四小时内",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "Page 3 of 3",
            "body": [
                (MERGE, "通知甲方。"),
                "乙方不得将会员数据用于本协议约定之外的任何用途。",
                "Article 4 协议期限",
                "本协议有效期与主合同一致，主合同终止时本协议同时终止。",
            ],
        },
    ],
})

CONTRACTS.append({
    "id": "contract-05-payment-table",
    "title": "付款协议（4 行 3 列含合并单元格付款表；页脚满 6 页；页眉只 1 页；机密页眉 2 页）",
    "clause_nos": ["1", "2", "3", "4", "5", "6", "7"],
    "keep_header_pages": [1],
    "pages": [
        {
            "header": "会员空间付款协议",
            "footer": "示例云仓科技有限公司 付款专用",
            "pageno": "第 1 页",
            "body": [
                "协议编号：示例-2026-058",
                "第一条 付款总额",
                "本协议项下服务费总额为 8000000 分（人民币八万元整），分两期支付。",
                "第二条 付款节点",
                "付款节点如下表所示。",
            ],
            "tables": [
                {"y": 300.0, "x": 70.0, "cols": [150.0, 150.0, 140.0],
                 "rows": [30.0, 26.0, 26.0, 26.0],
                 "texts": [["付款节点", "付款比例", "付款金额（分）"],
                           ["协议生效", "40%", "3200000"],
                           ["服务期满", "60%", "4800000"],
                           ["合计", "", "8000000"]],
                 "merges": [[3, 0, 1, 2]]},
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "rare": "机密 仅限签约方",
            "footer": "示例云仓科技有限公司 付款专用",
            "pageno": "第 2 页",
            "body": [
                "第三条 服务明细",
                "服务明细见下表。",
            ],
            "tables": [
                {"y": 280.0, "x": 70.0, "cols": [150.0, 130.0, 150.0],
                 "rows": [26.0, 26.0, 26.0, 26.0],
                 "texts": [["服务类别", "服务频次", "说明"],
                           ["日常运营", "每周三次", "现场支持"],
                           ["", "每月一次", "运营周报"],
                           ["活动策划", "每季度两场", "会员活动"]],
                 "merges": [[1, 0, 2, 1]]},
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "rare": "机密 仅限签约方",
            "footer": "示例云仓科技有限公司 付款专用",
            "pageno": "第 3 页",
            "body": [
                "第四条 发票",
                "乙方应在每笔款项到账后五个工作日内开具增值税普通发票。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "footer": "示例云仓科技有限公司 付款专用",
            "pageno": "第 4 页",
            "body": [
                "第五条 逾期责任",
                "甲方逾期付款的，每逾期一日按未付金额的万分之五支付违约金。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "footer": "示例云仓科技有限公司 付款专用",
            "pageno": "第 5 页",
            "body": [
                "第六条 变更与解除",
                "任何一方需变更本协议的，应提前三十日书面通知对方。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "footer": "示例云仓科技有限公司 付款专用",
            "pageno": "第 6 页",
            "body": [
                "第七条 其他",
                "本协议一式两份，双方各执一份，自盖章之日起生效。",
                "甲方：示例星海智能科技有限公司",
                "乙方：示例云仓科技有限公司",
            ],
        },
    ],
})

CONTRACTS.append({
    "id": "contract-06-skew-mixed",
    "title": "保洁服务协议（一、/（一）混用；三页分别倾斜 -2.0 / -1.4 / -2.6 度；页码 - N -）",
    "skew": {1: -2.0, 2: -1.4, 3: -2.6},
    "clause_nos": ["1", "1.1", "1.2", "2", "3", "4"],
    "pages": [
        {
            "header": "示例云仓科技有限公司",
            "pageno": "- 1 -",
            "body": [
                "会员空间保洁服务协议",
                "协议编号：示例-2026-072",
                "一、服务范围",
                "（一）公共区域",
                "乙方负责会员空间大堂、走廊与卫生间的日常保洁，每日不少于两次。",
                "（二）专属区域",
                "甲方专属办公室由甲方自行保洁，乙方不承担该项义务。",
                "二、服务时间",
                "乙方服务时间为工作日 8:00 至 18:00，节假日按甲方通知安排。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "- 2 -",
            "body": [
                "三、人员要求",
                "乙方派驻人员不少于四人，统一着装并佩戴工牌，进入甲方区域应登记。",
            ],
        },
        {
            "header": "示例云仓科技有限公司",
            "pageno": "- 3 -",
            "body": [
                "四、附则",
                "本协议自签订之日起生效，有效期一年。",
            ],
        },
    ],
})

HEADINGS = {
    "contract-01-article": [
        "第一条 服务内容", "第二条 服务期限", "第三条 服务费用",
        "第四条 知识产权与保密", "第五条 违约责任", "第六条 争议解决",
        "第七条 其他",
    ],
    "contract-02-cn-item": [
        "一、采购标的", "二、交付时间与地点", "三、验收标准",
        "四、价款与支付", "五、质量保证", "六、其他约定",
    ],
    "contract-03-dotted": [
        "1. 总则", "1.1 目的", "1.1.1 服务对象", "1.2 术语",
        "2. 服务内容与标准", "2.1 日常运营", "2.2 活动策划",
        "3. 服务费用与结算", "3.1 计价方式", "3.2 付款节点", "4. 附则",
    ],
    "contract-04-skew-article": [
        "Article 1 委托事项", "Article 2 处理要求",
        "（一）乙方应按甲方书面指示处理数据，不得超范围使用。",
        "（二）乙方应保存处理记录，保存期限不少于三年。",
        "Article 3 安全保障", "Article 4 协议期限",
    ],
    "contract-05-payment-table": [
        "第一条 付款总额", "第二条 付款节点", "第三条 服务明细", "第四条 发票",
        "第五条 逾期责任", "第六条 变更与解除", "第七条 其他",
    ],
    "contract-06-skew-mixed": [
        "一、服务范围", "（一）公共区域", "（二）专属区域", "二、服务时间",
        "三、人员要求", "四、附则",
    ],
}

RE_HEADING = [
    r"^第\s*[0-9一二三四五六七八九十百零〇]{1,4}\s*[条章节]",
    r"^[一二三四五六七八九十]{1,3}\s*、",
    r"^[（(]\s*[0-9一二三四五六七八九十]{1,3}\s*[）)]",
    r"^[0-9]{1,3}(\.[0-9]{1,3}){0,2}[.．\s、]",
    r"^Article\s+[0-9]{1,3}",
]


def is_heading(text):
    """Rule 1 re-stated independently of doc.structure.numbering."""
    t = text.strip()
    for pattern in RE_HEADING:
        if re.match(pattern, t, re.IGNORECASE):
            return True
    return False


def build_pages(spec):
    """Materialise the authored page roles into OcrPage dicts plus a role table."""
    pages = []
    roles = []
    for page_index, page_spec in enumerate(spec["pages"]):
        page_no = page_index + 1
        lines = []
        page_roles = []
        angle = spec.get("skew", {}).get(page_no, 0.0)

        def add(text, y, role, width=None, x0=64.0):
            box = line(text, y, x0=x0, width=width)["bbox"]
            sheared = shear_span(box[0], box[1], box[2], box[3], angle)
            lines.append({"text": text, "bbox": sheared,
                          "chars": glyph_boxes(text, box[0], box[1], box[2],
                                               box[3], angle)})
            page_roles.append({"text": text, "role": role})

        if page_spec.get("header"):
            add(page_spec["header"], HEADER_Y, "running_header")
        if page_spec.get("rare"):
            add(page_spec["rare"], KEEP_TOP_Y, "rare_header")
        for text in page_spec.get("keep_top", []):
            add(text, KEEP_TOP_Y, "body")

        y = BODY_Y
        for item in page_spec["body"]:
            role = "body"
            if isinstance(item, tuple):
                if item[0] != MERGE:
                    raise ValueError("unknown body marker %r" % (item,))
                role = "merged_continuation"
                text = item[1]
            else:
                text = item
            add(text, y, role)
            y += STEP

        if page_spec.get("footer"):
            add(page_spec["footer"], FOOTER_Y, "running_footer",
                x0=220.0, width=160.0)
        if page_spec.get("pageno"):
            add(page_spec["pageno"], PAGENO_Y, "page_number",
                x0=240.0, width=120.0)

        tables = []
        for t in page_spec.get("tables", []):
            tables.append(table_spec(t["y"], t["x"], t["cols"], t["rows"],
                                     t["texts"], t.get("merges", [])))

        pages.append(shear_page(page_no, lines, tables, angle))
        roles.append(page_roles)
    return pages, roles


def shear_page(page_no, lines, tables, angle):
    return {"page_no": page_no, "width": PAGE_W, "height": PAGE_H,
            "lines": lines, "tables": tables}

def char_box(bbox, pos, count):
    x0, y0, x1, y1 = bbox
    step = (x1 - x0) / count
    return [round(x0 + step * pos, 2), y0, round(x0 + step * (pos + 1), 2), y1]


def required_pages(total, coverage=0.6):
    if total <= 2:
        return total
    return max(2, int(math.ceil(total * coverage)))


def running_texts(pages, roles, coverage=0.6):
    """Texts that appear as a top/bottom line on enough pages to be a header."""
    seen = {}
    for page_index, page in enumerate(pages):
        for line_index, _item in enumerate(page["lines"]):
            role = roles[page_index][line_index]["role"]
            if role not in ("running_header", "running_footer"):
                continue
            text = page["lines"][line_index]["text"]
            seen.setdefault(text, set()).add(page_index + 1)
    need = required_pages(len(pages), coverage)
    return {text for text, pages_with in seen.items() if len(pages_with) >= need}


def replay(pages, roles, spec):
    """Independent expectation of full_text and its per-character page box.

    Built only from the authored roles and the requirement wording (60% rule,
    terminal punctuation, clause headings), never from doc.structure.
    """
    running = running_texts(pages, roles)
    parts = []
    boxes = []
    kept = []
    removed = []
    prev_text = None
    for page_index, page in enumerate(pages):
        page_no = page_index + 1
        first_kept = True
        for line_index, item in enumerate(page["lines"]):
            role = roles[page_index][line_index]["role"]
            text = item["text"]
            bbox = item["bbox"]
            if role == "page_number":
                removed.append(text)
                continue
            if role in ("running_header", "running_footer") and text in running:
                removed.append(text)
                continue
            merged = (first_kept and prev_text is not None
                      and prev_text.rstrip()[-1:] not in TERMINALS
                      and not is_heading(text))
            if not merged and parts:
                parts.append(NEWLINE)
                boxes.append((page_no, bbox))
            kept.append(text)
            glyphs = item.get("chars") or []
            for pos in range(len(text)):
                parts.append(text[pos])
                if len(glyphs) == len(text):
                    boxes.append((page_no, glyphs[pos]["bbox"]))
                else:
                    boxes.append((page_no, char_box(bbox, pos, len(text))))
            prev_text = text
            first_kept = False
    return "".join(parts), boxes, kept, removed


def sample_points(text):
    total = len(text)
    if total == 0:
        return []
    if total <= 50:
        return list(range(total))
    step = (total - 1) / 49.0
    return sorted({int(round(i * step)) for i in range(50)})


def main():
    os.makedirs(OUT, exist_ok=True)
    index = []
    for spec in CONTRACTS:
        pages, roles = build_pages(spec)
        full_text, char_boxes, kept, removed = replay(pages, roles, spec)
        samples = []
        for idx in sample_points(full_text):
            page_no, bbox = char_boxes[idx]
            samples.append({"index": idx, "char": full_text[idx],
                            "page_no": page_no, "bbox": bbox})
        tables = []
        for page_index, page in enumerate(pages):
            for table in page["tables"]:
                tables.append({"page_no": page_index + 1,
                               "bbox": table["bbox"],
                               "cells": expected_grid(table["_texts"],
                                                     table.get("_merges", []))})
                table.pop("_texts", None)
                table.pop("_merges", None)
        expected = {
            "id": spec["id"],
            "title": spec["title"],
            "page_count": len(pages),
            "clause_nos": spec["clause_nos"],
            "clause_headings": HEADINGS[spec["id"]],
            "removed_texts": removed,
            "running_texts": sorted(running_texts(pages, roles)),
            "kept_line_count": len(kept),
            "full_text": full_text,
            "char_samples": samples,
            "tables": tables,
        }
        write_json(os.path.join(OUT, spec["id"] + ".pages.json"),
                   {"id": spec["id"], "pages": pages})
        write_json(os.path.join(OUT, spec["id"] + ".expected.json"), expected)
        index.append({"id": spec["id"], "title": spec["title"],
                      "pages": len(pages), "clauses": len(spec["clause_nos"]),
                      "chars": len(full_text), "tables": len(tables)})
        print("%-26s pages=%-2d clauses=%-2d chars=%-4d tables=%d sample=%d"
              % (spec["id"], len(pages), len(spec["clause_nos"]), len(full_text),
                 len(tables), len(samples)))
    write_json(os.path.join(OUT, "index.json"), {"fixtures": index})


def write_json(path, payload):
    with open(path, "w", encoding="utf-8", newline=NEWLINE) as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
        fh.write(NEWLINE)


if __name__ == "__main__":
    main()
