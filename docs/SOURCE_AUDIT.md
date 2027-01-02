# 官方来源核验记录

审计基准日期：2027-01-01

## 法律规则

| 项目 | 官方来源 | 核验结论 |
|---|---|---|
| 2026年第85号令 | https://www.cnipa.gov.cn/art/2026/7/30/art_74_207457.html | 官方原文；2026-07-28公布，2026-09-01施行；共24条 |
| 2017年第76号令 | https://www.cnipa.gov.cn/art/2017/7/11/art_99_28206.html | 官方历史原文；2017-08-01施行；2026-09-01起废止 |
| 新旧规章过渡 | https://www.cnipa.gov.cn/art/2026/8/26/art_75_207731.html | 2026-09-01起提交按新办法；此前已提交仍按旧办法 |
| 新版请求书及线上流程 | 同上实施通知及其附件 | 复审/无效业务转入“专利事务服务”模块；新请求书表格启用 |

以上来源核验不等于规则代码已经获得法律专业签核。结构化条款在注册表中标记为 `draft_legal_review_required`，规则集保持 inactive。法条适用、主体同意范围、请求材料和例外条款仍需专利法律专业人员复核后才能激活。

## 分类数据来源

| 数据集 | 官方来源 | 本地抽取现状 | 尚未完成 |
|---|---|---|---|
| 绿色技术专利分类体系 | https://www.cnipa.gov.cn/art/2023/8/30/art_75_187105.html；附件 https://www.cnipa.gov.cn/module/download/downfile.jsp?classid=0&filename=623a4a47623d4823b07d5991b6e8fbae.pdf | 201条JSON行；IPC 2023 | 与官方表逐行核对，确认202行IPC小类统计与201行JSON之间的统计口径差异 |
| 战略性新兴产业分类与IPC参照表（2021）（试行） | https://www.cnipa.gov.cn/art/2021/2/10/art_75_156716.html；附件 https://www.cnipa.gov.cn/module/download/downfile.jsp?classid=0&filename=df0927f185934197b3cc222a84413c98.docx | 388条聚合JSON行 | 官方通知说明1,872条参照关系；需对照附件DOCX确认聚合与排除表达式完整性 |
| 关键数字技术专利分类体系（2023） | https://www.cnipa.gov.cn/art/2023/9/25/art_75_187769.html；附件 https://www.cnipa.gov.cn/attach/0/d32119ae1faa4fbf9e308824862f87dd.pdf | 584条JSON行 | 官方统计表记载585个技术分支；定位缺失/合并的一行并逐条核对 |

因此当前状态区分为：官方来源 `verified`，数据逐行复核 `pending_row_reconciliation`。匹配结果只能标记为 provisional。

## IPC / 外观设计分类版本

- 国家知识产权局通知：https://www.cnipa.gov.cn/art/2026/12/30/art_75_209918.html
- IPC 2027.01旧到新对照表：https://www.cnipa.gov.cn/art/2026/12/29/art_3161_209926.html
- IPC 2027.01新到旧对照表：https://www.cnipa.gov.cn/art/2026/12/29/art_3161_209927.html
- 自2027-01-01起启用 IPC 2027.01；相较 IPC 2026.01 修订713个分类号，其中新增541、删除109、分类位置变化63。
- 官方分类表：https://www.cnipa.gov.cn/art/2026/12/29/art_3161_209924.html
- 外观设计第16版洛迦诺分类表自2027-01-01实施：https://www.cnipa.gov.cn/art/2026/12/31/art_75_209915.html
- 洛迦诺产品项转移表：https://www.cnipa.gov.cn/art/2026/12/29/art_3163_209928.html

现有三个分类数据集的基准版本分别为绿色技术IPC 2023、关键数字技术IPC 2022、战略性新兴产业IPC 2020.01。战略性新兴产业表的版本争议已由后续官方答复解决：2026-04-29咨询问题中提到2006.01，但该次答复并未确认；国家知识产权局2026-07-08针对同一2021参照表的官方答复明确引用《国际专利分类表（IPC 2020.01）》，并说明表内关键词用于进一步限定IPC范围。因此战略性新兴产业表的IPC基准标记为 `verified: IPC 2020.01`。但本地388条聚合行与官方1,872条参照关系的逐行对照仍未完成，不能据此宣称数据表完全核验。

## 发布门禁

1. 由具备资质的专利法律人员审核并签署两套规则集的条文映射、例外、过渡与证据要求。
2. 三个分类表与官方附件逐行核对，解决201/202、388/1,872、584/585统计差异。
3. 按官方IPC 2027.01新旧对照表完成映射，保留原始分类版本与映射来源。
4. 由专家建立至少100个脱敏黄金案件，明确每个案例的预期结果与法条定位。
5. 在DSH实际运行环境完成安装、资源路径、离线、中文文档、报告和真实脱敏案件验收。


## 分类表使用口径
国家知识产权局专利文献部2026-06-24答复明确，同一IPC分类号可能对应多个行业领域，不能仅凭IPC分类号作为战略性新兴产业专利的判定依据，应结合分类表中的关键词进一步限定：https://www.cnipa.gov.cn/jact/front/mailpubdetail.do?sysid=12&transactId=490065

关键数字技术分类体系官方说明同样要求结合关键词概述开展统计分析；一个IPC分类可对应多个技术分支，统计时应按规则去重。来源：https://www.cnipa.gov.cn/attach/0/d32119ae1faa4fbf9e308824862f87dd.pdf


### Strategic emerging industries IPC baseline
The 2026-07-08 CNIPA official reply explicitly cites IPC 2020.01 as the version used by the 2021 Strategic Emerging Industries table and explains that keywords further narrow the IPC scope: https://www.cnipa.gov.cn/jact/front/mailpubdetail.do?sysid=12&transactId=538675. The earlier 2026-04-29 inquiry mentioned IPC 2006.01 in the question, but its reply did not confirm that premise. The later 2026-07-08 reply resolves the baseline as IPC 2020.01. Local row reconciliation remains pending.

### Strategic table attachment link correction
On 2027-01-01 the attachment link was opened directly from the official CNIPA notice page (2021-02-10). The canonical attachment filename is `df0927f185934197b3cc222a84413c98.docx`; the previous `70cd2e1a...` filename was not the attachment URL exposed by the current official notice page and has been replaced in the source manifest. The official DOCX itself is served as a binary Office archive and could not be reliably parsed in this runtime, so the 388-row local extract and IPC edition conflict remain unresolved. Source notice: https://www.cnipa.gov.cn/art/2021/2/10/art_75_156716.html
