# clawhunt-1914-contract-structure

合同 OCR 结构的组装模块（订单 1914 / 【S5-DOC-009】）：把 DOC-006 / DOC-007 产出的逐页
`OcrPage` 组织成可供字段抽取使用的 `ContractStructure`。

```
build_structure(pages: list[OcrPage]) -> ContractStructure
```

输出四个字段：

| 字段 | 内容 |
| --- | --- |
| `full_text` | 剔除页眉页脚与页码行、并完成跨页合并后的全文 |
| `char_map` | 与 `full_text` 等长；第 i 项是该字符的 `(page_no, bbox)` |
| `clauses` | `[{clause_no, heading, text, char_start, char_end, page_from, page_to}]` |
| `tables` | `[{page_no, bbox, cells[行][列]}]` |

纯函数：只读输入结构，不访问网络、数据库或环境变量中的任何服务地址。

## 运行与测试

无第三方运行时依赖（仅 Python 标准库 3.11+）。测试用 pytest。

```
python -m pytest -q            # 全量用例
python -m pytest tests/test_clauses.py -q
python examples/minimal_selfcheck.py   # 零依赖自检，打印 AC1-AC4 PASS
python tools/make_fixtures.py  # 重新生成 6 份夹具与期望（可选）
```

预期输出：`213 passed`，退出码 0。实测日志见 `docs/checks/pytest.log`。

## 输入结构（OcrPage）

```json
{
  "page_no": 1,
  "width": 595.0,
  "height": 842.0,
  "lines":  [{"text": "第一条 服务内容", "bbox": [64, 110, 240, 124],
              "chars": [{"text": "第", "bbox": [64, 110, 78, 124]}]}],
  "tables": [{"bbox": [70, 300, 510, 408],
              "cells": [{"text": "付款节点", "bbox": [70, 300, 220, 330]}]}]
}
```

`bbox` 为 `[x0, y0, x1, y1]`，单位 pt，原点在页面左上角。

`chars` 是**可选**的字级框（DOC-006/007 若能给出就填）：

- 给出且 `len(chars) == len(text)`、逐字拼接等于 `text` 时，`char_map` 直接用这些框，**精确到字**；
- 缺失、数量不符或拼不回原文时整条忽略，退回「行框横向等分」的估算；
- 两种来源都不会混用，测试 `tests/test_inputs.py` 覆盖了三种不符形态。

`OcrPage.from_dict()` 对畸形输入直接抛 `ValueError` 并指出字段（缺 `page_no`、
缺 `width`/`height`、尺寸非正、`lines`/`tables` 不是列表、行缺 `bbox`），
不会让 `None` 静默流进 `full_text` 或 `char_map`；`build_structure()` 对非 `OcrPage`
对象抛 `TypeError`。

## 编号规则

编号识别按「最长优先」匹配，归一化后的 `clause_no` 决定了 AC1 的序列比较：

| 原文写法 | 层级 | `clause_no` | 说明 |
| --- | --- | --- | --- |
| `第一条` / `第1条` / `第十二条` | 1 | `1` / `1` / `12` | 中文数字与阿拉伯数字同号 |
| `第一章` | 1 | `1` | 章视为一级 |
| `第一节` | 2 | `<当前一级>.<n>` | 节视为二级 |
| `一、` / `二、` | 1 | `1` / `2` | 中文数字转整数 |
| `（一）` / `(二)` | 2 | `<当前一级>.<n>` | 括号项挂在当前一级下 |
| `1.` / `1.1` / `1.1.1` | 1 / 2 / 3 | 原样（去前导零） | 段数即层级 |
| `Article 1` / `Article 1.2` | 1 / 2 | `1` / `1.2` | 英文条款 |

边界：

- 编号必须在行首；正文中间出现编号不切条。
- `1.1.1` 不会被拆成 `1` 与 `1.1`（最长优先）。
- 裸数字行（如 `12 台设备…`）不是编号：`1.` 必须带点或空白分隔。
- 疑似编号但后面没有正文（例如标题单独成行、下一行就是页脚）仍成条，`text` 为空串，
  `has_body=false`。
- 表格区域内的行不参与编号识别（单元格里的「第一条」属于表格内容）。

`clauses[i].text` 由 `full_text[char_start:char_end]` 切出，因此必然与全文一致。

## 页眉页脚与页码剔除

- 判定：把同一页顶区 / 页底区的行按「归一化文本 + 归一化 y」聚类；归一化会把数字串替换为
  `#`（页码变化不影响聚类），y 指 `bbox 中心 y / 页高`。
- 阈值：簇覆盖的页数 / 总页数 ≥ `0.6` 判为页眉或页脚。6 页文档需要 4 页（60%），5 页中的
  3 页（60%）命中，5 页中的 2 页（40%）保留。**2 页及以下文档改用「出现于全部页面」**。
- 位置：只允许出现在页顶 12% 或页底 12% 区域（`band_ratio=0.12`）；正文中部重复出现的
  合同标题不会当作页眉。同一文本在不同 y 上（容差 `0.02` 页高）算不同簇。
