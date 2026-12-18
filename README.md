# DataClaw

采集公开静态 HTML 正文。使用 Python 3.12，在仓库根目录运行以下命令。

```sh
python3 -m venv .venv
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
