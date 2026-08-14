# openscience-paper-skills

把 openscience（Apache-2.0）的文献检索连接器移植为 MCP server（FastMCP，stdio transport）：
**arxiv / openalex / pubmed / crossref / semantic-scholar / europepmc / biorxiv** 7 个文献库的
检索、单条记录获取与 PDF 直链提取。

## 工具

- `science_list_dbs` — 列出全部数据库（按 domain 分组）
- `science_search(db, query, limit=10)` — 检索，返回命中（含摘要；arxiv/semantic-scholar 带 PDF 直链）
- `science_fetch(db, id, format=None)` — 按 id 取记录；biorxiv 支持 `format=pdf` 下载全文

## 运行

```bash
uv sync
.venv/bin/python -m science_paper.server
```

Hermes 侧通过 `mcp_servers.science` 配置注册（详见 `science-paper` skill）。

## 测试

```bash
.venv/bin/python -m pytest tests/ -q
```

mock 解析测试 + `@requires_network` 真实 API 冒烟。

## 已知限制

- biorxiv PDF 下载被 Cloudflare 403（环境限制，连接器报错明确）
- semantic-scholar 无 key 时公共池 429（支持 `S2_API_KEY` 环境变量提额）

## 许可证

Apache-2.0，移植自 [openscience](https://github.com/SyntheticSciences/OpenScience) 的
`backend/cli/src/science/connectors/literature/`，各文件头注明出处。
