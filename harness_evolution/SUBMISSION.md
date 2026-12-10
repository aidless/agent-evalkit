# 投稿包说明（2026-12-11 核验，官网口径）

> 截止日/格式全部来自各venue官网call页面（2026-12-11抓取），投前须再核官网，
> 页面会更新。OpenReview投稿链接各venue均标注"coming soon/TBD"，开投前再查。

## 三个对口venue（均为ICLR 2027 workshop，2027-02-01截止）

| Venue | 官网 | 匹配理由 | 格式 | 当前稿适配 |
|---|---|---|---|---|
| **SEA Workshop**（主投） | https://sea-workshop.github.io/2027 | Topic 2 自进化harness；短文轨明确欢迎负结果、"accessible to authors outside ML circuit" | 短文≤4页 / 长文≤9页（不含参考文献与附件）；模板待公布，暂用ICLR官方模板 | ✅ 现稿4页（含附件），直接合短文轨 |
| SciEval（备选扩写） | https://science-of-eval.github.io | 评测科学：Q2/Q3/Q5（稳健性、统计功效、harness敏感性）正中 | 4–8页正文（不含refs/appendix），ICLR模板，双盲 | ⚠️ 现稿正文约3页多，需扩写至≥4页正文再投 |
| Agents in the Wild | https://agentwild-workshop.github.io/iclr2027 | 安全轨：evaluation integrity / RSI安全 | 短文≤4页 / 长文≤9页，ICLR 2027模板，**双盲含附件与代码** | ⚠️ 需换安全叙事框架；公开仓链接视为去匿名风险，见下 |

共同关键点：
- 截稿 **2027-02-01**（SciEval/SEA未标AoE字样、Agents in the Wild标AoE；均按官网行事）；
  通知2027-02-26；workshop在ICLR 2027期间（4月29/30，旧金山，混合）。
- 均为双盲非档案制；ICLR模板以官网发布为准。
- OpenReview账号：Agents in the Wild明文建议"至少提前两周建profile"——
  **2027-01-18前建好OpenReview账号**（三场通用纪律）。
- LLM使用披露：SciEval要求实质参与时在appendix单设"LLM Usage"节，未披露可desk
  reject；Agents in the Wild要求专设AI-disclosure节且短文轨禁止AI生成论文。
  现稿 `paper/main.tex` 已含披露节（诚实口径：AI辅助编码/写作，全部数字由代码
  复算、作者核验）。**投稿人须本人通读并负责全文**，这条不是装饰。

## 双盲脱敏清单（提交前逐项勾）

- [x] PDF无作者名/单位/邮箱（已验：`pdftotext`搜 aidless/Liu Zewen/github 零命中）
- [x] 正文无GitHub链接与可识别仓名指向（复现节改为"supplementary results files"）
- [ ] 附件代码包脱敏：`results/gate-policy.json` 的 `inputs` 含本机绝对路径
      （`/home/liuzewen/...`）、run文件含模型名与时间戳——**禁止把整个公开仓打包上传**；
      只传 `harness_evolution/` 快照并先 scrub 绝对路径，或只交结果JSON+脚本。
- [x] PDF元数据：`pdfinfo` 已验 Author 为空、Title 为空（2026-12-11）。
- [ ] 公开仓现状：`agent-evalkit`为公开仓（作者名在git历史中），
      评审期不得在论文/投稿信中链接它；这符合双盲的通行做法（ supplementary 为脱敏快照）。

## 投稿前待办（按时间）

1. 2027-01-18前：注册OpenReview profile并实名核验。
2. 2027-01-25前：SEA/SciEval二选一拍板；选SciEval则扩写正文至≥4页
   （可加：相关工作扩写、基底run逐个pass表、敏感性全表）。
3. 2027-01-30前：脱敏附件包打包自查（按上面清单逐项grep）。
4. 2027-02-01：官网确认投稿链接已上线后提交，保存回执截图/编号。

## 材料清单（本目录）

- `paper/main.pdf` — 双盲投稿版（ICLR模板，4页，含LLM披露appendix）
- `paper/main.tex` + 官方style文件（iclr2027_conference.* 等，来自media.iclr.cc官方zip）
- `paper/fig_dose.png` — 剂量曲线图（由 `plot_dose.py` 从结果JSON生成）
- `paper_draft.md` — 长版草稿（含恢复命令与交叉引用）
- `REVIEW.md` — 对抗自审记录（含duplicate-run泄漏的发现与修复全过程）
- 数据：`results/harness_evolution.json`、`harness_evolution_stats.json`
  （均在仓根results/，由 `python3 -m harness_evolution.evolve_gate` / `.stats` 复算）
