#!/usr/bin/env bash
# Launch the forward-only BAM policy on the two DGX Spark nodes.
# Run on spark1. The project is synced to both nodes under WORKSPACE/project.
set -euo pipefail

TASK=${TASK:-Mjlab-Forward-Flat-MicroDuck-HD1910}
: "${WORKSPACE:?set the absolute shared workspace path}"
PORT=${PORT:-29701}
NUM_ENVS=${NUM_ENVS:-2048}
MAX_ITERS=${MAX_ITERS:-3000}
SAVE_INTERVAL=${SAVE_INTERVAL:-250}
RUN_NAME=${RUN_NAME:-forward_v1}
RESUME_RUN=${RESUME_RUN:-}
RESUME_CKPT=${RESUME_CKPT:-model_1750.pt}
SEED0=${SEED0:-42}
SEED1=${SEED1:-43}
: "${NODE2:?set the worker SSH target}"
: "${MASTER:?set the rank 0 interconnect address}"
: "${BENCH:?set the benchmark directory}"
: "${ENV_FILE:?set the container environment file}"
IMAGE=${IMAGE:-nvcr.io/nvidia/pytorch:25.10-py3}
PROJECT_SRC=${PROJECT_SRC:-$(cd "$(dirname "$0")/../.." && pwd)}
REMOTE_PROJECT="$WORKSPACE/project/replica-duck-training"
export IMAGE BENCH ENV_FILE MASTER
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=8)

[[ "$WORKSPACE" = /* ]] || { echo "WORKSPACE must be absolute" >&2; exit 2; }
[[ -f "$ENV_FILE" ]] || { echo "missing env file: $ENV_FILE" >&2; exit 1; }
[[ -d "$BENCH/venv" ]] || { echo "missing benchmark venv: $BENCH/venv" >&2; exit 1; }
[[ -f "$PROJECT_SRC/scripts/spark_train.py" ]] || { echo "wrong PROJECT_SRC: $PROJECT_SRC" >&2; exit 1; }

if [[ "${ALLOW_ANY_HOST:-0}" != "1" ]]; then
  [[ "$(hostname -s)" == "${RANK0_HOST:?set the rank 0 short hostname}" ]] || { echo "run this on the rank 0 host" >&2; exit 1; }
fi

ssh "${SSH_OPTS[@]}" "$NODE2" true
mkdir -p "$WORKSPACE/runs" "$WORKSPACE/cache"
ssh "${SSH_OPTS[@]}" "$NODE2" "mkdir -p '$WORKSPACE/runs' '$WORKSPACE/cache' '$REMOTE_PROJECT'"

EXCLUDES=(--exclude=.git --exclude=logs --exclude=dist --exclude=.venv --exclude=__pycache__ --exclude=.pytest_cache --exclude="*.pt" --exclude="*.onnx")
if [[ "$(readlink -f "$PROJECT_SRC")" != "$(readlink -f "$REMOTE_PROJECT")" ]]; then
  rsync -a --delete "${EXCLUDES[@]}" "$PROJECT_SRC/" "$REMOTE_PROJECT/"
fi
rsync -a --delete -e "ssh ${SSH_OPTS[*]}" "${EXCLUDES[@]}" "$PROJECT_SRC/" "$NODE2:$REMOTE_PROJECT/"

RESUME_ARGS=""
if [[ -n "$RESUME_RUN" ]]; then
  RESUME_ARGS="--agent.resume True --agent.load-run $RESUME_RUN --agent.load-checkpoint $RESUME_CKPT"
fi

COMMON="--env.scene.num-envs $NUM_ENVS --agent.max-iterations $MAX_ITERS --agent.save-interval $SAVE_INTERVAL --agent.logger tensorboard --agent.run-name $RUN_NAME $RESUME_ARGS"

cleanup() {
  ssh "${SSH_OPTS[@]}" "$NODE2" "sudo -n docker stop replica-forward-$PORT-rank1 >/dev/null 2>&1 || true" || true
}
trap cleanup EXIT

echo "==> rank1 spark2 (port $PORT)"
ssh "${SSH_OPTS[@]}" "$NODE2" "nohup env MASTER='$MASTER' IMAGE='$IMAGE' BENCH='$BENCH' ENV_FILE='$ENV_FILE' bash '$REMOTE_PROJECT/scripts/spark/run_replica_rank.sh' 1 '$WORKSPACE' '$PORT' '$TASK' '$SEED1' $COMMON > '$WORKSPACE/rank1.log' 2>&1 & echo started"
sleep 5

echo "==> rank0 spark1 (port $PORT)"
set +e
bash "$PROJECT_SRC/scripts/spark/run_replica_rank.sh" 0 "$WORKSPACE" "$PORT" "$TASK" "$SEED0" $COMMON 2>&1 | tee "$WORKSPACE/rank0.log"
RC=${PIPESTATUS[0]}
set -e

sleep 2
echo "==> rank1 log tail"
ssh "${SSH_OPTS[@]}" "$NODE2" "tail -30 '$WORKSPACE/rank1.log'" || true
exit "$RC"
