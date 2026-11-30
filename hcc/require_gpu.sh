# Sourced (not run) by hcc/smoke.sbatch, hcc/full_run.sbatch, hcc/poker_run.sbatch and hcc/smoke_configs.sbatch,
# after `ollama serve` is up on $OLLAMA_HOST and the model is pulled, before any Python starts.
#
# require_model_on_gpu <model>: loads the model with one empty /api/generate call, then stops the
# job (exit 1) unless `ollama ps` shows it "100% GPU". A CPU fallback or a partial offload (CUDA
# init failure, a VRAM estimate that misses, 14b on a busy card) runs about 10x slower and its
# temperature-0 replies come from a different compute path, and nothing in the run records or
# analysis would catch it: platform_info still names the P100.

require_model_on_gpu() {
    local model="$1"
    echo "Loading $model to check it runs fully on the GPU"
    # Same keep_alive as the harness (agent/ollama_client.py), so the model stays loaded for it.
    if ! curl -sf "http://$OLLAMA_HOST/api/generate" \
            -d "{\"model\": \"$model\", \"prompt\": \"\", \"keep_alive\": \"30m\"}" > /dev/null; then
        echo "ERROR: could not load $model on $OLLAMA_HOST (/api/generate failed)." >&2
        exit 1
    fi
    local table
    table=$(ollama ps)
    echo "$table"
    if ! echo "$table" | awk -v m="$model" '$1 == m' | grep -q "100% GPU"; then
        echo "ERROR: $model is not fully on the GPU (ollama ps above must say \"100% GPU\" for it)." \
             "Stopping before the run: a CPU or partial offload is ~10x slower and gives different" \
             "temperature-0 replies. Check ollama_serve.$SLURM_JOB_ID.log for the CUDA/offload lines." >&2
        exit 1
    fi
    echo "$model is 100% on the GPU"
}
