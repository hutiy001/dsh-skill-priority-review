# 专利优先审查评判技能 · dsh-skill-priority-review

专利优先审查条件核对、IPC/分类参照匹配、材料缺口识别和可追溯报告。技能名：`priority-review`。

> 本技能是决策辅助工具，不是审批机关，不保证请求获准，也不替代专利法律专业意见。

## V2.0-alpha 已实现

- 保留原 DSH 插件入口、Cordis bundle、原分类 JSON 和旧 CLI。
- 新增领域契约、案件状态机、独立版本管理、不可覆盖输入基线、事实/证据/评判 schema。
- 新增法律规则注册中心，支持按请求提交日期选择2017年第76号令或2026年第85号令。
- 新增来源可追溯的法律规则解释器、Article 5/6与旧办法Article 3/4独立理由、证据链核验、IPC/分类引擎、文档解析。
- 新增案件端到端评估服务、仲裁引擎、六道质量闸门、冻结评估快照和Markdown/JSON报告。
- 新增V2结构化JSON CLI：`assets/priority-review/tools/v2_cli.py`。
- 旧CLI通过严格兼容适配器保留，避免破坏原 DSH 调用。

## 官方来源与当前门禁

2017年第76号令、2026年第85号令及2026-08-26新旧规章过渡通知的官方来源已核验；三套分类体系的官方发布来源也已核验。具体URL和审计结论见 [SOURCE_AUDIT.md](docs/SOURCE_AUDIT.md)。

但需严格区分“官方来源已核验”和“代码已获得专业签核”：

- 两套法律规则均为 `source_verification=verified`，但 `rule_authoring_status=draft_legal_review_required`、`status=draft`。V2仅输出 provisional 预分析，未通过专利法律专业人员审核前不得激活。
- 三套分类表的官方来源已确认，但本地JSON尚未逐行核对：绿色技术201行JSON vs 官方202个IPC小类；战略性新兴产业388行聚合数据 vs 官方1,872条参照关系；关键数字技术584行JSON vs 官方585个技术分支。国知局2026-06-24答复还明确：同一IPC号可对应多个行业，不能只凭IPC号认定产业归属，必须结合关键词和技术内容。
- 中国国家知识产权局自2027-01-01启用IPC 2027.01（修订713个分类号）；当前分类表仍保留原始历史基准，尚未完成新旧IPC映射。战略性新兴产业表采用IPC 2020.01，已由CNIPA 2026-07-08官方答复明确确认；此前咨询问题中的2006.01并非答复结论。该表仍因388行聚合数据与1,872条官方参照关系尚未逐行核对而保持预分析状态。外观设计第16版洛迦诺分类表也自2027-01-01实施，尚未集成。

## 安装

```powershell
git clone https://github.com/hutiy001/dsh-skill-priority-review.git
plugin_manager install_bundle <克隆目录>
```

DSH 插件入口和技能资源路径保持兼容。

## V2 案件工作流

先导入文档、证据并冻结不可变输入基线（`--store` 应指向用户选择的安全本地目录）：

```powershell
python assets/priority-review/tools/v2_cli.py freeze --case case.json --document application.docx --document evidence.pdf --evidence evidence.json --store .\\priority-review-private --case-out case.frozen.json
```

再基于冻结案件评估，并使用同一存储目录核验基线及保存评估快照：

```powershell
python assets/priority-review/tools/v2_cli.py evaluate --case case.frozen.json --store .\\priority-review-private --json out.json --md report.md
```

TXT/MD 使用标准库；DOCX/PDF 需 `pip install -r requirements-documents.txt`。扫描版PDF尚未内置OCR。

事实必须使用 `{value, verification_status}` 结构；规则可用的确认状态仅为 `user_confirmed` 或 `reviewer_verified`。证据对象应包含文件哈希、页码/定位及真实性、相关性、审核状态。样例位于 `assets/priority-review/examples/`。

## 旧版兼容 CLI

```powershell
python assets/priority-review/adapters/strict_legacy_cli.py tables
python assets/priority-review/adapters/strict_legacy_cli.py lookup --table digital --code 4.1.2
python assets/priority-review/adapters/strict_legacy_cli.py match --case application.docx --ipc "H04L9/40,G06F9/455"
```

旧 `judge` 子命令只作兼容期保守分析；旧 `--policy`、`--evidence` 等文本参数不能证明实际文件已上传、可定位或已核验。正式V2案件分析优先使用结构化CLI。

## 测试

```powershell
node scripts/verify-bundle.mjs .
python scripts/verify-data.py
python scripts/run-tests.py
```

或 `npm run verify:all`。

## 发布验收包

- [V2.0 Release Acceptance](docs/RELEASE_ACCEPTANCE.md)
- 法律专业人员签核模板：`release/legal-review-signoff.template.json`
- DSH 真机验收模板：`release/dsh-acceptance.template.json`
- 黄金案例 Schema：`tests/golden_cases/case.schema.json`
- 官方分类表逐行对照工具：`python scripts/reconcile-classification.py --table green --official <normalized-official-rows.json>`

## 尚未满足的正式发布门禁

1. 专利法律专业人员审核并签署两套规则集。
2. 三套分类表逐行核对并解决官方统计数与本地JSON差异。
3. 完成IPC 2027.01及洛迦诺第16版的分类映射。
4. 建立100个以上由专家独立审核的脱敏黄金案例。
5. DSH真实运行环境安装和端到端验收。

这些工作需要专业人员、官方附件逐行校对或用户本地DSH环境；本PR不伪造验收结果。PR保持未合并，主分支不受影响。

## 文档

- [Architecture](docs/ARCHITECTURE.md)
- [Interfaces](docs/INTERFACES.md)
- [Data governance](docs/DATA_GOVERNANCE.md)
- [Source audit](docs/SOURCE_AUDIT.md)
- [Security](docs/SECURITY.md)
- [Migration](docs/MIGRATION.md)

## License

MIT
