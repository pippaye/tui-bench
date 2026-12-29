# TUIBench Datasheet

## 1. Motivation

- **Purpose:** Evaluate and characterize automated issue resolution for real-world Textual User Interface (TUI) software, where output and control share a single byte stream rendered into a terminal cell grid.
- **Creators:** Fulun Ye, Jiongchi Yu, Kai Huang, Xiao Peng, Haoran Wang, Zhaoxuan Li, Zhipeng Liu, and Ziming Zhao (ICSE 2027 Research Track).
- **Contents:** 110 validated main instances (`data/datasets.jsonl.zst`), 193 extension instances (`data/extension.jsonl.zst`), final taxonomy labels (`data/taxonomy_labels.csv`), codebook (`docs/CODEBOOK.md`), container build recipes (`docker/`), network-isolated evaluation harnesses (`harnesses/`), and 2,640-attempt analysis tables (`results/`).

## 2. Composition

- **Unit of data:** One executable issue-resolution instance consisting of an issue-derived problem statement, `base_commit`, `fix_commit`, `golden_patch`, `test_patch`, hidden fail-to-pass (`fail2pass`) and pass-to-pass (`pass2pass`) tests, and adjudicated symptom/root-cause taxonomy labels.
- **Repositories:** 11 actively maintained, test-backed open-source TUI repositories spanning 5 languages (C, Go, Python, Rust, TypeScript) across editors, developer tools, terminal managers, and AI-agent TUIs.
- **Totals (main set):** 110 instances, 359 F2P tests, 383,304 P2P tests.
- **Release split:** All 303 instances passing final manual review meet the same criteria. The main set (110) is used in all taxonomy and evaluation analyses; the remaining 193 (157 from Neovim) are released separately as TUIBench-Ext to limit Neovim's dominance.

## 3. Collection & Validation Summary

- **Audit window:** 2023-05-25 to 2026-05-25 (3 years, UTC).
- **Pipeline:** Discovery of 89 candidate repositories, exhaustive enumeration of 30,762 merged PRs across the 11 yielding repositories, coarse regex filtering (20,113), GraphQL enrichment (20,113), syntactic filtering (1,526), LLM-assisted manually reviewed curation (723), issue linking and deduplication (695 pairs), Docker packaging and 3-round interleaved `B/F` validation (331 validated), and final manual review (303 retained: 110 main + 193 extension).
- **Oracle audit:** 79 of 110 main-set instances (71.8%) include at least one UI-level oracle; only 2 of the 359 F2P tests drive a PTY directly.
- **Selection-bias check:** Comparing symptom distributions of the 224 `no_stable_f2p` exclusions against the 110 benchmark instances shows no significant difference ($\chi^2 = 5.13$, df $= 3$, $p = 0.162$).

## 4. Taxonomy Annotation

- **Structure:** 4 symptom domains / 15 symptom leaves; 4 root-cause domains / 10 root-cause leaves (see [`docs/CODEBOOK.md`](CODEBOOK.md)).
- **Partition:** 30 development issues (codebook examples) and 80 held-out issues (used to measure agreement).
- **Inter-rater reliability (80 held-out issues):**
  - Symptom leaf: $\kappa = 0.890$ (95% CI $[0.818, 0.958]$)
  - Symptom domain: $\kappa = 0.947$ (95% CI $[0.878, 1.000]$)
  - Root-cause leaf: $\kappa = 0.861$ (95% CI $[0.769, 0.938]$)
  - Root-cause domain: $\kappa = 0.875$ (95% CI $[0.771, 0.959]$)

## 5. Known Limitations

- **Repository scope:** Drawn from maintained, test-backed open-source projects where reproducible hidden-test containers could be built; 78 of 89 pilot repositories yielded no validated instance.
- **Oracle level:** Most verifiers check UI models or rendered frames rather than live terminal emulators.
- **Repository skew:** DeepSeek-Reasonix (39), Neovim (23), and gemini-cli (14) contribute 69.1% of the main set; `results/` reports results without the two largest repositories and as per-repository macro-averages.
- **Upstream volatility:** Issue links, star counts (queried 2026-06-22 for `main`), and external provider pricing (2026-11-05) reflect point-in-time snapshots.

## 6. Licensing & Distribution

- **Code/scripts:** MIT License (`LICENSE-CODE`).
- **Dataset metadata & annotations:** TUIBench Dataset License (`LICENSE`).
- **Third-party patches/tests/issues:** Governed by upstream repository licenses (`NOTICE`).
- **Images & archives:** 110 prebuilt instance images on GHCR (`ghcr.io/pippaye/tui-bench:<instance_id>`); raw trajectories `experiments.tar.zst` (1.95 GiB) on GitHub Release `v1.0.0` with SHA-256 checksum in `data/`.
