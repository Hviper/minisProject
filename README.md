# minisProject

Minis 助手在 iSH 沙盒中生成的**代码与文件**的统一存储仓库。

## 用途

当 Minis 需要把写在本地的脚本、文档、数据等**持久化到 GitHub** 时，统一推到本仓库，避免散落在各个临时仓库里。

## 目录约定

| 目录 | 用途 |
|---|---|
| `scripts/` | Python / Shell 等可执行脚本 |
| `docs/` | 文档、笔记、经验沉淀 |
| `data/` | 数据文件、导出的结果 |
| `attachments/` | 较大的媒体或产物（可选，注意体积） |

## 推送流程（iSH 内）

```bash
cd /var/minis/workspace/minisProject
git add -A
git commit -m "描述变更"
git push origin main
```

## 说明

- 仓库为**私有**，仅供备份与版本管理。
- 推送依赖 `gh auth setup-git`（已在 iSH 配置好）。
