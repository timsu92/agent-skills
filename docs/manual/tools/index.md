# tools

## 用途

讓 agent 操作別的程式的技巧，目前只有一支：

- [`tmux`](tmux.md)：要用的程式只能互動操作時，例如 TUI、REPL、會跳選單問問題的安裝程式，或另一個 Claude Code session。要讓你看得到或自己打字時，也由它在你的 tmux 裡開 window

## 維護注意

- **調版本**：改了 `plugins/tools/` 底下任何檔案都要調高 `.claude-plugin/plugin.json` 的 `version`，規則見 [README 的開發](../../../README.md#開發)
- **測試**：`tests/tools/` 用真的程式跑，所以 CI 的 `validate.yml` 在跑單元測試之前先裝好 tmux 與 zsh。新增要靠外部程式的 skill 時，也在那一步裝上它
