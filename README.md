<h1 align="center">
  <img src="docs/assets/tuibench-banner.svg" width="100%" alt="TUIBench">
</h1>

<p align="center">
  <a href="https://github.com/pippaye/tui-bench/releases/tag/v1.0.0"><img height="24" src="https://img.shields.io/github/v/release/pippaye/tui-bench?logo=github&amp;logoColor=white&amp;color=2563eb&amp;style=for-the-badge&amp;labelColor=1e293b" alt="Latest release"></a>
  <a href="#citation"><img height="24" src="https://img.shields.io/badge/ICSE-2027-0284c7?style=for-the-badge&amp;labelColor=1e293b" alt="ICSE 2027"></a>
  <a href="#repositories"><img height="24" src="https://img.shields.io/badge/Main%20Set-110%20instances-0f766e?style=for-the-badge&amp;labelColor=1e293b" alt="110 main instances"></a>
  <a href="data/"><img height="24" src="https://img.shields.io/badge/Ext%20Set-193%20instances-475569?style=for-the-badge&amp;labelColor=1e293b" alt="193 extension instances"></a>
  <a href="#quick-start"><img height="24" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&amp;logoColor=FFD43B&amp;style=for-the-badge&amp;labelColor=1e293b" alt="Python 3.10+"></a>
  <a href="LICENSE-CODE"><img height="24" src="https://img.shields.io/badge/Code%20License-MIT-d97706?style=for-the-badge&amp;labelColor=1e293b" alt="MIT code license"></a>
  <a href="#citation"><img height="24" src="https://img.shields.io/badge/Cite-BibTeX-6d28d9?style=for-the-badge&amp;labelColor=1e293b" alt="Cite TUIBench with BibTeX"></a>
</p>

**TUIBench** is a reproducible issue-resolution benchmark for real-world **Textual User Interface (TUI)** software, where output and control share a single byte stream rendered as a terminal cell grid.
It packages **110 validated instances** from **11 open-source TUI projects** (359 F2P tests, 383,304 P2P tests), plus **193 extension instances**, taxonomy labels, prebuilt container images, and two network-isolated evaluation harnesses.

