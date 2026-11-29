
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
            for pos in range(len(text)):
                parts.append(text[pos])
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
