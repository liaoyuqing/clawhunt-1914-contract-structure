# 订单 1914 · 【S5-DOC-009】会员空间平台 · 合同条款切分、页眉页脚剔除与字符坐标映射

- 类别：backend  难度：hard  托管金额：11200 分
- 状态：in_progress  escrow：funded  返修：0/3
- 截止：2026-12-02T01:05:05.415046
- 交付方式：platform_only
- 仓库所有者：-/-

## 验收标准

1. 6 份夹具的条款数量与 clause_no 序列与期望输出完全一致（pytest 通过）
2. 页眉页脚与页码行在 full_text 中不再出现（测试断言）
3. 任取 50 个字符，char_map 回查得到的页码与坐标与夹具一致（测试通过）
4. 含合并单元格的付款表格还原为期望的行列结构

## 需求原文

【项目背景】客户是一家商务会员空间（约 100 家会员企业），正在从「场地运营方」升级为「产业资源连接平台」（下称「会员空间平台」）：会员数据中台与 CRM、知识库与 SOP 工作台、资源对接与商机流转、招商业务员工作台、微信小程序会员端、官网、管理驾驶舱，以及一组 AI 辅助工具。系统私有化部署在客户自有云账号，数据主权归客户。第一期共 30 周、6 个阶段，拆成 1500 个独立工单，本单是其中之一，由核心团队统一验收、集成。
【统一技术约定】后端 Python 3.11+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16（pgvector）/ Redis；工作台前端 React + TypeScript + TDesign；小程序为微信原生 + TypeScript + TDesign 小程序组件。业务表统一含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at（软删除）；金额一律以「分」存整数；配置与密钥只从环境变量读取；不得引入向境外发送数据的第三方 SDK；依赖其他工单的接口时，用接口桩或 mock 先行，并在 README 写明对接点。
【数据与保密】只用虚构的测试数据，不得使用任何真实个人信息或企业信息；交付物中不出现客户名称；本单信息仅用于完成本单。
【交付方式】代码：GitHub 仓库或 PR 链接（私有仓库请邀请审核），附 README（运行与测试方法）和测试结果；设计：Figma 链接或源文件；文档：Markdown、Word 或 PDF。
【所属阶段】Stage v AI 辅助工具 · 模块：文档自动化（合同字段识别、报价单）
【本单范围】实现 build_structure(pages: list[OcrPage]) -> ContractStructure，把逐页识别结果组织成可供字段抽取使用的结构。输出：full_text（全文拼接）；char_map（full_text 每个字符到 (page_no, bbox) 的映射数组，供原文定位使用）；clauses [{clause_no, heading, text, char_start, char_end, page_from, page_to}]；tables [{page_no, bbox, cells[行][列]}]。规则：1）编号识别支持「第一条 / 第1条」「一、」「（一）」「1. / 1.1 / 1.1.1」与 Article 1；2）同一文本在 60% 以上页面的相同位置出现视为页眉页脚并剔除，页码行（第 X 页 / 共 Y 页）一并剔除；3）跨页段落合并：上一页末行不以句号、分号结尾且下一页首行不是条款编号时合并；4）表格用行列坐标聚类还原单元格，合并单元格按左上角归属。输入只来自 DOC-006 / DOC-007 的 OcrPage 结构，不调用任何外部服务。
【交付物】结构化模块代码、6 份虚构合同的 OcrPage 输入夹具与期望输出 JSON、pytest 测试、README（含编号规则说明）
【依赖】无（可先用接口桩或 mock）
