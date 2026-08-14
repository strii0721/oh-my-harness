# oh-my-harness

收集第三方 harness 生态的 **extensions / skills / MCP servers** 的 curated 仓库。

> 定位：按需收录**独立、可移植的第三方组件**（如 science-paper 这类可跨 harness 复用的 MCP server）。
> 收录形式：**文件本体入库**（直接存组件文件，不用软链接、不写条目级 markdown、不维护元信息）。
> 工作方式：点单制 —— 用户指定一个，收录一个。

## 目录结构

```
<分类>/<harness>/<名称>/
```

| 分类 | 内容 |
|---|---|
| [skills/](skills/) | Skill 集合 |
| [mcp/](mcp/) | MCP 服务器 |
| [extensions/](extensions/) | 扩展/插件（含规则包等） |

`<harness>` 为组件所属/所适配的 harness，如 `hermes`、`opencode`、`claude-code`、`pi`、`codex`、`通用`（跨 harness 可复用）。

每个条目一个子目录，内含组件文件本体（不含 .git/.venv/__pycache__ 等）。

## 收录原则

- 只收第三方（非本仓库作者自研的通用组件）或独立可移植组件
- **文件本体入库**：组件文件直接存进仓库子目录，不用软链接
- 不维护元信息（不写条目级 markdown）
- 标注 harness 兼容性（通过目录层级表达）
