#!/usr/bin/env bash
# Run one replica-duck-training torchrun rank in an NGC PyTorch container.
# Usage: run_replica_rank.sh RANK WORKSPACE PORT TASK SEED [train args...]
set -euo pipefail

if [[ "$#" -lt 5 ]]; then
  echo "Usage: $0 RANK WORKSPACE PORT TASK SEED [train args...]" >&2
  exit 2
fi

RANK=$1
WORKSPACE=$2
PORT=$3
TASK=$4
SEED=$5
shift 5

[[ "$RANK" =~ ^[01]$ ]] || { echo "RANK must be 0 or 1" >&2; exit 2; }
[[ "$WORKSPACE" = /* ]] || { echo "WORKSPACE must be absolute" >&2; exit 2; }
[[ "$PORT" =~ ^[0-9]+$ ]] || { echo "PORT must be numeric" >&2; exit 2; }

IMAGE=${IMAGE:-nvcr.io/nvidia/pytorch:25.10-py3}
: "${ENV_FILE:?set the container environment file}"
: "${BENCH:?set the benchmark directory}"
: "${MASTER:?set the rank 0 interconnect address}"
PROJECT_HOST="$WORKSPACE/project/replica-duck-training"
PROJECT_CONTAINER=/work/project/replica-duck-training
NAME="replica-forward-${PORT}-rank${RANK}"

[[ -f "$ENV_FILE" ]] || { echo "missing env file: $ENV_FILE" >&2; exit 1; }
[[ -d "$BENCH/venv" ]] || { echo "missing benchmark venv: $BENCH/venv" >&2; exit 1; }
[[ -f "$PROJECT_HOST/scripts/spark_train.py" ]] || { echo "missing replica project: $PROJECT_HOST" >&2; exit 1; }

exec sudo -n docker run --rm --name "$NAME" \
  --gpus all --network host --ipc host \
  --device /dev/infiniband \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --pull never \
  --env-file "$ENV_FILE" \
  --env "PYTHONPATH=$PROJECT_CONTAINER/src" \
  --env "PYTHONPYCACHEPREFIX=/work/cache/pycache" \
  --workdir /work/project \
  --entrypoint /bench/venv/bin/python \
  -v "$BENCH:/bench:ro" \
  -v "$WORKSPACE:/work" \
  "$IMAGE" -m torch.distributed.run \
    --nnodes 2 --nproc-per-node 1 --node-rank "$RANK" \
    --master-addr "$MASTER" --master-port "$PORT" \
    "$PROJECT_CONTAINER/scripts/spark_train.py" "$TASK" \
    --agent.seed "$SEED" "$@"
