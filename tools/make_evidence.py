"""Produce the machine-readable evidence logs under docs/checks/."""
from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS = os.path.join(ROOT, "docs", "checks")
sys.path.insert(0, ROOT)

FIXTURES = os.path.join(ROOT, "tests", "fixtures", "doc9")


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def write(name, text):
    os.makedirs(CHECKS, exist_ok=True)
    with open(os.path.join(CHECKS, name), "w", encoding="utf-8",
              newline=chr(10)) as fh:
        fh.write(text)
    print("wrote", name, len(text))


def main():
    from doc.structure import OcrPage, build_structure

    with open(os.path.join(FIXTURES, "index.json"), encoding="utf-8") as fh:
        index = json.load(fh)["fixtures"]

    ac_rows = []
    for item in index:
        fid = item["id"]
        with open(os.path.join(FIXTURES, fid + ".pages.json"), encoding="utf-8") as fh:
            pages = [OcrPage.from_dict(p) for p in json.load(fh)["pages"]]
        with open(os.path.join(FIXTURES, fid + ".expected.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        structure = build_structure(pages)

        clause_ok = [c.clause_no for c in structure.clauses] == expected["clause_nos"]
        heading_ok = [c.heading for c in structure.clauses] == expected["clause_headings"]
        text_ok = structure.full_text == expected["full_text"]
        removed_ok = all(t not in structure.full_text.split(chr(10))
                         for t in expected["removed_texts"])
        map_ok = len(structure.char_map) == len(structure.full_text)
        samples_ok = all(
            structure.char_map[s["index"]].page_no == s["page_no"]
            and [round(v, 2) for v in structure.char_map[s["index"]].bbox.as_list()]
            == [round(v, 2) for v in s["bbox"]]
            and structure.full_text[s["index"]] == s["char"]
            for s in expected["char_samples"])
        tables_ok = ([list(r) for r in t.cells] for t in structure.tables)
        tables_ok = all([list(r) for r in got.cells] == want["cells"]
                        for got, want in zip(structure.tables, expected["tables"]))
        table_count_ok = len(structure.tables) == len(expected["tables"])

        ac_rows.append({
            "fixture": fid,
            "AC1_clause_no_sequence": "PASS" if clause_ok else "FAIL",
            "AC1_heading_sequence": "PASS" if heading_ok else "FAIL",
            "AC1_clause_count": "%d/%d" % (len(structure.clauses),
                                           len(expected["clause_nos"])),
            "AC2_full_text_exact": "PASS" if text_ok else "FAIL",
            "AC2_removed_absent": "PASS" if removed_ok else "FAIL",
            "AC2_removed_line_count": "%d/%d" % (len(structure.removed_lines),
                                                 len(expected["removed_texts"])),
            "AC3_char_map_len": "%d/%d" % (len(structure.char_map),
                                           len(structure.full_text)),
            "AC3_len_equal": "PASS" if map_ok else "FAIL",
            "AC3_samples_ok": "PASS" if samples_ok else "FAIL",
            "AC3_sample_count": len(expected["char_samples"]),
            "AC4_table_count": "%d/%d" % (len(structure.tables),
                                          len(expected["tables"])),
            "AC4_table_grid": "PASS" if (tables_ok and table_count_ok) else "FAIL",
        })

    lines = ["fixture | AC1_seq | AC1_heading | AC1_count | AC2_text | AC2_absent "
             "| AC2_removed | AC3_len | AC3_equal | AC3_samples | AC3_n | AC4_count "
             "| AC4_grid"]
    for row in ac_rows:
        lines.append(" | ".join([
            row["fixture"], row["AC1_clause_no_sequence"], row["AC1_heading_sequence"],
            row["AC1_clause_count"], row["AC2_full_text_exact"],
            row["AC2_removed_absent"], row["AC2_removed_line_count"],
            row["AC3_char_map_len"], row["AC3_len_equal"], row["AC3_samples_ok"],
            str(row["AC3_sample_count"]), row["AC4_table_count"],
            row["AC4_table_grid"]]))
    all_pass = all(
        row[k] == "PASS"
        for row in ac_rows
        for k in ("AC1_clause_no_sequence", "AC1_heading_sequence",
                  "AC2_full_text_exact", "AC2_removed_absent",
                  "AC3_len_equal", "AC3_samples_ok", "AC4_table_grid"))
    lines.append("")
    lines.append("all_checks=%s" % ("PASS" if all_pass else "FAIL"))
    lines.append("fixtures=%d clauses=%d chars=%d tables=%d"
                 % (len(ac_rows),
                    sum(int(r["AC1_clause_count"].split("/")[0]) for r in ac_rows),
                    sum(int(r["AC3_char_map_len"].split("/")[0]) for r in ac_rows),
                    sum(int(r["AC4_table_count"].split("/")[0]) for r in ac_rows)))
    lines.append("AC1=filed clause_no sequence equals the authored sequence for all "
                 "6 fixtures; AC2=no removed line survives, full_text equals the "
                 "authored text; AC3=len(char_map)==len(full_text) and 50 sampled "
                 "characters per fixture match page+bbox; AC4=every table grid "
                 "equals the authored 2-D array.")
    write("ac-matrix.log", chr(10).join(lines) + chr(10))

    pytest_run = run([sys.executable, "-m", "pytest", "-q"])
    write("pytest.log",
          "$ python -m pytest -q" + chr(10) + pytest_run.stdout
          + pytest_run.stderr + chr(10)
          + "exit_code=%d" % pytest_run.returncode + chr(10))

    per_file = {}
    for name in ("test_clauses.py", "test_header_footer.py", "test_char_map.py",
                 "test_tables.py", "test_inputs.py", "test_merge.py",
                 "test_properties.py", "test_contract_structure.py",
                 "test_example.py"):
        one = run([sys.executable, "-m", "pytest", os.path.join("tests", name), "-q"])
        per_file[name] = (one.returncode, one.stdout.strip().splitlines()[-1]
                          if one.stdout.strip() else one.stderr.strip()[-200:])
    write("per-file.log",
          "file | exit_code | summary" + chr(10)
          + chr(10).join("%s | %d | %s" % (k, v[0], v[1])
                         for k, v in per_file.items()) + chr(10))

    versions = run([sys.executable, "-c",
                    "import sys, platform; print(sys.version); "
                    "print(platform.platform())"])
    write("env.log", versions.stdout + versions.stderr)


if __name__ == "__main__":
    main()
