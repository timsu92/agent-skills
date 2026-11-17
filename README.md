# agent-skills

給 Claude Code 和 Codex 用的個人 skill marketplace。skill 依「會一起用」分組成 plugin，所以只要裝需要的那幾組。第三方 skill 只指向對方 repo 的某個 commit，不複製進來。

各 plugin 的用途、依賴和升級注意寫在 [manual](docs/manual/index.md)。

## 安裝

這個 repo 目前是私有的。兩個 agent 都透過 HTTPS 取得它，所以本機的 git 要先有 GitHub 的憑證，例如先跑 `gh auth login` 再跑 `gh auth setup-git`。

### Claude Code

```bash
# problem-router 依賴官方 marketplace 的 plugin，所以先加官方的
claude plugin marketplace add https://github.com/anthropics/claude-plugins-official.git
claude plugin marketplace add https://github.com/timsu92/agent-skills.git
claude plugin install problem-router@timsu92
claude plugin install doc-formats@timsu92
claude plugin install anatomy@timsu92
```

安裝 `problem-router` 時會一起從 `claude-plugins-official` 裝好 `superpowers` 和 `mattpocock-skills`。沒先加官方 marketplace 的話，安裝本身會成功，但 `problem-router` 會因為缺少依賴而載入失敗。

### Codex

```bash
codex plugin marketplace add https://github.com/timsu92/agent-skills.git
codex plugin add problem-router@timsu92
codex plugin add doc-formats@timsu92
```

Codex 會忽略 plugin 的依賴，所以 `problem-router` 需要的兩個 plugin 要自己從 Codex 的官方 marketplace 裝：

```bash
codex plugin add superpowers@openai-curated-remote
codex plugin add mattpocock-skills@openai-curated-remote
```

`anatomy` 沒有列給 Codex，因為 Codex 能從 marketplace 安裝它，卻不會載入放在 repo 根目錄的 `SKILL.md`。請直接 clone 到 skill 目錄：

```bash
git clone https://github.com/wheresryan22/anatomy.git ~/.agents/skills/anatomy
```

這些行為的實測紀錄在 [docs/spikes/2026-11-16-codex-plugin-format.md](docs/spikes/2026-11-16-codex-plugin-format.md)。

## Plugin

| Plugin | Skill | 依賴 |
|---|---|---|
| `problem-router` | `problem-router`、`setup-problem-router`、`closing-a-plan`、`linting-a-manual` | `superpowers`、`mattpocock-skills` |
| `doc-formats` | `writing-obsidian-markdown`、`checking-drawio-diagrams`、`generating-pdf-documents` | 無 |
| `anatomy` | `anatomy` (第三方，來自 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy)，MIT) | 無 |

安裝後 skill 的名稱是 `<plugin>:<skill>`，例如 `problem-router:closing-a-plan`，Claude Code 和 Codex 都一樣。

## 每週檢查

`check-third-party` workflow 每週一執行，做兩件事：

- **第三方項目**：比對釘選的 commit 和上游預設分支。上游有新 commit 時開 PR 更新釘選，附上 commit 清單和比較連結，PR 已經開著的話就更新那個 PR。釘選的 commit 記在各項目的 manual 頁，例如 [anatomy](docs/manual/anatomy/index.md#升級注意)
- **依賴的 major 版本**：比對 `superpowers`、`mattpocock-skills` 目前的版本和 `tested-dependencies.json`，出現新的 major 版本時開 PR 提醒。依賴沒有寫版本範圍，因為版本範圍只認 `<plugin>--v<version>` 格式的 git tag，而這兩個專案沒有發佈這種 tag

## 開發

```bash
python3 -m unittest discover -s tests   # 腳本的單元測試
python3 scripts/validate.py             # manifest、skill、連結、第三方釘選
bash scripts/docker_test.sh             # 在全新的容器裡安裝全部 plugin
bash scripts/docker_test.sh --remote    # 同上，但從 GitHub 上目前的分支安裝
```

- 改了 `plugins/<name>/` 底下的任何東西，就要把 `plugins/<name>/plugin.json` 和 `plugins/<name>/.claude-plugin/plugin.json` 的 `version` 一起調高，因為 Claude Code 只有在版本變了才會送出更新，CI 也會擋下忘記調版本的 PR
- skill 裡提到同組的其他 skill 時寫成 `<plugin>:<skill>`，提到自己的檔案時寫成 `<skill-dir>/<file>` (`SKILL.md` 所在的目錄)，不要寫絕對路徑
- `scripts/install_test.sh` 會把 plugin 裝進目前使用者的 Claude Code 設定，所以只在 CI 或容器裡執行

## 授權

MIT，見 [LICENSE](LICENSE)。第三方項目維持各自的授權。
