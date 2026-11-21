#!/usr/bin/env bash
set -euo pipefail

export TZ="Asia/Shanghai"

PROJECT_ROOT="${BACKTESTING_ROOT:?provide the execution workspace}"
cd "$PROJECT_ROOT"


CONDA_BIN="${CONDA_BIN:-$HOME/miniforge3/condabin/conda}"
CONDA_ENV="${CONDA_ENV:-backtesting}"
FUND_CODE="${TREND_PCF_FUND_CODE:-}"
CAPTURE_ALL_CURRENT_SSE="${TREND_PCF_ALL_CURRENT_SSE:-1}"
MAX_FUNDS="${TREND_PCF_MAX_FUNDS:-}"
TIMEOUT_SECONDS="${TREND_PCF_TIMEOUT_SECONDS:-90}"
OUTPUT_ROOT="${TREND_PCF_OUTPUT_ROOT:-}"
LOG_DIR="$PROJECT_ROOT/logs"
mkdir -p "$LOG_DIR"
RUN_TS="$(date +%Y%m%d_%H%M%S)"
LOG_FILE="$LOG_DIR/trend_pcf_daily_capture_${RUN_TS}.log"

exec > >(tee -a "$LOG_FILE") 2>&1

log() {
    local level="$1"; shift
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [$level] $*"
}

trap 'log ERROR "trend PCF daily capture failed, see log: '"$LOG_FILE"'"' ERR

log INFO "start trend PCF daily capture"
log INFO "project root: $PROJECT_ROOT"
log INFO "all current SSE mode: $CAPTURE_ALL_CURRENT_SSE"
if [[ -n "$FUND_CODE" ]]; then
    log INFO "fund code override: $FUND_CODE"
else
    log INFO "fund code source: current SSE list"
fi
if [[ -n "$MAX_FUNDS" ]]; then
    log INFO "max funds: $MAX_FUNDS"
fi
if [[ -n "$OUTPUT_ROOT" ]]; then
    log INFO "output root: $OUTPUT_ROOT"
fi
log INFO "log file: $LOG_FILE"

COMMAND=(
    "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.research.trend_following.inventory.trend_forward_pcf_vendor_source_ops_audit
    --timeout "$TIMEOUT_SECONDS"
    --write-mysql
)

if [[ -n "$FUND_CODE" ]]; then
    COMMAND+=(--fund-code "$FUND_CODE")
elif [[ "$CAPTURE_ALL_CURRENT_SSE" == "1" || "$CAPTURE_ALL_CURRENT_SSE" == "true" ]]; then
    COMMAND+=(--all-current-sse)
fi

if [[ -n "$MAX_FUNDS" ]]; then
    COMMAND+=(--max-funds "$MAX_FUNDS")
fi

if [[ -n "$OUTPUT_ROOT" ]]; then
    COMMAND+=(--output-root "$OUTPUT_ROOT")
fi

"${COMMAND[@]}"

log INFO "trend PCF daily capture completed"
