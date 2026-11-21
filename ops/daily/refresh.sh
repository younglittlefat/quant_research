#!/usr/bin/env bash
set -euo pipefail

export TZ="Asia/Shanghai"

CUSTOM_DATE=""
# The production daily-signal handoff only needs the core ETF price/basic
# contract. Structural sources such as HSGT flow can lag at the provider and
# should be opt-in so they do not block ready artifact generation.
PROFILE="etf_core_live"
POOL_FILE="results/trend_etf_pool_2019_2021_optimized.csv"
SKIP_EXPORT=false
BANK_REFRESH=true
BANK_EXPORT=false
BANK_START_DATE=""
BANK_STOCK_LOOKBACK_DAYS="${BANK_STOCK_LOOKBACK_DAYS:-45}"
BANK_MACRO_RATE_START_DATE=""
BANK_MACRO_RATE_LOOKBACK_DAYS="${BANK_MACRO_RATE_LOOKBACK_DAYS:-90}"
BANK_MACRO_REGIME_START_M=""
BANK_MACRO_REGIME_LOOKBACK_MONTHS="${BANK_MACRO_REGIME_LOOKBACK_MONTHS:-24}"
BANK_EXPORT_START_DATE="${BANK_EXPORT_START_DATE:-19910404}"
STRATEGY_DATA_REFRESH=true
STRATEGY_DATA_REFRESH_FAIL_FAST="${STRATEGY_DATA_REFRESH_FAIL_FAST:-true}"
STRATEGY_DATA_REFRESH_CONFIG_PATH="${STRATEGY_DATA_REFRESH_CONFIG_PATH:-config/local/daily_signal_scheduler.yaml}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --date)
            CUSTOM_DATE="$2"
            shift 2
            ;;
        --profile)
            PROFILE="$2"
            shift 2
            ;;
        --pool-file)
            POOL_FILE="$2"
            shift 2
            ;;
        --skip-export)
            SKIP_EXPORT=true
            shift
            ;;
        --skip-bank-refresh)
            BANK_REFRESH=false
            shift
            ;;
        --skip-bank-export)
            BANK_EXPORT=false
            shift
            ;;
        --bank-start-date)
            BANK_START_DATE="$2"
            shift 2
            ;;
        --bank-stock-lookback-days)
            BANK_STOCK_LOOKBACK_DAYS="$2"
            shift 2
            ;;
        --bank-macro-rate-start-date)
            BANK_MACRO_RATE_START_DATE="$2"
            shift 2
            ;;
        --bank-macro-rate-lookback-days)
            BANK_MACRO_RATE_LOOKBACK_DAYS="$2"
            shift 2
            ;;
        --bank-macro-regime-start-m)
            BANK_MACRO_REGIME_START_M="$2"
            shift 2
            ;;
        --bank-macro-regime-lookback-months)
            BANK_MACRO_REGIME_LOOKBACK_MONTHS="$2"
            shift 2
            ;;
        --bank-export-start-date)
            BANK_EXPORT_START_DATE="$2"
            shift 2
            ;;
        --skip-strategy-data-refresh)
            STRATEGY_DATA_REFRESH=false
            shift
            ;;
        --strategy-data-refresh-fail-fast)
            STRATEGY_DATA_REFRESH_FAIL_FAST=true
            shift
            ;;
        --strategy-data-refresh-config-path)
            STRATEGY_DATA_REFRESH_CONFIG_PATH="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [--date YYYYMMDD] [--profile etf_core_live|etf_structural_live] [--pool-file PATH] [--skip-export]"
            echo ""
            echo "Description:"
            echo "  Refreshes Tushare -> MySQL. Legacy bulk CSV export has been removed."
            echo "  Clears HTTP(S)/ALL_PROXY and sets NO_PROXY for local/source API access."
            echo "  Bank options: --skip-bank-refresh --skip-bank-export (deprecated no-op)"
            echo "  Bank window options: --bank-start-date YYYYMMDD --bank-stock-lookback-days N"
            echo "  Bank macro options: --bank-macro-rate-start-date YYYYMMDD --bank-macro-rate-lookback-days N"
            echo "  Bank macro options: --bank-macro-regime-start-m YYYYMM --bank-macro-regime-lookback-months N"
            echo "  Bank export option: --bank-export-start-date YYYYMMDD (deprecated no-op)"
            echo "  Strategy data options: --skip-strategy-data-refresh --strategy-data-refresh-fail-fast (default true)"
            echo "  Strategy ready artifacts are published atomically after all enabled profiles pass."
            echo "  Strategy data config: --strategy-data-refresh-config-path PATH"
            exit 0
            ;;
        *)
            echo "未知参数: $1"
            exit 1
            ;;
    esac
