## Agent skills

### Issue tracker

Issues 放在 GitHub Issues (timsu92/agent-skills),使用 `gh` CLI。See `docs/agents/issue-tracker.md`.

### Triage labels

使用五個預設的 triage label,名稱與角色相同,另加 `spec`、`ticket` 兩個種類 label。See `docs/agents/triage-labels.md`.

### Domain docs

single-context (根目錄一份 `GLOSSARY.md` 加 `docs/adr/`)。See `docs/agents/domain.md`.

### Workflow

Repo-specific facts that override the `problem-router:problem-router` skill: test commands,
mainline branch, redaction list, file-naming, existing-document policy.
See `docs/agents/workflow.md`.

### Manual

Manual 放在 `docs/manual/`,依 plugin 切分,章節結構與連結規則見 `docs/agents/manual.md`。變更紀錄獨立寫在根目錄 `CHANGELOG.md`。
