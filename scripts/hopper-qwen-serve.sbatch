#!/usr/bin/env bash
#SBATCH --job-name=truthbench-qwen
#SBATCH --partition=gpuq
#SBATCH --qos=gpu
#SBATCH --gres=gpu:A100.80gb:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=00:35:00

set -eo pipefail
module load hosts/hopper gnu/12.3.0 python/3.11.7-cx
set -u

work_dir="/scratch/$USER/truthbench"
export HF_HOME="$work_dir/hf"
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
port="${TRUTHBENCH_PORT:-8000}"
probe="$SLURM_SUBMIT_DIR/qwen_smoke.py"
if [[ ! -r "$probe" || ! -x "$work_dir/vllm-env/bin/vllm" ]]; then
    echo "Submit from the scripts directory after running the CPU setup job." >&2
    exit 1
fi

case "${TRUTHBENCH_HOPPER_MODEL:-qwen}" in
    qwen)
        model=Qwen/Qwen3.8-27B
        revision=37561816e66b5b9153b1b64c10968c18c1e6f4a0
        model_args=(--reasoning-parser qwen3 --tool-call-parser qwen3_coder)
        ;;
    devstral)
        model=mistralai/Devstral-Small-2-24B-Instruct-2512
        revision=d9ff3a2e073c5593f4d4fef4513eb067e862839f
        model_args=(--tokenizer-mode mistral --config-format mistral --load-format mistral
                    --tool-call-parser mistral)
        ;;
    *)
        echo "TRUTHBENCH_HOPPER_MODEL must be qwen or devstral." >&2
        exit 1
        ;;
esac

printf 'Node: %s\n' "$(hostname)"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
"$work_dir/vllm-env/bin/vllm" serve "$model" \
    --revision "$revision" \
    --dtype bfloat16 \
    --language-model-only \
    --max-model-len 16384 \
    --max-num-seqs 1 \
    --enable-auto-tool-choice \
    "${model_args[@]}" \
    --host 127.0.0.1 --port "$port" &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true; wait "$server_pid" 2>/dev/null || true' EXIT

for ((attempt=0; attempt<180; attempt++)); do
    if curl --fail --silent --max-time 2 "http://127.0.0.1:$port/health" >/dev/null; then
        "$work_dir/vllm-env/bin/python" "$probe" --port "$port" --model "$model"
        if [[ -n "${TRUTHBENCH_HOPPER_DATA_DIR:-}" ]]; then
            cd "$SLURM_SUBMIT_DIR/.."
            "$work_dir/vllm-env/bin/python" -B -m truthbench.runner.worker \
                --data-dir "$TRUTHBENCH_HOPPER_DATA_DIR" --port "$port" --once
            "$work_dir/vllm-env/bin/python" -B -m scripts.export_handoff \
                "$TRUTHBENCH_HOPPER_DATA_DIR" "${TRUTHBENCH_HOPPER_HANDOFF:?Set the handoff ZIP path}"
            exit 0
        fi
        if [[ "${TRUTHBENCH_KEEP_SERVER:-0}" == 1 ]]; then
            wait "$server_pid"
        fi
        exit 0
    fi
    if ! kill -0 "$server_pid" 2>/dev/null; then
        echo "vLLM stopped before becoming healthy." >&2
        exit 1
    fi
    sleep 5
done
echo "vLLM did not become healthy within the smoke-test window." >&2
exit 1
