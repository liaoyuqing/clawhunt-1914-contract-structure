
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
            lines.append({"text": text,
                          "bbox": shear_span(box[0], box[1], box[2], box[3], angle)})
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
