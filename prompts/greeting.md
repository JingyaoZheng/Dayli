当前时刻是 {today_iso} {local_hour}:00（{local_tz}），对应的问候语是 **{greeting_word}**。请为昨天 **{date_iso}** 生成一条应景的问候 + 日报。"今日"指 **{today_iso}**。BUBBLE 里请直接用 **{greeting_word}**（而不是硬编码的"早安"）。

{user_style_guide}

## 步骤

1. **并行调用** 8 个 fetch 工具（一次 tool-use 里全部发起）：
   - `fetch_github_activity(since_iso="{since_iso}", until_iso="{until_iso}", include_prs=true, include_issues=true)`
   - `fetch_zotero_recent(since_iso="{since_iso}", until_iso="{until_iso}", limit=30)`
   - `fetch_notion_unfinished_tasks(status_not_in=["Done","Cancelled"])`
   - `fetch_notion_edits(since_iso="{since_iso}", until_iso="{until_iso}", max_snippet_chars=400)`
   - `fetch_calendar_tomorrow(date_iso="{today_iso}")`   <!-- tool name legacy; param is the date you want events for (now 今日) -->
   - `fetch_claude_code_transcripts(since_iso="{since_iso}", until_iso="{until_iso}", max_chars=6000)`
   - `fetch_chatgpt_export(since_iso="{since_iso}", until_iso="{until_iso}", max_chars=6000)`
   - `fetch_claude_ai_export(since_iso="{since_iso}", until_iso="{until_iso}", max_chars=6000)`

2. **撰写叙事性中文 Markdown 总结**。要的是有上下文、串得起来的短报告，不是八个子弹点列表堆叠。结构如下：

```
# {date_iso} 日报

## 一、各数据源的发现

把 8 个 fetch 工具的返回**逐源**梳理一遍，每源一段 2-4 句自然语言总结（**不**用子弹点；子弹点留给第三、四节）。铺出有价值的细节（仓库名 / 论文题目 / 未完成任务的具体标题 / 对话主题），空的源用"无新活动"一行带过即可。

顺序：GitHub → Zotero → Notion 编辑（跳过宠物自己写的日报页） → Notion 未完成（数量 + 最高优先级的 2-3 条名字） → 日历（今日事件） → Claude Code 对话 → ChatGPT 导出 → Claude.ai 导出。

## 二、昨天你做了什么（整体总结）

把第一节八个源的信息**串起来**，3-6 句话写一段昨天的整体叙事：
- 主线是什么（赶项目 / 读论文 / 改架构 / 沟通 / …？）
- 具体推进了哪一块、用了多少时间
- 有没有未收尾的线索值得今天接上

不要重复第一节里已经说过的具体条目，这节是**综合**。

## 三、今天需要做什么

综合"Notion 未完成" + "昨日遗留线索" + "今日日历" + "论文 / AI 对话里暗示的后续"，挑出今天该做的事，**最多 5 项**，按优先级从高到低。每项一个子弹点，写清楚：
- **做什么**（一句话）
- **为什么是今天**（deadline / 依赖 / 上下文）
- **预估时长**

## 四、今天一步步怎么做

对第三节里最关键的 **2-3 项**，每项拆成**可直接执行的步骤清单**。步骤要具体到"打开哪个文件 / 跑什么命令 / 写什么内容"，避免"思考一下 X"这种空话。格式示例：

> **项 1：完成 X 论文的实验章节**
> 1. 打开 Overleaf 的 X 项目，找到 `experiments.tex`
> 2. 把 table 3 替换为昨天跑完的 accuracy=0.87 版本
> 3. 重写 5.2 节 analysis 段（现在还是 placeholder）
> 4. commit + push

## 五、一句话总结
（≤30 字中文，昨日最主要的一件事，用于气泡）

---
_生成于 {gen_time}_
```

> markdown **必须**以上方示例里那一行 `_生成于 …_` 结尾（时间就照搬示例里的字符串，一字不改）。这行会跟随 markdown 一起写进本地日志、Notion 页面和邮件，方便事后追溯是哪一次跑出来的报告。

3. 依次调用 write 工具（同一份 markdown，不重复组织）：
   - `write_markdown_log(date_iso="{date_iso}", markdown=<markdown>)`
   - `write_notion_journal_entry(date_iso="{date_iso}", title="{date_iso} 每日总结", markdown=<markdown>, summary_cn=<第五节一句话>)`
   - 若 `send_summary_email` 可用，也调一次：`send_summary_email(subject="每日总结 {date_iso}", markdown=<markdown>)`

4. 最后 **严格** 按此格式回复（供宠物解析）：

```
<BUBBLE>≤30 字气泡文案：用 "{greeting_word}" 起头 + 第五节那句 TL;DR</BUBBLE>
<MARKDOWN>
（第 2 步那份完整 markdown）
</MARKDOWN>
```

其他字符都不要输出。
