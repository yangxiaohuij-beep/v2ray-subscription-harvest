#!/bin/bash
# 源池恢复（一次性维护作业，2026-12-18 起可用）
#
# 背景：源池从 2804 缩到 1075（retired 16410），常规增量只证新链接，无法回补。
# 本脚本做一次「扩张式重建」：
#   1) 用扩展后的关键词表重新搜索仓库（20 组 × 3 页），把新仓库加进 rapo.txt
#   2) 重新收候选，并临时关闭退役过滤（--retired-days 0），让近 30 天退役的源有机会回归
#   3) 全量重证本轮所有未记录的链接（不设 --max-new 上限）
#   4) write → 重建 bundles → 导出 v2rayN → 附加源
#
# 用法：  ./recover_pool.sh [YYYYMMDD]     建议放在后台跑（耗时 1~2 小时）
set -uo pipefail

RUN="${HARVEST_RUN_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
PY="${HARVEST_PYTHON:-/usr/bin/python3}"
GH="${HARVEST_GH:-/opt/homebrew/bin/gh}"
STAMP="${1:-$(date +%Y%m%d)}"
LOG="$RUN/logs/recover-$STAMP.log"

cd "$RUN" || { echo "无法进入 $RUN"; exit 1; }
mkdir -p logs out
start=$(date +%s)

if [ -x "$GH" ]; then
  TOK="$("$GH" auth token 2>/dev/null || true)"
  [ -n "$TOK" ] && export GITHUB_TOKEN="$TOK"
fi

QUERIES=(
  "v2ray config" "v2ray subscription" "vless subscription" "free v2ray configs"
  "xray config collector" "v2ray-configs" "vmess subscription" "v2ray collector telegram"
  "free vpn configs vless" "sing-box subscription free" "hysteria2 subscription"
  "reality config free"
  "clash subscription free" "free proxy subscription" "trojan subscription"
  "shadowrocket subscription" "sing-box config free" "v2ray free nodes daily"
  "vless reality free config" "xray free config daily"
)
qargs=()
for q in "${QUERIES[@]}"; do qargs+=(--query "$q"); done

echo "=== 源池恢复开始 $(date '+%H:%M:%S')（${STAMP}）===" >>"$LOG"

"$PY" -u harvest_lite.py subs search "${qargs[@]}" --pages 3 --workers 40 --timeout 8 >>"$LOG" 2>&1
echo "--- search rc=$? $(date '+%H:%M:%S') ---" >>"$LOG"

"$PY" -u harvest_lite.py daily --skip-search --only-new --retired-days 0 \
  --workers 60 --timeout 6 --tcp-timeout 2 --max-stale-days 14 --no-guess --no-recurse >>"$LOG" 2>&1
rc_daily=$?
echo "--- collect+prove+write rc=$rc_daily $(date '+%H:%M:%S') ---" >>"$LOG"

if [ "$rc_daily" -eq 0 ]; then
  "$PY" -u rebuild_bundles.py --workers 40 --timeout 8 --attempts 3 --min-total 500 >>"$LOG" 2>&1
  echo "--- rebuild rc=$? $(date '+%H:%M:%S') ---" >>"$LOG"
  "$PY" -u make_v2rayn.py subs/bundles out >>"$LOG" 2>&1
  echo "--- export rc=$? $(date '+%H:%M:%S') ---" >>"$LOG"
else
  echo "⚠️ daily 失败，跳过 rebuild/export" >>"$LOG"
fi

"$PY" -u fetch_freev2rayu.py --stamp "$STAMP" >>"$LOG" 2>&1
echo "--- freev2rayu rc=$? $(date '+%H:%M:%S') ---" >>"$LOG"

echo "=== 源池恢复结束 $(date '+%H:%M:%S')，总耗时 $(( $(date +%s) - start ))s ===" >>"$LOG"