- 页码行单独剔除，正则覆盖 `第 X 页 / 共 Y 页`、`第X页/共Y页`、`第 X 页`、`- X -`、
  `Page X of Y`；不含 `共…页` 或 `of…` 的裸数字行不剔除，避免误伤编号行。
- 剔除的行不占 `full_text` 字符位，`char_map` 同步跳过，偏移零丢失。

## 跨页段落合并

三个条件同时成立才合并：

1. 上一页最后一行不以句号（`。`、`.`）或分号（`；`、`;`）结尾；
2. 下一页首行不是条款编号（规则 1 的判定为否）；
3. 两行行高相差不超过 2.5 倍（防止把标题行或印章行接到正文）。

合并处**不插入换行**（CJK 直接相连；两侧都是 ASCII 字母数字时补一个空格），因此
`char_map` 中该段落在第二页。

## 表格还原

按单元格 bbox 的边界线聚类：

1. 每个格子的左右边界贡献 x 线、上下边界贡献 y 线；
2. 相距 ≤ `grid_tolerance`（2 pt）的线合并为一条；
3. 列数 = x 线数 - 1，行数 = y 线数 - 1；
4. 格子吸附到最近的线，跨多列的格子 `col_span > 1`，跨多行的 `row_span > 1`；
5. 文本写在跨度的**左上角**，被覆盖的格填 `""`（空串，不是 `None`，也不重复文本）；
6. 某行格数较少时补空串，保证每行长度一致。

一个表格跨页时按 `page_no` 输出多个 `tables` 条目，不做跨页合并（本单范围）。

## 已知限制

- **字符级 bbox**：优先用 `OcrLine.chars` 的字级框（精确）；没有字级框时退回行框横向
  等分（估算，几何上保证「字符落在其所属行框内」「首字符 x0 = 行 x0、末字符 x1 = 行 x1」，
  但不是真实字形框）。两处入口都在 `doc/structure/build.py` 的 `char_bbox()`。
  本仓库 6 份夹具都带字级框，因此 AC3 的 50 个采样点比对的是精确框。
- 换行符归属：`full_text` 中的 `\n` 记到其后那一行的页面与行框上。

## 目录

```
doc/structure/models.py     BBox / OcrLine / OcrPage / ContractStructure 等数据模型
doc/structure/numbering.py  五种编号写法与归一化
doc/structure/headers.py    页眉页脚聚类、60% 阈值、页码正则
doc/structure/build.py      full_text + char_map + clauses 组装、跨页合并
doc/structure/tables.py     行列坐标聚类、合并单元格左上归属
tests/fixtures/doc9/        6 份虚构合同的 OcrPage 与期望输出 JSON
tests/                      pytest 用例（AC1–AC4、输入契约与反向对照）
docs/checks/                实测日志
tools/make_fixtures.py      夹具与期望生成脚本
tools/make_evidence.py      生成 docs/checks/ 下的实测日志
examples/minimal_selfcheck.py  零依赖自检脚本（不 import 本模块，独立复述四条规则）
```

快速自检（不需要安装任何东西，也不依赖本包）：

```
python examples/minimal_selfcheck.py
```

它用约 100 行独立代码重建一个两页小样本，逐条断言 AC1–AC4 并打印 4 行 PASS；
`tests/test_example.py` 会以子进程运行它，确保脚本本身可执行且确实没有 import 本模块。

## 对接点

- 上游 DOC-006 / DOC-007：只消费 `OcrPage`。若上游字段名不同，改
  `doc/structure/models.py` 的 `OcrPage.from_dict()` 即可，其余模块不受影响。
- 下游字段抽取：消费 `ContractStructure`；`clauses[].char_start/char_end` 可直接用于原文
  高亮，`tables[].cells` 已是等宽二维数组。

## 夹具说明

6 份合同全部虚构（角色名以「示例」开头，金额虚构），几何上覆盖：多页页眉页脚、页脚满页、
只出现在 1 页的附件标题（25% → 应保留）、只出现在 2 页的机密标记（6 页文档 33% → 应保留，
是 60% 阈值的保留侧对照）、跨页段落合并、表格页与合并单元格、扫描倾斜（-2.6° 到 +1.2°，
整页 y 漂移）、以及只出现在 2 页而不够阈值的页眉（保留侧）。

| 夹具 | 页数 | 条款数 | 表格 | 覆盖点 |
| --- | --- | --- | --- | --- |
| contract-01-article | 3 | 7 | – | 第一条 / 第N条、跨页合并、满页页眉 |
| contract-02-cn-item | 4 | 6 | – | 一、二、编号、页脚满页、单页附件标题保留 |
| contract-03-dotted | 3 | 11 | 1 | 1. / 1.1 / 1.1.1、付款节点表 |
| contract-04-skew-article | 3 | 6 | – | Article N、（一）（二）、三页倾斜 +1.2/0.8/-1.6 度 |
| contract-05-payment-table | 6 | 7 | 2 | 4 行 3 列含横向合并的付款表、纵向合并表、满页页脚 |
| contract-06-skew-mixed | 3 | 6 | – | 一、与（一）混用、- N - 页码、倾斜 -2.0/-1.4/-2.6 度 |

