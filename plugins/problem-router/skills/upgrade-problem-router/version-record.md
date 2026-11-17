# 版本記錄

版本記錄是 repo 的 `docs/agents/workflow.md` 標題下方的一行，記下這個 repo 的 `docs/agents/` 是照哪一版 problem-router 初始化或升級的：

```markdown
**初始化或升級 docs/agents/ 時的 problem-router 版本**：<version>
```

- **誰寫**：`problem-router:setup-problem-router` 初始化時寫入，`problem-router:upgrade-problem-router` 升級後改成新的版本
- **現在的版本**：這個 plugin 的 `.claude-plugin/plugin.json` 的 `version`。problem-router 的每支 skill 都在 plugin 的 `skills/<skill>/` 底下，所以路徑是 `<skill-dir>/../../.claude-plugin/plugin.json`。Claude Code 與 Codex 都把整個 plugin 複製進快取，兩邊都讀得到
- **沒有這一行**：代表這個 repo 是在有版本記錄之前設定的，當成比所有遷移項目都舊