done

TODAY=$(date +%Y%m%d)
if [[ -n "$CUSTOM_DATE" ]]; then
    if ! [[ "$CUSTOM_DATE" =~ ^[0-9]{8}$ ]]; then
        echo "错误: 日期格式必须为 YYYYMMDD"
        exit 1
    fi
    DATA_DATE="$CUSTOM_DATE"
else
    DATA_DATE=$(date +%Y%m%d)
fi
START_TWO_YEARS_AGO=$(date -d "$DATA_DATE -2 years" +%Y%m%d)
if [[ -z "$BANK_START_DATE" ]]; then
    BANK_START_DATE=$(date -d "$DATA_DATE -${BANK_STOCK_LOOKBACK_DAYS} days" +%Y%m%d)
fi
if [[ -z "$BANK_MACRO_RATE_START_DATE" ]]; then
    BANK_MACRO_RATE_START_DATE=$(date -d "$DATA_DATE -${BANK_MACRO_RATE_LOOKBACK_DAYS} days" +%Y%m%d)
fi
if [[ -z "$BANK_MACRO_REGIME_START_M" ]]; then
    BANK_MACRO_REGIME_START_M=$(date -d "$DATA_DATE -${BANK_MACRO_REGIME_LOOKBACK_MONTHS} months" +%Y%m)
fi
BANK_MACRO_REGIME_END_M=$(date -d "$DATA_DATE" +%Y%m)

for date_arg in "$BANK_START_DATE" "$BANK_MACRO_RATE_START_DATE"; do
    if ! [[ "$date_arg" =~ ^[0-9]{8}$ ]]; then
        echo "error: bank date arguments must be YYYYMMDD: $date_arg"
        exit 1
    fi
done
if ! [[ "$BANK_MACRO_REGIME_START_M" =~ ^[0-9]{6}$ ]]; then
    echo "error: --bank-macro-regime-start-m must be YYYYMM"
    exit 1
fi

CONDA_BIN="${CONDA_BIN:-$HOME/miniforge3/condabin/conda}"
CONDA_ENV="${CONDA_ENV:-backtesting}"
CONDA_PYTHON="${CONDA_PYTHON:-$HOME/miniforge3/envs/${CONDA_ENV}/bin/python}"
PROJECT_ROOT="${BACKTESTING_ROOT:?provide the execution workspace}"
LOG_DIR="$PROJECT_ROOT/logs"
mkdir -p "$LOG_DIR"
RUN_TS=$(date +%Y%m%d_%H%M%S)
LOG_FILE="$LOG_DIR/daily_tushare_refresh_${RUN_TS}.log"

exec > >(tee -a "$LOG_FILE") 2>&1

log() {
    local level="$1"; shift
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [$level] $*"
}

trap 'log ERROR "步骤失败，查看日志: $LOG_FILE"' ERR

PROXY_ENV_KEYS=(HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy)
NO_PROXY_VALUE="127.0.0.1,localhost,api.waditu.com,waditu.com"

proxy_env_summary() {
    local active=()
    local key
    for key in "${PROXY_ENV_KEYS[@]}"; do
        if [[ -n "${!key-}" ]]; then
            active+=("$key")
        fi
    done
    printf '%s' "${active[*]:-<none>}"
}

run_direct_step() {
    local desc="$1"; shift
    log INFO "开始: $desc"
    if env \
        -u HTTP_PROXY \
        -u HTTPS_PROXY \
        -u ALL_PROXY \
        -u http_proxy \
        -u https_proxy \
        -u all_proxy \
        NO_PROXY="$NO_PROXY_VALUE" \
        no_proxy="$NO_PROXY_VALUE" \
        "$@"; then
        log INFO "完成: $desc"
    else
        log ERROR "失败: $desc"
        return 1
    fi
}

run_optional_direct_step() {
    local desc="$1"; shift
    log INFO "开始: $desc"
    if env \
        -u HTTP_PROXY \
        -u HTTPS_PROXY \
        -u ALL_PROXY \
        -u http_proxy \
        -u https_proxy \
        -u all_proxy \
        NO_PROXY="$NO_PROXY_VALUE" \
        no_proxy="$NO_PROXY_VALUE" \
        "$@"; then
        log INFO "完成: $desc"
    else
        log WARN "optional step failed and will block ready publishing: $desc"
        return 1
    fi
}