Jump to [quick start](#quick-start), [evaluate your agent](#evaluate-your-agent), [leaderboard](#leaderboard), or [instance catalog](#instance-catalog).

## Quick start

Plug in an API key and run **either** `mini-SWE-agent` or `OpenHands` end-to-end (automatically unpacks the harness, pulls `ghcr.io/pippaye/tui-bench:<instance_id>` images on demand, runs inference, and verifies patches):

```bash
git clone https://github.com/pippaye/tui-bench.git
cd tui-bench

export OPENAI_API_KEY=sk-...
python3 run.py --harness miniswe   --model openai/gpt-4o --limit 1
python3 run.py --harness openhands --model openai/gpt-4o --limit 1
```

For custom OpenAI-compatible endpoints (e.g., DeepSeek, vLLM, LiteLLM proxy):

```bash
export LLM_API_KEY=sk-...
python3 run.py --harness miniswe --model deepseek/deepseek-chat \
  --api-base https://api.deepseek.com/v1 --api-key-env LLM_API_KEY --limit 5
```

*(Requires **Python 3**, **`zstd`**, **`uv`**, **`rich`**, and **Docker or Podman**. Add `--dry-run` to preview the resolved config and command without launching containers.)*

### Load the dataset in Python (no Docker or API key required)

```bash
python3 quickstart.py
```

```python
from tuibench import TUIBenchDataset

ds = TUIBenchDataset()  # or split="extension" for the 193 extra instances
print(ds.summary())

for inst in ds.iter_instances(repo="neovim/neovim", root_cause="Layout Projection Fault"):
    print(inst["instance_id"], len(inst["fail2pass"]), "F2P")
```

## Evaluate your agent

### 1. Validate a predictions file (no Docker required)

Accepts SWE-bench-style JSONL (`{"instance_id": "...", "model_patch": "..."}`; `"patch"` is also accepted) or a JSON dict:

```bash
python3 evaluate.py predictions.jsonl --dry-run
```

### 2. Run container verification (Docker or Podman)

Prebuilt instance images are hosted on **GHCR** under a single package with one tag per instance (`ghcr.io/pippaye/tui-bench:<instance_id>`), so images are pulled on demand rather than as a monolithic tarball:

```bash
# Score your agent's patches (pulls images from GHCR automatically)
python3 evaluate.py predictions.jsonl -w 1

# Or verify ground-truth golden patches
python3 evaluate.py --oracle -n 1 -w 1

# Use locally built/loaded images instead
python3 evaluate.py --oracle -n 1 -w 1 --image-prefix localhost/swe-tui-bench
```

*(Running full verification requires the `rich` Python package and Docker/Podman. See [`harnesses/README.md`](harnesses/README.md) to run the adapted `mini-SWE-agent` and `OpenHands` scaffolds, and [`docker/README.md`](docker/README.md) to inspect or rebuild images.)*

### Container images & external archives

| Resource | Location / Command | Notes |
| --- | --- | --- |
| Prebuilt container images (110 tags) | `ghcr.io/pippaye/tui-bench:<instance_id>` | Pulled on demand via Docker/Podman |
| Raw trajectories & logs (`experiments.tar.zst`) | `python3 quickstart.py --experiments` | 1.95 GiB, [Release v1.0.0](https://github.com/pippaye/tui-bench/releases/tag/v1.0.0), [`sha256`](data/experiments.tar.zst.sha256) |

## Leaderboard

Each of the 8 model–scaffold configurations ran three times independently on all 110 main-set instances (2,640 attempts total).
Scaffolds kept their native stopping limits (250 steps for `mini-SWE-agent`, 100 iterations for `OpenHands`) with a $5 per-task cost limit and strict network isolation.
Context reports last-call input tokens; cost is computed from token usage at 2026-11-05 official list prices. Full tables are in [`results/`](results/).

| Model | Scaffold | #Res. (runs) | Mean ± SD (%) | 95% CI | pass@3 | pass^3 | Calls | Context | Cached | Cost |
| --- | --- | :---: | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `MiMo-V2.6-Pro` | mini-SWE-agent | 43/44/43 | 39.4 ± 0.5 | [31.2, 47.9] | 48.2% | 31.8% | 106.6 | 162.6k | 96.4% | $0.24 |
| `DeepSeek-V4.1-Flash-1017` | mini-SWE-agent | 45/39/43 | 38.5 ± 2.8 | [30.3, 47.0] | 47.3% | 29.1% | 61.1 | 105.2k | 96.6% | $0.05 |
| `DeepSeek-V4.1-Flash-1017` | OpenHands | 39/38/40 | 35.5 ± 0.9 | [27.6, 43.6] | 44.5% | 24.5% | 76.2 | 126.0k | 91.0% | $0.06 |
| `GPT-5.6-Sol` | mini-SWE-agent | 38/34/42 | 34.5 ± 3.6 | [26.4, 43.3] | 39.1% | 30.0% | 17.6 | 46.9k | 88.7% | $0.85 |
| `Claude-Opus-4.8` | mini-SWE-agent | 37/35/36 | 32.7 ± 0.9 | [25.1, 40.6] | 40.0% | 21.8% | 45.0 | 69.4k | 93.3% | $1.86 |
| `GPT-5.6-Sol` | OpenHands | 34/33/36 | 31.2 ± 1.4 | [23.0, 39.4] | 36.4% | 23.6% | 41.1 | 99.3k | 96.0% | $2.80 |
| `Claude-Opus-4.8` | OpenHands | 31/37/28 | 29.1 ± 4.2 | [21.5, 37.0] | 36.4% | 20.0% | 45.9 | 91.3k | 88.3% | $2.44 |
| `MiMo-V2.6-Pro` | OpenHands | 22/23/22 | 20.3 ± 0.5 | [13.9, 27.0] | 29.1% | 11.8% | 75.5 | 175.2k | 87.8% | $0.21 |

## Repositories

Unlike CLIs (observed via streams and exit codes) or GUIs (exposed as widget trees), a TUI multiplexes text and control sequences in-band over a PTY.

[![Terminal-mediated TUI execution model](docs/assets/tui-model.png)](docs/assets/tui-model.png)

All 303 instances passing manual review meet the same criteria; the 193 extension instances are released separately (`data/extension.jsonl.zst`) because Neovim accounts for 157 of them.

| Repository | Language | Domain | Framework | Main | Ext | Avg F2P / P2P |
| --- | --- | --- | --- | ---: | ---: | ---: |
| [`esengine/DeepSeek-Reasonix`](https://github.com/esengine/DeepSeek-Reasonix) | TypeScript | LLM CLI Agent | Custom TypeScript TUI | 39 | 0 | 3.4 / 2,811.7 |
| [`neovim/neovim`](https://github.com/neovim/neovim) | C | Terminal Editor | Vim terminal UI | 23 | 157 | 1.1 / 7,629.6 |
| [`google-gemini/gemini-cli`](https://github.com/google-gemini/gemini-cli) | TypeScript | LLM CLI Agent | Ink | 14 | 27 | 7.9 / 3,857.1 |
| [`asheshgoplani/agent-deck`](https://github.com/asheshgoplani/agent-deck) | Go | Terminal Session Manager | Bubble Tea | 8 | 8 | 2.8 / 3,098.5 |
| [`dlvhdr/gh-dash`](https://github.com/dlvhdr/gh-dash) | Go | GitHub TUI Dashboard | Bubble Tea | 7 | 0 | 2.4 / 504.4 |
| [`idursun/jjui`](https://github.com/idursun/jjui) | Go | Terminal Productivity Tool | Bubble Tea | 6 | 1 | 2.0 / 405.8 |
| [`jesseduffield/lazygit`](https://github.com/jesseduffield/lazygit) | Go | Git TUI Client | gocui | 4 | 0 | 2.5 / 1,246.8 |
| [`openai/codex`](https://github.com/openai/codex) | Rust | LLM CLI Agent | Custom Rust TUI | 4 | 0 | 4.0 / 1,350.8 |
| [`zellij-org/zellij`](https://github.com/zellij-org/zellij) | Rust | Terminal Multiplexer | Custom Rust TUI | 3 | 0 | 2.7 / 672.3 |
| [`anomalyco/opencode`](https://github.com/anomalyco/opencode) | TypeScript | LLM CLI Agent | opentui | 1 | 0 | 3.0 / 832.0 |
| [`darrenburns/posting`](https://github.com/darrenburns/posting) | Python | TUI HTTP Client | Textual | 1 | 0 | 1.0 / 173.0 |
| **Total** | **5 languages** | | | **110** | **193** | |

## Instance catalog

Every main-set instance carries adjudicated **symptom** (4 domains / 15 leaves) and **root-cause** (4 domains / 10 leaves) labels defined in [`docs/CODEBOOK.md`](docs/CODEBOOK.md).
On the 80 held-out issues, two independent coders achieved Cohen's κ = 0.890 (symptom leaf) and 0.861 (root-cause leaf).

<details>
<summary>View all 110 main-set instances with issues, taxonomy labels and test counts</summary>

| Instance ID | Repository | Issue | Title | Symptom | Root Cause | F2P / P2P |
| --- | --- | --- | --- | --- | --- | ---: |
| `swe-tui-bench-anomalyco--opencode-11513` | `anomalyco/opencode` | [#11513](https://github.com/anomalyco/opencode/issues/11513) | session transcript is broken because of wrong usage of triple backtic... | Layout Error | Presentation Contract Fault | 3 / 832 |
| `swe-tui-bench-asheshgoplani--agent-deck-344` | `asheshgoplani/agent-deck` | [#344](https://github.com/asheshgoplani/agent-deck/issues/344) | Single-letter shortcuts (s, w, m, y) intercept text input in New Sess... | Input Failure | Event Action Fault | 1 / 2,162 |
| `swe-tui-bench-asheshgoplani--agent-deck-564` | `asheshgoplani/agent-deck` | [#564](https://github.com/asheshgoplani/agent-deck/issues/564) | Cant click escape in setup guide | Input Failure | Event Action Fault | 1 / 2,797 |
| `swe-tui-bench-asheshgoplani--agent-deck-579` | `asheshgoplani/agent-deck` | [#579](https://github.com/asheshgoplani/agent-deck/issues/579) | Preview pane doesn't clip terminal content — Neovim statusline render... | Screen Corruption | Escape Sequence Handling Fault | 3 / 3,056 |
| `swe-tui-bench-asheshgoplani--agent-deck-604` | `asheshgoplani/agent-deck` | [#604](https://github.com/asheshgoplani/agent-deck/issues/604) | Renaming session cursor always goes to last location | Cursor Misplacement | State Management Fault | 3 / 3,005 |
| `swe-tui-bench-asheshgoplani--agent-deck-607` | `asheshgoplani/agent-deck` | [#607](https://github.com/asheshgoplani/agent-deck/issues/607) | v1.5.1 regression: TUI row offset drift when scrolling (all terminals) | Navigation Failure | Screen Synchronization Fault | 4 / 3,014 |
| `swe-tui-bench-asheshgoplani--agent-deck-699` | `asheshgoplani/agent-deck` | [#699](https://github.com/asheshgoplani/agent-deck/issues/699) | Bug: Right pane preview overflows into the left pane | Screen Corruption | Escape Sequence Handling Fault | 2 / 3,502 |
| `swe-tui-bench-asheshgoplani--agent-deck-731` | `asheshgoplani/agent-deck` | [#731](https://github.com/asheshgoplani/agent-deck/issues/731) | iTerm2 XTVERSION response leaks into agent session as input (`TERM2 3... | Screen Corruption | Escape Sequence Handling Fault | 7 / 3,614 |
| `swe-tui-bench-asheshgoplani--agent-deck-741` | `asheshgoplani/agent-deck` | [#741](https://github.com/asheshgoplani/agent-deck/issues/741) | Bug: Query is reused in next conversation | Outdated Display | State Management Fault | 1 / 3,638 |
| `swe-tui-bench-darrenburns--posting-308` | `darrenburns/posting` | [#308](https://github.com/darrenburns/posting/issues/308) | Copying the Response Body with `y` leaves out the last character | Missing Content | Layout Projection Fault | 1 / 173 |
| `swe-tui-bench-dlvhdr--gh-dash-748` | `dlvhdr/gh-dash` | #748 | [BUG] `a` (assign) does nothing in Issues view (v4.22.0) | Input Failure | Event Action Fault | 2 / 338 |
| `swe-tui-bench-dlvhdr--gh-dash-751` | `dlvhdr/gh-dash` | [#751](https://github.com/dlvhdr/gh-dash/issues/751) | [BUG] Comment inputbox autocompletes labels with `enter/tab` | Input Failure | State Management Fault | 3 / 326 |
| `swe-tui-bench-dlvhdr--gh-dash-753` | `dlvhdr/gh-dash` | [#753](https://github.com/dlvhdr/gh-dash/issues/753) | [BUG] After viewing item in Notifications you can't switch to Issues... | Input Failure | Event Action Fault | 3 / 340 |
| `swe-tui-bench-dlvhdr--gh-dash-795` | `dlvhdr/gh-dash` | [#795](https://github.com/dlvhdr/gh-dash/issues/795) | [BUG] Panic - "strings: negative Repeat count" | Session Crash | Layout Projection Fault | 1 / 604 |
| `swe-tui-bench-dlvhdr--gh-dash-798` | `dlvhdr/gh-dash` | [#798](https://github.com/dlvhdr/gh-dash/issues/798) | Panic: "strings: negative Repeat count" when preview.open is false | Session Crash | Layout Projection Fault | 1 / 605 |
| `swe-tui-bench-dlvhdr--gh-dash-811` | `dlvhdr/gh-dash` | [#811](https://github.com/dlvhdr/gh-dash/issues/811) | [BUG] No longer can paste in inputbox | Input Failure | Event Action Fault | 2 / 662 |
| `swe-tui-bench-dlvhdr--gh-dash-812` | `dlvhdr/gh-dash` | [#812](https://github.com/dlvhdr/gh-dash/issues/812) | [BUG] crashed on navigating multiple windows | Session Crash | Event Action Fault | 5 / 656 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-249` | `esengine/DeepSeek-Reasonix` | [#249](https://github.com/esengine/DeepSeek-Reasonix/issues/249) | Input/toolbar duplicated when resize window | Duplicate Content | Escape Sequence Handling Fault | 1 / 2,254 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-312` | `esengine/DeepSeek-Reasonix` | [#312](https://github.com/esengine/DeepSeek-Reasonix/issues/312) | SessionPicker shows ¥ for USD wallets | Incorrect Displayed Value | State Management Fault | 2 / 2,421 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-330` | `esengine/DeepSeek-Reasonix` | [#330](https://github.com/esengine/DeepSeek-Reasonix/issues/330) | 选项文字在上下移动后会错乱 | Screen Corruption | Escape Sequence Handling Fault | 2 / 2,402 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-336` | `esengine/DeepSeek-Reasonix` | [#336](https://github.com/esengine/DeepSeek-Reasonix/issues/336) | Can't see plan when agent finishes planning | Missing Content | Presentation Contract Fault | 2 / 2,410 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-340` | `esengine/DeepSeek-Reasonix` | [#340](https://github.com/esengine/DeepSeek-Reasonix/issues/340) | Table not being shown as table | Layout Error | Layout Projection Fault | 1 / 2,412 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-346` | `esengine/DeepSeek-Reasonix` | [#346](https://github.com/esengine/DeepSeek-Reasonix/issues/346) | Option shifts when change to next option | Layout Error | Escape Sequence Handling Fault | 2 / 2,414 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-352` | `esengine/DeepSeek-Reasonix` | [#352](https://github.com/esengine/DeepSeek-Reasonix/issues/352) | submit_plan approval picker can leave a duplicated stale row while mo... | Duplicate Content | Screen Synchronization Fault | 3 / 2,416 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-364` | `esengine/DeepSeek-Reasonix` | [#364](https://github.com/esengine/DeepSeek-Reasonix/issues/364) | Cache and expense stat reset when exit | Incorrect Displayed Value | State Management Fault | 4 / 2,134 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-372` | `esengine/DeepSeek-Reasonix` | [#372](https://github.com/esengine/DeepSeek-Reasonix/issues/372) | Model badge on assistant card still shows flash after switching to pro | Incorrect Displayed Value | State Management Fault | 3 / 2,138 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-373` | `esengine/DeepSeek-Reasonix` | [#373](https://github.com/esengine/DeepSeek-Reasonix/issues/373) | Shift+Tab doesn't cycle edit mode on Windows PowerShell 7.1 | Input Failure | Keyboard Sequence Parsing Fault | 4 / 2,141 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-397` | `esengine/DeepSeek-Reasonix` | [#397](https://github.com/esengine/DeepSeek-Reasonix/issues/397) | Short pasted text should show as normal text | Incorrect Displayed Value | Presentation Contract Fault | 5 / 2,172 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-403` | `esengine/DeepSeek-Reasonix` | [#403](https://github.com/esengine/DeepSeek-Reasonix/issues/403) | incorrect model name showing in TUI | Incorrect Displayed Value | State Management Fault | 3 / 2,168 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-535` | `esengine/DeepSeek-Reasonix` | [#535](https://github.com/esengine/DeepSeek-Reasonix/issues/535) | Tool calling message keeps after caling ends | Outdated Display | State Management Fault | 2 / 2,394 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-554` | `esengine/DeepSeek-Reasonix` | [#554](https://github.com/esengine/DeepSeek-Reasonix/issues/554) | Audit subagent result-handling path on main thread for TUI jank | Performance Degradation | Screen Synchronization Fault | 9 / 2,474 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-557` | `esengine/DeepSeek-Reasonix` | [#557](https://github.com/esengine/DeepSeek-Reasonix/issues/557) | Inflight cards occasionally fail to auto-close — derive `running` fro... | Outdated Display | State Management Fault | 5 / 2,411 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-562` | `esengine/DeepSeek-Reasonix` | [#562](https://github.com/esengine/DeepSeek-Reasonix/issues/562) | StreamingCard re-tokenizes full reply text on every chunk — estimate... | Performance Degradation | State Management Fault | 5 / 2,455 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-641` | `esengine/DeepSeek-Reasonix` | [#641](https://github.com/esengine/DeepSeek-Reasonix/issues/641) | UI cannot correctly display planned completion progress | Outdated Display | State Management Fault | 6 / 2,563 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-653` | `esengine/DeepSeek-Reasonix` | [#653](https://github.com/esengine/DeepSeek-Reasonix/issues/653) | Flicker + scroll-position bounce when double-Esc aborts a multi-subag... | Redraw Flicker | Screen Synchronization Fault | 3 / 2,618 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-655` | `esengine/DeepSeek-Reasonix` | [#655](https://github.com/esengine/DeepSeek-Reasonix/issues/655) | User-message cards re-render pasted text as markdown — should be verb... | Layout Error | Presentation Contract Fault | 4 / 2,588 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-680` | `esengine/DeepSeek-Reasonix` | [#680](https://github.com/esengine/DeepSeek-Reasonix/issues/680) | 待执行指令过长时，会阻挡选项的显示 | Missing Content | Layout Projection Fault | 5 / 2,649 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-683` | `esengine/DeepSeek-Reasonix` | [#683](https://github.com/esengine/DeepSeek-Reasonix/issues/683) | ubuntu ghostty 下无法输入一些字符（比如 @ _ ） | Text Encoding Failure | Keyboard Sequence Parsing Fault | 3 / 2,654 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-700` | `esengine/DeepSeek-Reasonix` | [#700](https://github.com/esengine/DeepSeek-Reasonix/issues/700) | Error: Maximum update depth exceeded. | Session Crash | Layout Projection Fault | 5 / 2,684 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-723` | `esengine/DeepSeek-Reasonix` | [#723](https://github.com/esengine/DeepSeek-Reasonix/issues/723) | AI ​​reply text contains links that cannot be clicked when hovered over | Input Failure | Escape Sequence Handling Fault | 2 / 2,746 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-724` | `esengine/DeepSeek-Reasonix` | [#724](https://github.com/esengine/DeepSeek-Reasonix/issues/724) | TUI wallet balance shows only the CNY wallet when /user/balance retur... | Incorrect Displayed Value | State Management Fault | 5 / 2,748 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-728` | `esengine/DeepSeek-Reasonix` | [#728](https://github.com/esengine/DeepSeek-Reasonix/issues/728) | Input box only appears briefly before the cursor disappears completely | Cursor Misplacement | State Management Fault | 1 / 2,755 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-737` | `esengine/DeepSeek-Reasonix` | [#737](https://github.com/esengine/DeepSeek-Reasonix/issues/737) | /session切换会话后 新建会话无法自动保存 | Interaction Flow Disruption | State Management Fault | 5 / 2,766 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-749` | `esengine/DeepSeek-Reasonix` | [#749](https://github.com/esengine/DeepSeek-Reasonix/issues/749) | 含中文命名的文件夹无法通过@进入子目录的问题 | Input Failure | Unicode Text Handling Fault | 4 / 2,772 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1031` | `esengine/DeepSeek-Reasonix` | [#1031](https://github.com/esengine/DeepSeek-Reasonix/issues/1031) | Reasonix Node.js 进程崩溃 内存溢出 会话崩溃 | Session Crash | State Management Fault | 5 / 3,440 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1266` | `esengine/DeepSeek-Reasonix` | [#1266](https://github.com/esengine/DeepSeek-Reasonix/issues/1266) | linux终端滚轮浏览输出失效，目前只能使用方向键以及pgup/pgdn查看输出内容 | Navigation Failure | Terminal Adaptation Fault | 4 / 3,519 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1355` | `esengine/DeepSeek-Reasonix` | [#1355](https://github.com/esengine/DeepSeek-Reasonix/issues/1355) | Completed task plans from v0.38.0 persist indefinitely, regenerating... | Outdated Display | State Management Fault | 4 / 3,625 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1419` | `esengine/DeepSeek-Reasonix` | [#1419](https://github.com/esengine/DeepSeek-Reasonix/issues/1419) | cli 鼠标滚轮查看当前对话的历史消息异常灵敏；MaxListenersExceededWarning问题未修复；无法选中对话里的任何文本... | Navigation Failure | Event Action Fault | 2 / 3,421 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1441` | `esengine/DeepSeek-Reasonix` | [#1441](https://github.com/esengine/DeepSeek-Reasonix/issues/1441) | bug: submit_plan 的步骤状态在 UI 中不随 mark_step_complete 更新 | Outdated Display | State Management Fault | 1 / 3,579 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1479` | `esengine/DeepSeek-Reasonix` | [#1479](https://github.com/esengine/DeepSeek-Reasonix/issues/1479) | /cost 显示和底部状态栏的 cache 百分率不一致 | Incorrect Displayed Value | State Management Fault | 1 / 3,528 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1573` | `esengine/DeepSeek-Reasonix` | [#1573](https://github.com/esengine/DeepSeek-Reasonix/issues/1573) | pushInfo cards pile up — no way to replace a live hint in-place | Duplicate Content | State Management Fault | 1 / 3,576 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1597` | `esengine/DeepSeek-Reasonix` | [#1597](https://github.com/esengine/DeepSeek-Reasonix/issues/1597) | TUI输入延迟的问题 | Performance Degradation | Screen Synchronization Fault | 1 / 3,588 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1665` | `esengine/DeepSeek-Reasonix` | [#1665](https://github.com/esengine/DeepSeek-Reasonix/issues/1665) | fix(ui): prompt input styling optimization | Highlighting Error | Presentation Contract Fault | 9 / 3,588 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1714` | `esengine/DeepSeek-Reasonix` | [#1714](https://github.com/esengine/DeepSeek-Reasonix/issues/1714) | windows terminal 疯狂闪烁 | Redraw Flicker | Terminal Adaptation Fault | 4 / 3,682 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1728` | `esengine/DeepSeek-Reasonix` | [#1728](https://github.com/esengine/DeepSeek-Reasonix/issues/1728) | Pressing Del deletes in the wrong direction | Input Failure | Event Action Fault | 4 / 3,638 |
| `swe-tui-bench-esengine--DeepSeek-Reasonix-1758` | `esengine/DeepSeek-Reasonix` | [#1758](https://github.com/esengine/DeepSeek-Reasonix/issues/1758) | 0.49开始在windows11闪屏 | Redraw Flicker | Screen Synchronization Fault | 2 / 3,714 |
| `swe-tui-bench-google-gemini--gemini-cli-862` | `google-gemini/gemini-cli` | #862 | UI "shifted" after exiting "Modify edit with vim" | Layout Error | Screen Synchronization Fault | 2 / 1,556 |
| `swe-tui-bench-google-gemini--gemini-cli-3942` | `google-gemini/gemini-cli` | #3942 | Markdown display insert spurious whitespace | Layout Error | Layout Projection Fault | 4 / 983 |
| `swe-tui-bench-google-gemini--gemini-cli-5955` | `google-gemini/gemini-cli` | #5955 | WebSearchTool citation markers incorrectly positioned for multibyte text | Layout Error | Unicode Text Handling Fault | 1 / 2,022 |
| `swe-tui-bench-google-gemini--gemini-cli-7669` | `google-gemini/gemini-cli` | #7669 | Modify with external editor not working | Interaction Flow Disruption | Event Action Fault | 60 / 4,515 |
| `swe-tui-bench-google-gemini--gemini-cli-8648` | `google-gemini/gemini-cli` | #8648 | Ctrl-C doesn't always close Gemini CLI | Input Failure | Event Action Fault | 2 / 2,668 |
| `swe-tui-bench-google-gemini--gemini-cli-10258` | `google-gemini/gemini-cli` | [#10258](https://github.com/google-gemini/gemini-cli/issues/10258) | CLI Crashes on Windows with "Cannot resize a pty that has already exi... | Session Crash | Session Runtime Fault | 1 / 2,819 |
| `swe-tui-bench-google-gemini--gemini-cli-11915` | `google-gemini/gemini-cli` | [#11915](https://github.com/google-gemini/gemini-cli/issues/11915) | Change keybinding for debug drawer | Input Failure | Event Action Fault | 1 / 1,947 |
| `swe-tui-bench-google-gemini--gemini-cli-14426` | `google-gemini/gemini-cli` | #14426 | Graceful fallback for terminals that lack features Gemini CLI requires | Navigation Failure | Terminal Adaptation Fault | 17 / 5,755 |
| `swe-tui-bench-google-gemini--gemini-cli-16418` | `google-gemini/gemini-cli` | #16418 | Crash Report: Unicode Sequence Kills Gemini CLI | Session Crash | Unicode Text Handling Fault | 2 / 4,029 |
| `swe-tui-bench-google-gemini--gemini-cli-16430` | `google-gemini/gemini-cli` | #16430 | /chat resume does not update token count resulting in two bugs | Outdated Display | State Management Fault | 2 / 4,202 |
| `swe-tui-bench-google-gemini--gemini-cli-20444` | `google-gemini/gemini-cli` | #20444 | fix: terminal-based editors and interactive commands fail due to miss... | Interaction Flow Disruption | Session Runtime Fault | 1 / 5,439 |
| `swe-tui-bench-google-gemini--gemini-cli-22753` | `google-gemini/gemini-cli` | #22753 | bug: truncateString slices surrogate pairs causing invalid UTF-16 | Text Encoding Failure | Unicode Text Handling Fault | 3 / 5,752 |
| `swe-tui-bench-google-gemini--gemini-cli-23635` | `google-gemini/gemini-cli` | #23635 | Improve UX to work with SubagentEvents | Outdated Display | State Management Fault | 12 / 6,052 |
| `swe-tui-bench-google-gemini--gemini-cli-23929` | `google-gemini/gemini-cli` | #23929 | [Browser Agent] make sure the blue border & input blocker set correct... | Outdated Display | State Management Fault | 2 / 6,261 |
| `swe-tui-bench-idursun--jjui-377` | `idursun/jjui` | [#377](https://github.com/idursun/jjui/issues/377) | oplog view shows args section of `jj new` as op log entries | Layout Error | State Management Fault | 3 / 174 |
| `swe-tui-bench-idursun--jjui-430` | `idursun/jjui` | [#430](https://github.com/idursun/jjui/issues/430) | When I close the op log with a preview open it doesn't update | Outdated Display | State Management Fault | 1 / 232 |
| `swe-tui-bench-idursun--jjui-526` | `idursun/jjui` | [#526](https://github.com/idursun/jjui/issues/526) | Chinese description cannot be displayed normally | Text Encoding Failure | Presentation Contract Fault | 1 / 509 |
| `swe-tui-bench-idursun--jjui-570` | `idursun/jjui` | [#570](https://github.com/idursun/jjui/issues/570) | nil pointer derefence | Session Crash | State Management Fault | 1 / 494 |
| `swe-tui-bench-idursun--jjui-597` | `idursun/jjui` | [#597](https://github.com/idursun/jjui/issues/597) | No longer able to paste bookmark name while filtering in the bookmark... | Input Failure | Event Action Fault | 1 / 522 |
| `swe-tui-bench-idursun--jjui-604` | `idursun/jjui` | [#604](https://github.com/idursun/jjui/issues/604) | Lines indented with tabs are rendered unindented in diff view | Layout Error | Layout Projection Fault | 5 / 504 |
| `swe-tui-bench-jesseduffield--lazygit-3747` | `jesseduffield/lazygit` | [#3747](https://github.com/jesseduffield/lazygit/issues/3747) | Incorrect parsing of unicode escape codes | Text Encoding Failure | Unicode Text Handling Fault | 2 / 1,084 |
| `swe-tui-bench-jesseduffield--lazygit-3900` | `jesseduffield/lazygit` | [#3900](https://github.com/jesseduffield/lazygit/issues/3900) | View upstream during rebasing causing crash | Session Crash | Layout Projection Fault | 2 / 1,080 |
| `swe-tui-bench-jesseduffield--lazygit-4179` | `jesseduffield/lazygit` | [#4179](https://github.com/jesseduffield/lazygit/issues/4179) | Crash on deleting a branch in combination with filtering | Session Crash | State Management Fault | 2 / 1,151 |
| `swe-tui-bench-jesseduffield--lazygit-4734` | `jesseduffield/lazygit` | [#4734](https://github.com/jesseduffield/lazygit/issues/4734) | High 'idle' CPU usage caused by rendering spinner of background fetch | Performance Degradation | Screen Synchronization Fault | 4 / 1,672 |
| `swe-tui-bench-neovim--neovim-7164` | `neovim/neovim` | [#7164](https://github.com/neovim/neovim/issues/7164) | terminal buffer enters insert mode if clicked on from insert mode buffer | Interaction Flow Disruption | Event Action Fault | 1 / 7,275 |
| `swe-tui-bench-neovim--neovim-12099` | `neovim/neovim` | [#12099](https://github.com/neovim/neovim/issues/12099) | An extra line is displayed when using echo after an external command | Layout Error | State Management Fault | 1 / 7,238 |
| `swe-tui-bench-neovim--neovim-17810` | `neovim/neovim` | [#17810](https://github.com/neovim/neovim/issues/17810) | Wrong incsearch highlighting when calling nvim_buf_set_lines from tim... | Highlighting Error | Screen Synchronization Fault | 1 / 7,664 |
| `swe-tui-bench-neovim--neovim-25697` | `neovim/neovim` | [#25697](https://github.com/neovim/neovim/issues/25697) | inccommand: Window scrolls to top unexpectedly | Navigation Failure | Layout Projection Fault | 1 / 7,245 |
| `swe-tui-bench-neovim--neovim-26439` | `neovim/neovim` | [#26439](https://github.com/neovim/neovim/issues/26439) | inccommand breaks `:s` when the range is `'[,']`. | Interaction Flow Disruption | State Management Fault | 1 / 7,338 |
| `swe-tui-bench-neovim--neovim-26505` | `neovim/neovim` | [#26505](https://github.com/neovim/neovim/issues/26505) | crash when `cmdheight=0` and `:intro` is executed | Session Crash | Layout Projection Fault | 1 / 7,726 |
| `swe-tui-bench-neovim--neovim-26685` | `neovim/neovim` | [#26685](https://github.com/neovim/neovim/issues/26685) | Diagnostic signs do not respect `signcolumn=yes:N` setting when `N > 1` | Layout Error | Layout Projection Fault | 2 / 7,363 |
| `swe-tui-bench-neovim--neovim-27127` | `neovim/neovim` | [#27127](https://github.com/neovim/neovim/issues/27127) | Crash in sign column calculation | Session Crash | State Management Fault | 1 / 7,454 |
| `swe-tui-bench-neovim--neovim-27333` | `neovim/neovim` | [#27333](https://github.com/neovim/neovim/issues/27333) | Crash with `grid_put_linebuf: Assertion `0 <= row && row < grid->rows... | Session Crash | Layout Projection Fault | 1 / 7,503 |
| `swe-tui-bench-neovim--neovim-27368` | `neovim/neovim` | [#27368](https://github.com/neovim/neovim/issues/27368) | Virtual text shown on two lines after delete and undo | Duplicate Content | Screen Synchronization Fault | 1 / 7,515 |
| `swe-tui-bench-neovim--neovim-27709` | `neovim/neovim` | [#27709](https://github.com/neovim/neovim/issues/27709) | When using a custom statuscolumn, an increase in the number width doe... | Missing Content | Screen Synchronization Fault | 1 / 7,592 |
| `swe-tui-bench-neovim--neovim-27836` | `neovim/neovim` | [#27836](https://github.com/neovim/neovim/issues/27836) | ui_comp_raw_line: Assertion `attrs[i] >= 0' | Session Crash | Presentation Contract Fault | 1 / 7,633 |
| `swe-tui-bench-neovim--neovim-27887` | `neovim/neovim` | [#27887](https://github.com/neovim/neovim/issues/27887) | nvim_buf_set_extmark with virt_lines messes up the cursor when concea... | Cursor Misplacement | Layout Projection Fault | 1 / 7,649 |
| `swe-tui-bench-neovim--neovim-28290` | `neovim/neovim` | [#28290](https://github.com/neovim/neovim/issues/28290) | `decor_virt_lines` fails on scroll when there are virt_lines outside... | Session Crash | Layout Projection Fault | 1 / 7,722 |
| `swe-tui-bench-neovim--neovim-28454` | `neovim/neovim` | [#28454](https://github.com/neovim/neovim/issues/28454) | Floating window with `focusable = false` can become current after win... | Interaction Flow Disruption | Event Action Fault | 1 / 7,756 |
| `swe-tui-bench-neovim--neovim-28549` | `neovim/neovim` | [#28549](https://github.com/neovim/neovim/issues/28549) | Executing `:highlight clear` in headless process can lead to not prop... | Duplicate Content | State Management Fault | 1 / 7,772 |
| `swe-tui-bench-neovim--neovim-28667` | `neovim/neovim` | [#28667](https://github.com/neovim/neovim/issues/28667) | 0.10 colorscheme flickering | Redraw Flicker | Screen Synchronization Fault | 1 / 7,779 |
| `swe-tui-bench-neovim--neovim-29033` | `neovim/neovim` | [#29033](https://github.com/neovim/neovim/issues/29033) | Display distortion when setting window width to 1 in diff mode with s... | Screen Corruption | Layout Projection Fault | 1 / 7,809 |
| `swe-tui-bench-neovim--neovim-29403` | `neovim/neovim` | [#29403](https://github.com/neovim/neovim/issues/29403) | Vertical split line disappears in diff mode with relativenumber | Missing Content | Layout Projection Fault | 1 / 7,834 |
| `swe-tui-bench-neovim--neovim-29711` | `neovim/neovim` | [#29711](https://github.com/neovim/neovim/issues/29711) | Lines wrap into sign column | Layout Error | Screen Synchronization Fault | 1 / 7,886 |
| `swe-tui-bench-neovim--neovim-29751` | `neovim/neovim` | [#29751](https://github.com/neovim/neovim/issues/29751) | Virtual lines breaks `'scrollbind'` | Navigation Failure | Layout Projection Fault | 3 / 7,904 |
| `swe-tui-bench-neovim--neovim-30092` | `neovim/neovim` | [#30092](https://github.com/neovim/neovim/issues/30092) | hl_group missing when extmark has an url property | Missing Content | State Management Fault | 1 / 7,911 |
| `swe-tui-bench-neovim--neovim-30112` | `neovim/neovim` | [#30112](https://github.com/neovim/neovim/issues/30112) | Highlight groups for completion kinds | Highlighting Error | Presentation Contract Fault | 1 / 7,913 |
| `swe-tui-bench-openai--codex-5457` | `openai/codex` | #5457 | Long URLs/links break when wrapping | Layout Error | Layout Projection Fault | 1 / 929 |
| `swe-tui-bench-openai--codex-10088` | `openai/codex` | #10088 | Plan mode offer 4 bad options and no way to say to model my custom on... | Interaction Flow Disruption | Event Action Fault | 9 / 729 |
| `swe-tui-bench-openai--codex-19613` | `openai/codex` | #19613 | Bash mode history | Interaction Flow Disruption | State Management Fault | 4 / 1,871 |
| `swe-tui-bench-openai--codex-19632` | `openai/codex` | #19632 | Subagent hit sandbox, TUI wouldn't show me the command | Missing Content | State Management Fault | 2 / 1,874 |
| `swe-tui-bench-zellij-org--zellij-2380` | `zellij-org/zellij` | [#2380](https://github.com/zellij-org/zellij/issues/2380) | after enabling `mirror_session` highlight current pane doesn't work | Highlighting Error | Presentation Contract Fault | 4 / 635 |
| `swe-tui-bench-zellij-org--zellij-3208` | `zellij-org/zellij` | [#3208](https://github.com/zellij-org/zellij/issues/3208) | Zellij + Noice.nvim causes screen flickering. | Redraw Flicker | Screen Synchronization Fault | 2 / 692 |
| `swe-tui-bench-zellij-org--zellij-3471` | `zellij-org/zellij` | [#3471](https://github.com/zellij-org/zellij/issues/3471) | Slow navigation in command prompt | Performance Degradation | Screen Synchronization Fault | 2 / 690 |

</details>

## Repository layout

```text
.
├── run.py              # One-command runner for mini-SWE-agent & OpenHands + auto-eval
├── quickstart.py       # Decompress datasets & optionally download verified archives
├── evaluate.py         # Validate predictions (--dry-run), score patches, or replay --oracle
├── verify_dataset.py   # Containerized F2P/P2P verifier used by evaluate.py
├── tuibench/           # Lightweight Python loader (TUIBenchDataset)
├── data/               # Main (110) & extension (193) JSONL.zst, taxonomy labels, SHA-256 files
├── harnesses/          # Network-isolated mini-SWE-agent and OpenHands scaffolds
├── docker/             # Layered Dockerfiles and image build scripts
├── results/            # 2,640-attempt evaluation tables (leaderboard, taxonomy, repo breakdowns)
└── docs/               # Datasheet, taxonomy codebook, and figures
```

See [`docs/DATASHEET.md`](docs/DATASHEET.md) for collection details and known limitations.

## Citation

If you use TUIBench in your research, please cite our ICSE 2027 paper:

```bibtex
@inproceedings{ye2027tuibench,
  title     = {{TUIBench}: A Reproducible Benchmark for Textual User Interface Issue Resolution},
  author    = {Fulun Ye and Jiongchi Yu and Kai Huang and Xiao Peng and
                Haoran Wang and Zhaoxuan Li and Zhipeng Liu and Ziming Zhao},
  booktitle = {Proceedings of the 49th IEEE/ACM International Conference on Software Engineering (ICSE)},
  year      = {2027}
}
```

## License

Original dataset metadata, taxonomy annotations, codebooks, and documentation are licensed under the [TUIBench Dataset License](LICENSE) for research, academic, and educational use with attribution.
Original code, scripts, and harness adaptations are licensed under the [MIT License](LICENSE-CODE).
Third-party issues, patches, tests, and scaffold bases retain their upstream licenses; see [NOTICE](NOTICE).
