# Evaluation Harnesses

TUIBench ships two network-isolated evaluation harnesses adapted from upstream SWE-bench runners:

- `mini-swe-agent.tar.zst`: Adapted from [SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent) (250-step limit, rootless Podman network disconnection after warmup).
- `openhands.tar.zst`: Adapted from [OpenHands/benchmarks](https://github.com/OpenHands/benchmarks) (100-iteration limit, `slirp4netns` + `iptables` isolation via a loopback model relay).

Both apply a **$5 per-task cost limit** and block outbound internet access during agent execution.

## Unpack

```bash
tar --zstd -xf mini-swe-agent.tar.zst
tar --zstd -xf openhands.tar.zst
```

## Run mini-SWE-agent

Configure your model API keys/endpoints in environment variables, then run:

```bash
cd mini-swe-agent
DATASET=../../data/datasets.jsonl \
MODEL=gpt-5.6-sol \
WORKER=1 \
OUTPUT=./runs/gpt-5.6-sol \
bash run.sh
```

## Run OpenHands

```bash
cd openhands
uv run multi-swebench-infer path/to/llm_config.json \
  --dataset ../../data/datasets.jsonl \
  --split train \
  --workspace docker \
  --container-runtime docker \
  --base-image-prefix localhost/swe-tui-bench \
  --output-dir ./eval_outputs/tuibench \
  --num-workers 1 \
  --max-iterations 100
```

Once inference finishes, score the generated predictions with `python3 ../evaluate.py <predictions.jsonl>`.
