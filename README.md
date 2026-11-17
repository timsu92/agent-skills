# agent-skills

給 Claude Code 和 Codex 用的個人 skill marketplace。skill 依「會一起用」分組成 plugin，所以只要裝需要的那幾組。第三方 skill 只指向對方 repo 的某個 release 或 commit，不複製進來。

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
codex plugin add anatomy@timsu92
# Codex 不會載入放在 repo 根目錄的 SKILL.md，所以把 anatomy 連到 skill 目錄
mkdir -p ~/.agents/skills
ln -s ~/.codex/plugins/cache/timsu92/anatomy/local ~/.agents/skills/anatomy
```

Codex 會忽略 plugin 的依賴，所以 `problem-router` 需要的兩個 plugin 要自己從 Codex 的官方 marketplace 裝：

```bash
codex plugin add superpowers@openai-curated-remote
codex plugin add mattpocock-skills@openai-curated-remote
```

Codex 直接讀這個 repo 給 Claude Code 用的 marketplace 和 plugin manifest，所以兩個 agent 共用同一份設定，沒有 Codex 專用的檔案。

`anatomy` 的 symlink 指向 Codex 的 plugin 快取。這個路徑不含版本號，marketplace 換了釘選的版本之後重新執行 `codex plugin add anatomy@timsu92`，內容會換新，symlink 不用重建。

這些行為的實測紀錄在 [docs/spikes/2026-11-16-codex-plugin-format.md](docs/spikes/2026-11-16-codex-plugin-format.md) 、[docs/spikes/2026-11-17-codex-anatomy-symlink.md](docs/spikes/2026-11-17-codex-anatomy-symlink.md) 和 [docs/spikes/2026-11-17-single-source-manifests.md](docs/spikes/2026-11-17-single-source-manifests.md)。

## Plugin

| Plugin | Skill | 依賴 |
|---|---|---|
| `problem-router` | `problem-router`、`setup-problem-router`、`closing-a-plan`、`linting-a-manual` | `superpowers`、`mattpocock-skills` |
| `doc-formats` | `writing-obsidian-markdown`、`checking-drawio-diagrams`、`generating-pdf-documents` | 無 |
| `anatomy` | `anatomy` (第三方，來自 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy)，MIT，Codex 需要另外建 symlink) | 無 |

安裝後 skill 的名稱是 `<plugin>:<skill>`，例如 `problem-router:closing-a-plan`，Claude Code 和 Codex 都一樣。

## 每週檢查

`check-third-party` workflow 每週一執行，做兩件事：

- **第三方項目**：marketplace 裡寫 `ref` (release 的 tag) 的項目追上游最新的正式 release，只在它比目前的 tag 新時才開 PR，不會退版，也不理 prerelease。寫 `sha` 的項目追上游的預設分支，有新 commit 就開 PR。PR 會更新 `ref` 或 `sha`，附上這段期間的 release notes、commit 清單和比較連結，PR 已經開著的話就更新那個 PR
- **依賴**：比對官方 marketplace 上 `superpowers`、`mattpocock-skills` 目前的 commit 和 `tested-dependencies.json` 記錄的。有任何更新就開 PR，列出我們哪些 skill 用到它的哪些 skill、那些 skill 這次有沒有修改或被移除，再附上 release notes 和 commit 清單。major 版本更新會在標題和說明裡特別警告，因為很可能有 breaking change。依賴沒有寫版本範圍，因為版本範圍只認 `<plugin>--v<version>` 格式的 git tag，而這兩個專案沒有發佈這種 tag，所以新版本會自動送到使用者的機器上，這個 PR 只能提醒你檢查，擋不住更新

GitHub Actions 本身用到的 action 由 Dependabot 每週檢查。Dependabot 看不懂 plugin marketplace，所以上面兩項由這個 workflow 自己做。

## 開發

```bash
python3 -m unittest discover -s tests   # 腳本的單元測試
python3 scripts/validate.py             # marketplace、manifest、skill、連結
bash scripts/docker_test.sh             # 在全新的容器裡安裝全部 plugin
bash scripts/docker_test.sh --remote    # 同上，但從 GitHub 上目前的分支安裝
bash scripts/docker_test.sh --codex     # 在全新的容器裡把全部 plugin 裝進 Codex
```

- 每項資訊只記在一個地方：plugin 的名稱、版本、說明和依賴在 `plugins/<name>/.claude-plugin/plugin.json`，第三方項目釘在哪裡在 `.claude-plugin/marketplace.json`，測過的依賴版本在 `tested-dependencies.json`。marketplace 的 `description` 是例外，它要跟 manifest 一樣，`validate.py` 會檢查。Codex 專用的 marketplace 或 manifest 一出現，`validate.py` 就會失敗
- 改了 `plugins/<name>/` 底下的任何東西，就要調高 `plugins/<name>/.claude-plugin/plugin.json` 的 `version`，因為 Claude Code 只有在版本變了才會送出更新，CI 也會擋下忘記調版本的 PR
- skill 裡提到同組的其他 skill 時寫成 `<plugin>:<skill>`，提到自己的檔案時寫成 `<skill-dir>/<file>` (`SKILL.md` 所在的目錄)，不要寫絕對路徑
- 新增第三方項目時，在 `.claude-plugin/marketplace.json` 列出它的 `url`，再執行 `python3 scripts/check_third_party.py --track <name>`。上游有正式 release 就寫成最新 release 的 `ref`，沒有就寫成預設分支最新 commit 的 `sha`，之後每週檢查只會在同一種方式裡更新。最後寫好 `docs/manual/<name>/index.md`
- `scripts/install_test.sh` 會把 plugin 裝進目前使用者的 Claude Code 設定，所以只在 CI 或容器裡執行

## 授權

MIT，見 [LICENSE](LICENSE)。第三方項目維持各自的授權。
