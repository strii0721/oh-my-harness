# science-paper 契约

本仓库把 openscience 项目（Apache-2.0）的文献检索连接器移植为 MCP server。
本文档定义连接器与工具之间的稳定契约；T2/T3 实现连接器时必须遵守。

## 1. 命中结构 `ConnectorHit`（`science_paper/types.py`）

`@dataclass`，字段如下：

| 字段    | 类型                  | 必填 | 说明                                   |
| ------- | --------------------- | ---- | -------------------------------------- |
| `id`    | `str`                 | 是   | 源内稳定标识（DOI / arXiv id / PMID…） |
| `title` | `str`                 | 是   | 记录标题                               |
| `summary` | `str \| None`       | 否   | 摘要 / 简介片段                        |
| `url`   | `str \| None`         | 否   | 源站记录规范 URL                       |
| `score` | `float \| None`       | 否   | 相关性分数（源提供时）                 |
| `extra` | `dict[str, Any]`      | 否   | 源特有结构字段，原样透传（默认 `{}`）  |

## 2. 连接器接口 `Connector`（Protocol）

实现类需提供上述 catalog 元数据属性与三个方法：

```python
class Connector(Protocol):
    id: str
    name: str
    domain: str
    description: str
    formats: list[str] | None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]: ...
    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None: ...
    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile: ...
```

- `search(query, opts)` → `list[ConnectorHit]`。`SearchOptions` 含 `limit`、`params`。
- `fetch(id, opts)` → `dict[str, Any] | None`（记录；未找到返回 `None`）。
- `fetchFile(id, format, opts)` → `FetchedFile{body: str, mime: str}`（文件）。
- 忽略不支持的 `opts` 字段；HTTP 层由 T2/T3 使用 `httpx` 实现。

## 3. Registry（`science_paper/registry.py`）

- `register(connector)`：重复 id 抛 `ValueError`。
- `get(id) -> Connector | None`、`has(id) -> bool`、`all() -> list[Connector]`、
  `by_domain(domain)`。
- `catalog() -> list[dict]`：可序列化目录（`id/name/domain/description/formats`）。
- 模块级单例 `registry = Registry()`，当前为空，T2/T3 在其中注册。
- 连接器实现放 `science_paper/connectors/literature/`（已建目录）。

## 4. MCP 工具（`science_paper/server.py`）

stdio transport，`name="science-paper"`，`@mcp.tool()` 注册三个工具：

| 工具 | 签名 | 返回 |
| --- | --- | --- |
| `science_list_dbs` | `() -> str` | 按 domain 分组的目录文本；无注册时返回 "No scientific databases are registered yet." |
| `science_search` | `(db: str, query: str, limit: int = 10) -> str` | 命中列表文本；db 未注册返回提示 + 可用列表；连接器未实现时返回 "connector not implemented" |
| `science_fetch` | `(db: str, id: str, format: str \| None = None) -> str` | 记录文本；db 未注册返回提示 + 可用列表；连接器未实现时返回 "connector not implemented" |

## 5. 数据库 id（7 个，T2/T3 填入）

```
arxiv, openalex, pubmed, crossref, semantic-scholar, europepmc, biorxiv
```

均属 `domain = "literature"`。

## 6. 运行方式

```bash
uv sync
.venv/bin/python -m science_paper.server
```

连接 MCP 客户端后依次调用 `science_list_dbs` → `science_search` → `science_fetch`。
