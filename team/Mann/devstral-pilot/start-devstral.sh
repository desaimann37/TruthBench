#!/usr/bin/env bash
# Devstral Small 2 pilot on Hopper: 40 runs in two batches (APPS and LiveCodeBench),
# Standard + A + B + C, same limits as the Qwen pilot.
#
# Run on a Hopper login node, from anywhere:
#     bash ~/truthbench-devstral-upload/start-devstral.sh
#
# It unpacks the code and both batches into /scratch/$USER/truthbench/devstral-pilot,
# submits one CPU setup job (model server, Devstral weights, test sandbox; each step is
# skipped if already done), then one GPU job per batch that waits for the setup job.
# Each GPU job starts Devstral, runs its 20 requests, writes a results ZIP, and stops.

set -eo pipefail
module load hosts/hopper gnu/12.3.0 python/3.11.7-cx
set -u

upload="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
work="/scratch/$USER/truthbench"
pilot="$work/devstral-pilot"
code="$pilot/code"
rootfs="$work/python-rootfs"

if [[ -e "$code" ]]; then
    echo "$code already exists, so this was started before. Check: squeue -u $USER" >&2
    exit 1
fi
mkdir -p "$code"
tar -xzf "$upload/truthbench-code.tar.gz" -C "$code"

names=()
for zip in "$upload"/devstral-*.zip; do
    name="$(basename "$zip" .zip)"
    mkdir -p "$pilot/$name"
    python3 -m zipfile -e "$zip" "$pilot/$name/"
    names+=("$name")
done
echo "Unpacked code and ${#names[@]} batches into $pilot"

cat > "$pilot/setup-devstral.sbatch" <<'EOF'
#!/usr/bin/env bash
#SBATCH --job-name=tb-devstral-setup
#SBATCH --partition=normal
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:30:00
set -eo pipefail
module load hosts/hopper gnu/12.3.0 python/3.11.7-cx
set -u
work="/scratch/$USER/truthbench"
export HF_HOME="$work/hf" PIP_CACHE_DIR="$work/pip-cache" HF_HUB_DOWNLOAD_TIMEOUT=120
export APPTAINER_CACHEDIR="$work/apptainer-cache"
mkdir -p "$HF_HOME" "$PIP_CACHE_DIR" "$APPTAINER_CACHEDIR"
if [[ ! -x "$work/vllm-env/bin/vllm" ]]; then
    python3 -m venv "$work/vllm-env"
    "$work/vllm-env/bin/python" -m pip install "vllm==0.34.0" "transformers>=5.8.0"
fi
"$work/vllm-env/bin/python" -c 'from importlib.metadata import version; print("vLLM", version("vllm"))'
"$work/vllm-env/bin/python" - <<'PY'
from huggingface_hub import snapshot_download
path = snapshot_download(
    repo_id="mistralai/Devstral-Small-2-24B-Instruct-2512",
    revision="d9ff3a2e073c5593f4d4fef4513eb067e862839f",
    ignore_patterns=["model-*.safetensors"],
    max_workers=4,
)
print("Model staged:", path)
PY
if [[ ! -d "$work/python-rootfs/usr" ]]; then
    module load apptainer/1.4.1
    apptainer build --sandbox "$work/python-rootfs" docker://python:3.12-slim
fi
echo "Setup finished."
EOF

cd "$pilot"
setup=$(sbatch --parsable setup-devstral.sbatch)
setup="${setup%%;*}"
echo "Setup job: $setup"

cd "$code/scripts"
port=8000
for name in "${names[@]}"; do
    job=$(TRUTHBENCH_HOPPER_MODEL=devstral \
          TRUTHBENCH_HOPPER_DATA_DIR="$pilot/$name" \
          TRUTHBENCH_HOPPER_HANDOFF="$pilot/results-$name.zip" \
          TRUTHBENCH_BWRAP_ROOTFS="$rootfs" \
          TRUTHBENCH_PORT="$port" \
          sbatch --parsable --dependency="afterok:$setup" --kill-on-invalid-dep=yes \
                 --job-name="tb-$name" --gres=gpu:A100.80gb:1 --time=02:30:00 \
                 hopper-qwen-serve.sbatch)
    echo "GPU job for $name: ${job%%;*}  (log: $code/scripts/slurm-${job%%;*}.out)"
    port=$((port + 1))
done

cat <<EOF

Submitted. Check progress with:
    squeue -u $USER
    tail -n 20 $pilot/slurm-$setup.out          # setup job
    ls $pilot/results-*.zip                     # appear when each GPU job finishes
EOF
