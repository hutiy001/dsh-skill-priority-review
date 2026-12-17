# 优先审查评判技能 · dsh-skill-priority-review

拿不准一件专利技术方案能不能走**优先审查**？本技能按《专利优先审查管理办法》（2026-07-28 国家知识产权局令第 85 号公布，2026-09-01 施行）逐条核对形式要件与请求理由，并自动比对三张专利分类表，给出证据分级的符合性结论、命中条目（附 PDF 页码）和可直接抄进请求书的证明文件表述。

技能名：`priority-review`。任何智能体可加载。

## 它判什么

1. **硬门槛（第四条、第八条等）**：案件类型与阶段（发明须实审且未作首次处理）、分案/同日又申实用新型/本程序内已加快、预审合格或双边协议（不适用本办法）等，逐项给出 `PASS / MAYBE / FAIL / NA / UNKNOWN`，缺信息一律标"待核实"，不用默认值代替。
2. **请求理由（第五条五种情形）**：逐项看支撑材料齐不齐；第（一）项（新兴产业和未来产业、关键核心技术攻关）自动比对三张表。
3. **三表匹配（证据分级）**：
   - **A**＝IPC 命中"全部涉及"，或数字表 IPC＋关键词双命中；
   - **B**＝IPC 命中"部分涉及"或仅 IPC 命中（宽分类，引用前须核实技术实质）；
   - **C**＝仅关键词命中（弱线索）；
   - **X**＝命中但被表里"不含"的排除。
4. **报告**：`--md` 输出的中文报告含结论、形式要件表、理由支撑表、命中条目（原编号/名称/PDF 页码）、须人工认定事项与证明文件表述；`--json` 留结构化数据。

## 内置数据

| 文件 | 内容 | 条目数 |
|---|---|---|
| `assets/priority-review/data/green.json` | 《绿色技术专利分类体系》 | 201 |
| `assets/priority-review/data/strategic.json` | 《战略性新兴产业分类与国际专利分类参照关系表（2021）（试行）》 | 388 |
| `assets/priority-review/data/digital.json` | 《关键数字技术专利分类体系（2023）》 | 584 |

另有 `references/priority-measures-2026.md`（办法全文 24 条）与 `references/tables-notes.md`（三表说明与适用边界）。

## 安装

```powershell
git clone https://github.com/hutiy001/dsh-skill-priority-review.git
# 然后在 DSH 中：
plugin_manager install_bundle <克隆目录>
```

加载后技能目录出现 `priority-review`，按触发词自动或手动 `skill` 调用。技能正文每次加载重读，改 `SKILL.md` 立即生效。

脚本依赖 Python 3.8+，仅用标准库，无需安装第三方包。

## 用法

```powershell
$py = "python"
$tool = "assets\priority-review\tools\priority_review.py"

# 列出三张表
& $py $tool tables

# 按原编号查条目
& $py $tool lookup --table digital --code 4.1.2

# 只做分类表匹配
& $py $tool match --case 申请文件.docx --ipc "H04L9/40,G06F9/455"

# 完整评判并出报告
& $py $tool judge --case 申请文件.txt --ipc "H04L9/40" --type 发明 `
  --first-action no --pre-review no --bilateral no --divisional no --same-day-utility no `
  --already-accelerated no --applicants-count 1 --electronic yes --recommended yes `
  --grounds 1 --request-date 2026-12-01 --json out.json --md 报告.md
```

## 边界（必读）

- 三张表是**统计参照关系，不是法定资格名单**；IPC 命中只证明"分类号下专利与该技术相关"。
- 第五条前提"重要的创新价值以及转化运用前景"、第（一）项的实质认定，工具一律不判，报告单列为"须人工认定事项"。
- 结论只会是"形式条件通过 / 可能符合 / 证据偏弱 / 不符合 / 不适用"，不会断言"肯定能通过"。
- 请求日早于 2026-09-01 的案件适用 2017 年旧办法；双边/多边协议优先审查与快速预审按有关规定处理，不适用本办法。

## 本地自测

```powershell
node scripts/verify-bundle.mjs .
```

## 许可

MIT
