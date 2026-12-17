# hckypptskill

面向产学研合作的中文科研PPT技能：将论文、实验图表、专利与产品图片组织成有科研证据、有合作价值、可编辑的学术演示文稿。

适用于科研成果交流、技术供需对接、企业合作路演和研究进展汇报。默认采用红白学术视觉、高图证密度和同源图片/色块连续转场，也可按用户样稿调整。

## 特点

- **证据先行**：核对图注、对照、单位、倍率与研究阶段，再提炼结论。
- **合作导向**：从具体问题、真实成果，衔接企业需求和可共同推进的工作。
- **高密度排版**：机制、数据、实物和专利按内容选择不同构图，减少重复空卡片。
- **连续转场**：同源图片和独立红色背景承担Morph衔接，默认关闭文字弹出和逐项点击。
- **同步检查**：以最终成品页序核对总页数、目录、页脚和真实进度。
- **原生可编辑**：要求保留文本、形状、图片等对象，交付前渲染并检查关键转场。

## 安装到 Codex

将整个仓库放到技能目录下的 `hckypptskill` 文件夹，确保 `SKILL.md` 位于该文件夹根目录。

macOS / Linux：

```bash
git clone https://github.com/haochonghe318-cyber/hckypptskill.git ~/.codex/skills/hckypptskill
```

Windows PowerShell：

```powershell
git clone https://github.com/haochonghe318-cyber/hckypptskill.git "$env:USERPROFILE\.codex\skills\hckypptskill"
```

若已设置 `CODEX_HOME`，使用其下的 `skills/hckypptskill`。目标目录已存在时先检查现有内容，不直接覆盖。安装后在新会话中调用；若列表未更新，重新加载客户端。

## 调用示例

```text
使用 $hckypptskill。
面向食品企业技术负责人，报告10分钟，共15页，含封面、目录和独立结尾。
以附件PPT为基础，保留每页大标题，采用附件参考图的风格。
使用我提供的PDF正文图表、实验图片与专利图，突出原料评价、产品开发和菌种创新。
不放聊天截图，不要文字弹出；相邻页用同源图片和红色区块平滑衔接。
将可编辑PPT保存在我指定的文件夹。
```

建议提供：最新基础PPT或报告主题、受众与合作目的、时长/页数、参考风格、可用材料、必须保留或禁止的内容、输出位置。不必预先整理成复杂表格；助手会从材料中梳理，仅询问影响结果的关键缺项。

## 工作方式

整理要求 → 阅读材料与核对图证 → 编排叙事/页数 → 校准代表页 → 全稿排版 → 连续转场 → 成品核验。

入口见 [SKILL.md](SKILL.md)，证据、设计和验收细节位于 [references](references)。本仓库是供AI执行的技能与辅助工具，不是自动生成任意PPT的一键渲染程序。文稿生成依赖执行环境中的PPTX编辑和渲染能力；Morph实播需目标软件支持。10分钟和15页只是示例，可自由调整。

仓库不包含实际项目的PPT、论文PDF、专利扫描件、私人路径、联系人或未发表研究数据。使用者自行提供素材，并确认其使用和公开展示权限。

## 只读检查工具

Python 3.10及以上，脚本仅使用标准库：

```bash
python scripts/inspect_deck.py report.pptx --expected-slides 15 --report audit.json
python scripts/inspect_deck.py report.pptx --fail-on-findings
```

脚本按演示文稿真实页序检查页数、页脚候选、图片引用、时间线、重复Morph名称和命名进度条。进度条需采用顶层原生形状，命名为 `progress-track` / `progress-fill`，按 `i/N` 检查。它不能替代科学审核、目录语义核验、全稿渲染和实际播放。

默认成功生成报告退出0；开启 `--fail-on-findings` 且有发现退出1；读取失败退出2。数字分数和时间线行为属于待复核候选，可能并非错误。

运行工具测试：

```bash
python -m unittest discover -s tests -v
```

## 许可证

[MIT](LICENSE)。欢迎复用、改进和提交问题反馈。