run_nonblocking_direct_step() {
    local desc="$1"; shift
    log INFO "start non-blocking step: $desc"
    if env \
        -u HTTP_PROXY \
        -u HTTPS_PROXY \
        -u ALL_PROXY \
        -u http_proxy \
        -u https_proxy \
        -u all_proxy \
        NO_PROXY="$NO_PROXY_VALUE" \
        no_proxy="$NO_PROXY_VALUE" \
        "$@"; then
        log INFO "completed non-blocking step: $desc"
    else
        log WARN "non-blocking step failed after ready publication: $desc"
        return 0
    fi
}

read_trade_date_from_validation() {
    local validation_summary_path="$1"
    "$CONDA_PYTHON" - "$validation_summary_path" <<'PY'
import json
import sys
from pathlib import Path

payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
request = payload.get("request") or {}
trade_date = str(
    payload.get("expected_trade_end")
    or payload.get("expected_trade_date")
    or request.get("end_date")
    or ""
).strip()
if len(trade_date) != 8 or not trade_date.isdigit():
    raise SystemExit("invalid trade date in validation summary")
print(trade_date)
PY
}

write_ready_for_strategy() {
    local strategy_id="$1"
    local profile="$2"
    local validation_summary_path="$3"
    local global_mode="${4:-}"
    local ready_trade_date
    local ready_output
    local windows_consumer_data_dir=""

    ready_trade_date="$(read_trade_date_from_validation "$validation_summary_path")"
    local ready_args=(
        run -n "$CONDA_ENV" python -m scripts.ops.write_daily_signal_ready_artifact
        --trade-date
        "$ready_trade_date"
        --profile
        "$profile"
        --consumer-data-dir
        "$windows_consumer_data_dir"
        --export-root-dir
        "mysql:instrument_daily"
        --validation-summary-path
        "$validation_summary_path"
        --refresh-log-path
        "$LOG_FILE"
        --strategy-id
        "$strategy_id"
    )
    if [[ "$global_mode" == "--no-global" ]]; then
        ready_args+=(--no-global)
    fi
    log INFO "ready artifact trade_date for $strategy_id: $ready_trade_date"
    ready_output=$("$CONDA_BIN" "${ready_args[@]}")
    log INFO "ready artifact written for $strategy_id: $ready_output"
}

log INFO "启动每日 Tushare 抓数"
log INFO "项目目录: $PROJECT_ROOT"
log INFO "日志文件: $LOG_FILE"
log INFO "今日日期: $TODAY, 数据日期: $DATA_DATE, 两年前起始: $START_TWO_YEARS_AGO"
log INFO "刷新 profile: $PROFILE"
log INFO "代理环境变量检测: $(proxy_env_summary)"
log INFO "绕过代理 NO_PROXY: $NO_PROXY_VALUE"

log INFO "bank refresh enabled: $BANK_REFRESH"
log INFO "legacy bulk CSV export removed; BANK_EXPORT=$BANK_EXPORT is ignored"
log INFO "bank stock window: $BANK_START_DATE -> $DATA_DATE"
log INFO "bank macro rate window: $BANK_MACRO_RATE_START_DATE -> $DATA_DATE"
log INFO "bank macro regime window: $BANK_MACRO_REGIME_START_M -> $BANK_MACRO_REGIME_END_M"
log INFO "strategy data dependency refresh: enabled=$STRATEGY_DATA_REFRESH fail_fast=$STRATEGY_DATA_REFRESH_FAIL_FAST config=$STRATEGY_DATA_REFRESH_CONFIG_PATH"

cd "$PROJECT_ROOT"

run_direct_step "刷新${DATA_DATE} Tushare -> MySQL" \
    "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.data.refresh_etf_trend_tushare_to_mysql \
    --date "$DATA_DATE" \
    --profile "$PROFILE" \
    --pool-file "$POOL_FILE" \
    --disable-proxy

ETF_VALIDATION_SUMMARY_PATH=$(ls -1t "$PROJECT_ROOT"/results/daily_mysql_refresh/etf_trend_refresh_validation_*.json 2>/dev/null | head -n 1 || true)
if [[ -z "$ETF_VALIDATION_SUMMARY_PATH" ]]; then
    log ERROR "ETF validation summary not found; refusing to write trend ready artifact"
    exit 1
