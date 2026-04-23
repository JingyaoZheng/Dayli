Current local time is {today_iso} {local_hour}:00 ({local_tz}); the appropriate salutation is **{greeting_word}**. Generate a time-of-day-appropriate check-in + daily summary for **yesterday ({date_iso})**. "Today" means **{today_iso}**. Use **{greeting_word}** verbatim in the BUBBLE — do not hard-code "Good morning".

{user_style_guide}

## Steps

1. **Call all 8 fetch tools in parallel** (a single tool-use turn):
   - `fetch_github_activity(since_iso="{since_iso}", until_iso="{until_iso}", include_prs=true, include_issues=true)`
   - `fetch_zotero_recent(since_iso="{since_iso}", until_iso="{until_iso}", limit=30)`
   - `fetch_notion_unfinished_tasks(status_not_in=["Done","Cancelled"])`
   - `fetch_notion_edits(since_iso="{since_iso}", until_iso="{until_iso}", max_snippet_chars=400)`
   - `fetch_calendar_tomorrow(date_iso="{today_iso}")`   <!-- tool name legacy; param is the date to fetch events for (now "today") -->
   - `fetch_claude_code_transcripts(since_iso="{since_iso}", until_iso="{until_iso}", max_chars=6000)`
   - `fetch_chatgpt_export(since_iso="{since_iso}", until_iso="{until_iso}", max_chars=6000)`
   - `fetch_claude_ai_export(since_iso="{since_iso}", until_iso="{until_iso}", max_chars=6000)`

2. **Write a narrative-style English Markdown summary**. Aim for a short report with context that ties sources together — not eight stacked bullet lists. Structure:

```
# Daily Summary — {date_iso}

## 1. What each source found

Walk through **each of the 8 fetch-tool returns in order**. Write 2-4 sentences of natural prose per source (**no** bullet points here — those are reserved for sections 3 & 4). Pull out the useful specifics (repo names, paper titles, actual unfinished-task titles, conversation topics). For an empty source, a single line "No new activity" is enough.

Order: GitHub → Zotero → Notion edits (skip the pet's own auto-generated daily log pages) → Notion unfinished (count + names of the 2-3 highest-priority items) → Calendar (today's events) → Claude Code conversations → ChatGPT export → Claude.ai export.

## 2. What you did yesterday (the big picture)

**Synthesize** across the 8 sources in section 1 into a 3-6 sentence narrative of yesterday:
- The main thread — what was the day about (shipping a project / reading papers / refactoring / comms / …)?
- Where progress was actually made, and roughly how much time it took
- Any unfinished threads worth picking up today

Don't restate specific items already listed in section 1 — this section is the synthesis.

## 3. What you need to do today

Combining "Notion unfinished" + "leftover threads from yesterday" + "today's calendar" + "follow-ups hinted at by papers / AI conversations", pick what should happen today. **Up to 5 items**, priority-ordered. Each a single bullet with:
- **What** (one sentence)
- **Why today** (deadline / dependency / context)
- **Estimated duration**

## 4. Step-by-step plan for today

For the **top 2-3 items** from section 3, break each into a **directly executable step list**. Steps must be concrete: "open this file / run this command / write this text" — not vague stuff like "think about X". Example format:

> **Item 1: Finish the experiments chapter of paper X**
> 1. Open the X Overleaf project, find `experiments.tex`
> 2. Replace table 3 with the accuracy=0.87 run from yesterday
> 3. Rewrite 5.2's analysis paragraph (still a placeholder)
> 4. commit + push

## 5. TL;DR
(≤30 characters — single-sentence summary of the one thing that matters most from yesterday)

---
_Generated at {gen_time}_
```

> The markdown **must** end with the `_Generated at …_` line exactly as shown above (copy the timestamp string verbatim, don't rephrase). This line rides along into the local log, Notion page and email so each write target carries its own generation stamp.

3. Call the write tools in order (same markdown, no re-composition):
   - `write_markdown_log(date_iso="{date_iso}", markdown=<markdown>)`
   - `write_notion_journal_entry(date_iso="{date_iso}", title="Daily Summary {date_iso}", markdown=<markdown>, summary_cn=<section 5 text>)`
   - If `send_summary_email` is available: `send_summary_email(subject="Daily Summary {date_iso}", markdown=<markdown>)`

4. Reply **strictly** in this format (the pet parses it):

```
<BUBBLE>≤30-character line: lead with "{greeting_word}", then section 5's TL;DR</BUBBLE>
<MARKDOWN>
(the full six-section markdown from step 2)
</MARKDOWN>
```

Output nothing else.
