# agent-skills

給 Claude Code 和 Codex 用的個人 skill marketplace。skill 依「會一起用」分組成 plugin，所以只要裝需要的那幾組。第三方 skill 只指向對方 repo 的某個 release 或 commit，不複製進來。

維護時要注意的事，例如改某支 skill 要一起改哪裡、上游變了要回頭看什麼，寫在 [manual](docs/manual/index.md)。

## 安裝

這個 repo 目前是私有的。兩個 agent 都透過 HTTPS 取得它，所以本機的 git 要先有 GitHub 的憑證，例如先跑 `gh auth login` 再跑 `gh auth setup-git`。

### Claude Code

```bash
# problem-router 依賴官方 marketplace 的 plugin，所以先加官方的
claude plugin marketplace add https://github.com/anthropics/claude-plugins-official.git
claude plugin marketplace add https://github.com/timsu92/agent-skills.git
claude plugin install problem-router@timsu92
claude plugin install doc-formats@timsu92
claude plugin install tools@timsu92
claude plugin install anatomy@timsu92
```

安裝 `problem-router` 時會一起裝好這個 marketplace 的 `doc-formats` 與 `pstack`，以及 `claude-plugins-official` 的 `superpowers` 和 `mattpocock-skills`。沒先加官方 marketplace 的話，安裝本身會成功，但 `problem-router` 會因為缺少依賴而載入失敗。

### Codex

```bash
codex plugin marketplace add https://github.com/timsu92/agent-skills.git
codex plugin add problem-router@timsu92
codex plugin add pstack@timsu92   # problem-router 需要它
codex plugin add doc-formats@timsu92   # problem-router 需要它
codex plugin add tools@timsu92
codex plugin add anatomy@timsu92
# Codex 不會載入放在 repo 根目錄的 SKILL.md，所以把 anatomy 連到 skill 目錄
mkdir -p ~/.agents/skills
ln -s ~/.codex/plugins/cache/timsu92/anatomy/local ~/.agents/skills/anatomy
```

Codex 會忽略 plugin 的依賴，所以上面另外裝了 `pstack` 與 `doc-formats`，而 `problem-router` 需要的另外兩個 plugin 要自己從 Codex 的官方 marketplace 裝：

```bash
codex plugin add superpowers@openai-curated-remote
codex plugin add mattpocock-skills@openai-curated-remote
```

Codex 直接讀這個 repo 給 Claude Code 用的 marketplace 和 plugin manifest，所以兩個 agent 共用同一份設定，沒有 Codex 專用的檔案。

`anatomy` 的 symlink 指向 Codex 的 plugin 快取。這個路徑不含版本號，marketplace 換了釘選的版本之後重新執行 `codex plugin add anatomy@timsu92`，內容會換新，symlink 不用重建。

這些行為的實測紀錄在 [docs/spikes/2026-11-16-codex-plugin-format.md](docs/spikes/2026-11-16-codex-plugin-format.md)、[docs/spikes/2026-11-17-codex-anatomy-symlink.md](docs/spikes/2026-11-17-codex-anatomy-symlink.md) 和 [docs/spikes/2026-11-17-single-source-manifests.md](docs/spikes/2026-11-17-single-source-manifests.md)。

## Plugin

| Plugin | Skill | 依賴 |
|---|---|---|
| `problem-router` | `problem-router`、`setup-problem-router`、`upgrade-problem-router`、`closing-a-ticket`、`linting-a-manual`，另有只在 Claude Code 能用的 agent `external-model` | `doc-formats`、`pstack`、`superpowers`、`mattpocock-skills` |
| `doc-formats` | `writing-obsidian-markdown`、`reading-obsidian-markdown`、`checking-drawio-diagrams`、`generating-pdf-documents` | 無 |
| `tools` | `tmux` | 無 (需要系統裝有 tmux) |
| `anatomy` | `anatomy` (第三方，來自 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy)，MIT，Codex 需要另外建 symlink) | 無 |
| `pstack` | 見[上游的 README](https://github.com/cursor/plugins/tree/main/pstack) (第三方，來自 cursor/plugins，作者 Lauren Tan，MIT) | 無 |

安裝後 skill 的名稱是 `<plugin>:<skill>`，例如 `problem-router:closing-a-ticket`，Claude Code 和 Codex 都一樣。

## 每週檢查

`check-third-party` workflow 每週一檢查第三方項目和依賴有沒有新版本，有就開 PR。它怎麼判斷、PR 裡寫了什麼，見 manual 的[發佈與驗證](docs/manual/index.md#發佈與驗證)和[依賴出新版時](docs/manual/dependencies.md#依賴出新版時)。

## 開發

```bash
python3 -m unittest discover -s tests   # 腳本的單元測試
python3 scripts/validate.py             # marketplace、manifest、skill、連結、依賴表
bash scripts/docker_test.sh             # 在全新的容器裡安裝全部 plugin
bash scripts/docker_test.sh --remote    # 同上，但從 GitHub 上目前的分支安裝
bash scripts/docker_test.sh --codex     # 在全新的容器裡把全部 plugin 裝進 Codex
```

- 每項資訊只記在一個地方：plugin 的名稱、版本、說明和依賴在 `plugins/<name>/.claude-plugin/plugin.json`，第三方項目釘在哪裡在 `.claude-plugin/marketplace.json`，測過的依賴版本在 `tested-dependencies.json`。marketplace 的 `description` 是例外，它要跟 manifest 一樣，`validate.py` 會檢查。Codex 專用的 marketplace 或 manifest 一出現，`validate.py` 就會失敗
- 改了 `plugins/<name>/` 底下的任何東西，就要調高 `plugins/<name>/.claude-plugin/plugin.json` 的 `version`，因為 Claude Code 只有在版本變了才會送出更新，CI 也會擋下忘記調版本的 PR
- skill 裡提到同組的其他 skill 時寫成 `<plugin>:<skill>`，提到自己的檔案時寫成 `<skill-dir>/<file>` (`SKILL.md` 所在的目錄)，不要寫絕對路徑
- 新增第三方項目時，在 `.claude-plugin/marketplace.json` 列出它的 `url`，只要 repo 裡的某個資料夾時 `source` 寫 `git-subdir` 並加上 `path`，再執行 `python3 scripts/check_third_party.py --track <name>`，它會寫好 `ref` 或 `sha` (怎麼選見 manual 的[發佈與驗證](docs/manual/index.md#發佈與驗證))。最後寫好 `docs/manual/<name>/index.md`
- problem-router 的變更需要已經設定過的 repo 配合時，同時改 `upgrade-problem-router` 的 `migrations.md` 與 `setup-problem-router`，讓舊的 repo 升得上來，新設定的 repo 直接是新的樣子。env_setup 改從這個 marketplace 安裝 (0.4.0) 之前，problem-router 還在密集修改，所有變更都併進第一個遷移項目，那一項的版本號跟著推進。從 0.4.1 起每次發版各寫一節，一節裡可以有好幾項，一起修的東西發同一個版本，用到的 repo 只要升級、測試一次。改了舊版本某一項的做法時，在新版本加一項讓已經升到舊版本的 repo 重查
- `scripts/install_test.sh` 會把 plugin 裝進目前使用者的 Claude Code 設定，所以只在 CI 或容器裡執行

## 授權

MIT，見 [LICENSE](LICENSE)。第三方項目維持各自的授權。
