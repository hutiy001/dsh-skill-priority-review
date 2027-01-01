# 专利优先审查评判技能 · dsh-skill-priority-review

将专利优先审查条件核对、IPC/分类参照匹配、材料缺口识别和报告生成组合为一个可追溯的辅助评判技能。技能名：`priority-review`。

> **重要边界**：本技能是决策辅助工具，不是审批机关，不保证请求获准。三张分类表属于统计参照，不是法定资格名单。法律规则和分类数据的官方来源核验状态见注册表；未核验的规则不得作为确定性结论依据。

## V2.0 本轮变更

- 保留原 DSH 插件入口、Cordis bundle、原分类 JSON 和旧 CLI，采用渐进式模块化单体迁移。
- 新增领域契约、事实/证据/评判 schema、规则注册中心、数据来源清单、仲裁引擎、质量闸门和不可覆盖的本地 JSON 快照存储。
- 新增严格兼容 CLI，修正已知风险：缺失申请人数量不再推定为单一申请人；第八条“一般不予”不自动解释为绝对禁止；文字陈述不再等同已提交证据；旧办法案件不再套用新办法。
- 当前 2017/2026 法律规则集及三张分类数据集均标记为待官方来源核验。该状态是有意设置的安全门禁，不得直接改为 verified/active。
- 旧匹配/报告引擎仍保留；完整法律规则、IPC、证据和报告引擎拆分尚未全部完成。

## 当前功能与数据

| 数据文件 | 条目数 | IPC 基准 | 来源状态 |
|---|---:|---|---|
| `assets/priority-review/data/green.json` | 201 | IPC 2023 | 待官方核验 |
| `assets/priority-review/data/strategic.json` | 388 | IPC 2020.01 | 待官方核验 |
| `assets/priority-review/data/digital.json` | 584 | IPC 2022 | 待官方核验 |

法律规则注册表：`assets/priority-review/data/legal/registry.json`。  
分类数据清单：`assets/priority-review/data/source-manifest.json`。

## 安装

```powershell
git clone https://github.com/hutiy001/dsh-skill-priority-review.git
plugin_manager install_bundle <克隆目录>
```

DSH 技能注册入口和资源定位保持兼容。

## V2 统一评估

从仓库根目录执行：

```powershell
python assets/priority-review/tools/v2_cli.py evaluate --case assets/priority-review/examples/case.v2.example.json --json out.json --md report.md
```

结构化案件事实必须带 `verification_status`，证据对象必须带文件哈希、位置和审核状态。样例见 `assets/priority-review/examples/`。结果目前为预分析，不能作为最终法律结论。

## 旧版兼容 CLI

从仓库根目录执行：

```powershell
$py = "python"
$tool = "assets\priority-review\adapters\strict_legacy_cli.py"

& $py $tool tables
& $py $tool lookup --table digital --code 4.1.2
& $py $tool match --case 申请文件.docx --ipc "H04L9/40,G06F9/455"
& $py $tool judge --case 申请文件.txt --ipc "H04L9/40" --type 发明 --first-action no --substantive-exam yes --pre-review no --bilateral no --divisional no --same-day-utility no --already-accelerated no --applicants-count 1 --electronic yes --recommended yes --grounds 1 --request-date 2026-12-01 --json out.json --md 报告.md
```

兼容入口会对旧评判逻辑施加保守保护。注意：旧 CLI 的 `--policy`、`--evidence`、`--public-interest` 仍然是文本输入，不能证明实际材料已上传、可定位或经核验；不得将其视为完整证据对象。

## 测试

```powershell
node scripts/verify-bundle.mjs .
python scripts/verify-data.py
python scripts/run-tests.py
```

或使用 `npm run verify:all`（要求环境提供 Node.js 与 Python）。

黄金测试集目标为至少 100 个独立人工审核案例。当前仅建立规范，未伪造标准案例；未完成前不得宣称已达到专家验证门槛。

## 架构文档

- [Architecture](docs/ARCHITECTURE.md)
- [Interfaces](docs/INTERFACES.md)
- [Data governance](docs/DATA_GOVERNANCE.md)
- [Security](docs/SECURITY.md)
- [Migration](docs/MIGRATION.md)

## 许可

MIT
