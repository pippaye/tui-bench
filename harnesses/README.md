# Evaluation Harnesses

TUIBench ships two network-isolated evaluation harnesses adapted from upstream SWE-bench runners:

- `mini-swe-agent.tar.zst`: Adapted from [SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) (250-step limit, rootless Podman network disconnection after warmup).
- `openhands.tar.zst`: Adapted from [OpenHands/benchmarks](https://github.com/OpenHands/benchmarks) (100-iteration limit, `slirp4netns` + `iptables` isolation via a loopback model relay).

Both apply a **$5 per-task cost limit** and block outbound internet access during agent execution.

## Recommended: use `run.py`

From the repository root, `run.py` automatically unpacks the harness, configures your API key from environment variables, injects the GHCR image tags (`ghcr.io/pippaye/tui-bench:<instance_id>`), runs inference, and calls `evaluate.py`:

```bash
export OPENAI_API_KEY=sk-...
python3 run.py --harness miniswe   --model openai/gpt-4o --limit 1
python3 run.py --harness openhands --model openai/gpt-4o --limit 1
```

## Manual usage

```bash
tar --zstd -xf mini-swe-agent.tar.zst -C mini-swe-agent --strip-components=1
tar --zstd -xf openhands.tar.zst      -C openhands      --strip-components=1
```

- **mini-SWE-agent**: `cd mini-swe-agent && uv run mini-extra swe-tui-bench -d <dataset.jsonl> -c swe_tui_bench -c configs/agent.yaml -c <model.yaml> -w 1 -o ./runs/out`
- **OpenHands**: `cd openhands && uv run multiswebench-infer <llm_config.json> --dataset <dataset.jsonl> --split train --workspace docker --container-runtime docker --base-image-template 'ghcr.io/pippaye/tui-bench:{instance_id_lower}' --output-dir ./eval_outputs --num-workers 1 --max-iterations 100`
