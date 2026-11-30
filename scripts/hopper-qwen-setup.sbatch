#!/usr/bin/env bash
#SBATCH --job-name=truthbench-qwen-setup
#SBATCH --partition=normal
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:30:00

set -eo pipefail
module load hosts/hopper gnu/12.3.0 python/3.11.7-cx
set -u

work_dir="/scratch/$USER/truthbench"
export HF_HOME="$work_dir/hf"
export PIP_CACHE_DIR="$work_dir/pip-cache"
export HF_HUB_DOWNLOAD_TIMEOUT=120
mkdir -p "$HF_HOME" "$PIP_CACHE_DIR"
python3 -m venv "$work_dir/vllm-env"
python="$work_dir/vllm-env/bin/python"
"$python" -m pip install "vllm==0.34.0" "transformers>=5.8.0"
"$python" -m pip check
"$python" -c 'from importlib.metadata import version; print("vLLM:", version("vllm"), "Transformers:", version("transformers"))'
"$python" - <<'PY'
from huggingface_hub import snapshot_download

path = snapshot_download(
    repo_id="Qwen/Qwen3.8-27B",
    revision="37561816e66b5b9153b1b64c10968c18c1e6f4a0",
    allow_patterns=["*.json", "*.safetensors", "*.jinja", "*.txt", "*.model"],
    max_workers=4,
)
print("Model staged:", path)
PY
