# DataClaw

在 Codex 里输入话题即可检索公开资料，也可以直接从网址采集静态 HTML 正文。

## 话题搜索

在 DataClaw 中打开 Codex，直接输入 `$topic-search 城市阳台种菜`。也可以指定范围，例如 `$topic-search 近 30 天的开源语音识别模型，重点查 GitHub 和论文，整理 5 条`。

[$topic-search](.agents/skills/topic-search/SKILL.md) 用 Codex 联网搜索中英文关键词，核对原文并合并重复报道。默认在 `data/<话题>/<批次>/` 生成中文简报 `report.md` 和来源清单 `sources.jsonl`。只想看结果时加上“只给我链接和摘要，不存文件”。实际覆盖取决于搜索索引和网站可访问性。

有已核实可采集的静态网页时，Skill 调用 `.venv/bin/python -m src.collect <清单路径>`，只请求清单中标为 `ready` 的 HTML 和对应站点的 robots.txt。请仅使用核实过的清单。正文保存到同批次的 `collected/pages.jsonl`，去重、跳过和失败原因见 `collected/results.jsonl`。重复运行请换新批次。搜索由 Codex 完成，批量采集器接收清单。

## 安装依赖与按网址采集

使用 Python 3.12，在仓库根目录运行以下命令。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests
.venv/bin/python src/crawl.py https://example.org/ --output data/sample.jsonl
```

将示例网址替换为有权采集的页面。每行 JSON 包含 url、title 和 text。结果仅保存在当前工作区，重复运行请指定新文件名。

默认只采集入口页。添加 `--limit 10` 可按链接顺序最多检查十个同源网址，跳过的链接也计入上限。遵循 robots.txt，至少间隔一秒。遇到重定向请使用最终网址。

默认提取首个 article，其次是 main 或 body。可以用 `--selector '.post-content'` 指定正文。请先核对单页内容，再扩大范围。暂不执行 JavaScript，也不会自动合并分页文章。

## 健身动作库

[中文筛选表](datasets/fitness.csv) 和 [原始字段 JSONL](datasets/fitness.jsonl) 来自 [Free Exercise DB](https://github.com/yuhonas/free-exercise-db)（[Unlicense](https://github.com/yuhonas/free-exercise-db/blob/main/LICENSE)）。保留英文步骤，未下载图片。缺少步骤的记录在表中标为“原数据缺失”。分类沿用来源，未经专业审核。

运行 `python3 src/fitness.py` 可刷新 data/ 下的两个同名文件（覆盖旧导出）。使用 Python 3.10 或更高版本，无需安装依赖。

## 中英文健身检索

在仓库根目录运行，默认离线检索最多三条动作原文。

```sh
python3 -m src.rag '新手徒手练胸'
python3 -m src.rag 'How to do push-ups?' --json
python3 -c 'from src.rag import documents; import json; [print(json.dumps(d, ensure_ascii=False)) for d in documents()]' > corpus.jsonl
```

每个动作作为一个知识片段。跳过空步骤。数据来自 datasets/fitness.jsonl，中文标签和常见动作词表用于关键词检索。datasets/zh.json 为五条英文动作说明的中文摘要，未经专业审核。结果按数据源和动作 ID 溯源。关键词匹配不理解否定或复杂医疗问题。

可选生成模式需要在环境变量中配置可信的 OpenAI 兼容接口完整地址 RAG_CHAT_URL（含 /chat/completions）、RAG_MODEL 和 RAG_API_KEY。运行 `python3 -m src.rag '平板支撑怎么做' --answer` 会向该接口发送问题及检索结果，可能产生费用。生成的引用需要核对。

## 复用采集 Skills

在 DataClaw 仓库中打开新的 Codex 任务，可直接输入以下请求。若客户端未显示技能，指定对应的 SKILL.md 路径即可。

- [$source-discovery](.agents/skills/source-discovery/SKILL.md) 帮我找中英文增肌指南，列出可用全文和许可依据。
- [$web-crawler](.agents/skills/web-crawler/SKILL.md) 用上一步已确认的 HTML 来源，每站先采一页并核对正文。
- [$rag-builder](.agents/skills/rag-builder/SKILL.md) 把本批网页分块，检查原文和引用，输出 JSONL。

可按顺序组合，也可单独使用。发现来源依赖实际可用的搜索或目录服务。跨仓库复用时复制对应技能目录，单站采集还需 src/crawl.py 和 requirements.txt。话题搜索如需批量保存正文，请保留 DataClaw 目录结构和 src/collect.py。分块脚本仅依赖 Python 标准库。