fi
log INFO "ETF validation summary captured; trend ready artifact publish is deferred until all dependencies pass"

if [[ "$BANK_REFRESH" == true ]]; then
    run_direct_step "Refresh bank stock Tushare -> MySQL" \
        "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.data.backfill_bank_strategy_tushare_to_mysql \
        --start-date "$BANK_START_DATE" \
        --end-date "$DATA_DATE" \
        --mode append \
        --include-moneyflow

    run_direct_step "Refresh bank macro rate Tushare -> MySQL" \
        "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.data.refresh_bank_macro_rate_tushare_to_mysql \
        --start-date "$BANK_MACRO_RATE_START_DATE" \
        --end-date "$DATA_DATE" \
        --mode append

    BANK_VALIDATION_SUMMARY_PATH=$(ls -1t "$PROJECT_ROOT"/results/bank_stock_data_ingestion/bank_stock_backfill_validation_*.json 2>/dev/null | head -n 1 || true)
    if [[ -z "$BANK_VALIDATION_SUMMARY_PATH" ]]; then
        log ERROR "bank validation summary not found; refusing to write bank ready artifact"
        exit 1
    fi
    log INFO "bank validation summary captured; bank ready artifact publish is deferred until all dependencies pass"
else
    log INFO "bank refresh skipped by --skip-bank-refresh"
fi

STRATEGY_DATA_REFRESH_PASSED=true
if [[ "$STRATEGY_DATA_REFRESH" == true ]]; then
    STRATEGY_DATA_REFRESH_CMD=(
        "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.ops.daily_signal_strategy_data_dependencies
        run
        --date "$DATA_DATE"
        --config-path "$STRATEGY_DATA_REFRESH_CONFIG_PATH"
        --refresh-log-path "$LOG_FILE"
        --atomic-ready
    )
    if [[ "$STRATEGY_DATA_REFRESH_FAIL_FAST" == true ]]; then
        run_direct_step "Refresh strategy-scoped daily signal data dependencies" \
            "${STRATEGY_DATA_REFRESH_CMD[@]}"
    else
        if ! run_optional_direct_step "Refresh strategy-scoped daily signal data dependencies" \
            "${STRATEGY_DATA_REFRESH_CMD[@]}"; then
            STRATEGY_DATA_REFRESH_PASSED=false
        fi
    fi
else
    log INFO "strategy data dependency refresh skipped"
fi

if [[ "$STRATEGY_DATA_REFRESH_PASSED" != true ]]; then
    log ERROR "strategy data dependency refresh did not pass; refusing to publish shared ready artifacts"
    exit 1
fi

log INFO "publishing shared daily signal ready artifacts after dependency refresh"
write_ready_for_strategy \
    "trend_current_default_family_mix" \
    "$PROFILE" \
    "$ETF_VALIDATION_SUMMARY_PATH"
if [[ "$BANK_REFRESH" == true ]]; then
    write_ready_for_strategy \
        "bank_income_v2_equal_weight" \
        "bank_income_v2_live" \
        "$BANK_VALIDATION_SUMMARY_PATH" \
        "--no-global"
fi

run_direct_step "Validate daily signal ready batch consistency" \
    "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.ops.check_daily_signal_ready_batch \
    --date "$DATA_DATE" \
    --config-path "$STRATEGY_DATA_REFRESH_CONFIG_PATH"

# The current live engines do not consume these monthly research tables.
# Keep their refresh outside the required trading-data and ready checks.
if [[ "$BANK_REFRESH" == true ]]; then
    run_nonblocking_direct_step "Refresh bank macro regime Tushare -> MySQL" \
        "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.data.refresh_bank_macro_regime_tushare_to_mysql \
        --start_m "$BANK_MACRO_REGIME_START_M" \
        --end_m "$BANK_MACRO_REGIME_END_M"
fi

if [[ "$SKIP_EXPORT" == true ]]; then
    log INFO "skip-export flag set; legacy exports are removed and ready artifacts are already written"
    exit 0
fi

log INFO "legacy ETF/bank CSV export skipped permanently; consumers should use provider/cache"

run_nonblocking_direct_step "send MySQL refresh Feishu summary" \
    "$CONDA_BIN" run -n "$CONDA_ENV" python -m scripts.data.send_mysql_refresh_feishu \
    --validation-summary-path "$ETF_VALIDATION_SUMMARY_PATH" \
    --refresh-log-path "$LOG_FILE"

log INFO "每日 Tushare 抓数完成"
