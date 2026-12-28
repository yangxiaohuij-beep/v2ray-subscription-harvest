# 变更记录

本文件记录项目所有值得写下来的变更。版本号从首次公开发布（2026-11-01）起算 v1.0，
此前的迭代按事实倒序记录为 v0.x。

## v1.5 — 2026-12-28

**治 collect 过长 + 日跑后台化（连续两天 3600s 超时后的整改）**

- 事故：12-27、12-28 连续两天 `Script timed out after 3600s`。今天 collect 花了整整 60 分钟
  （07:02→08:02，1505 仓库），prove 只证了 9 条，rebuild/导出/附加源全没跑到，`out/` 无当日文件。
- 根因：约 126 个仓库没有 README 缓存，每个都要试 7 种文件名 ×5 个镜像候选（单仓库可拖到数分钟）。
- ① 新增 **README 负缓存**（`NOREADME_DAYS=7`，`.cache/noreadme/<repo>.txt`）：抓不到 README 的仓库 7 天内直接跳过，
  单次抓取超时由 25s 降到 12s。新增 `tests/test_readme_negcache.py`（8 项断言）。
- ② 07:00 的 cron wrapper 改为**后台启动 + 有界等待（默认 2700s）**：`nohup` 拉起 `run_daily.sh` 脱离进程组，
  等到就原样打印摘要、等不到就报告「仍在后台」并给出日志路径——调度器再杀 wrapper 也不会中断采集。
  沙箱验证两条路径（子进程 2s 结束 / 25s 超时）。
- 顺带修 `tests/test_maxnew_retired.py` 的硬编码日期（时间炸弹：11 月的日期 30 天后就不算「近期」了）。
- 补跑：`scripts/catchup.sh 20261228` 366 秒完成 → best 2000 / mini 100 / sources 2357 / freev2rayu 129。

## v1.4 — 2026-12-19

**TUN 假确认检测（当天踩坑）**

- 事故：本机 Flclash 的 TUN + fake-IP 模式接管了所有连接（系统代理 127.0.0.1:7890 无监听、节点失效），
  07:00 日跑 collect 0 条配置、rebuild 0/1708 命中（rc=3 保护生效，保留旧 bundles）、freev2rayu SSL EOF 无产出。
- 代理恢复后补跑（428 秒）产出 best 1986 条，但暴露第二层问题：TUN 会「假确认」任意 TCP 握手 ——
  `freev2rayu 769/769`、`reachRatio` 大片 1.0、分数虚高（连 203.0.113.5 都能连上）。
- 新增 `harvest_lite.tun_detected()` / `fetch_freev2rayu.tun_suspected()`：用两个保留地址做哨兵，
  prove 与附加源开始前打印 `⚠️ 检测到本机 TUN/透明代理假确认 …`。
- 新增 `tests/test_tun_guard.py`（4 项断言）；docs/05 新增 F-11。

## v1.3 — 2026-12-18

**源池恢复三件套（best 阈值 / 重建重试 / 扩张式重跑）**

- ① `BEST_MIN_SCORE`：`best` 的门槛从硬编码 85 改为常量 **70**（2026-12 实测最高分 81.4，≥70 有 32 个源），
  仍保留「不足 100 条则回退到按分数取前 2000 条并在头部标注 Fallback」的兜底。
- ② `rebuild_bundles.py` 新增 `--attempts`（默认 3）：单个源返回非 configs 时重试（3s/6s 退避），
  针对 F-10 记录的命中率剧烈波动（同一天 211/1075 与 73/1075）。
- ③ 新增 `scripts/recover_pool.sh`：扩张式恢复作业——20 组关键词 ×3 页重新搜索、`--retired-days 0` 关闭退役过滤、
  不限 `--max-new` 全量重证，最后重建+导出+附加源。用于源池从 1075 恢复规模。
- 修掉两处 `$VAR（` 中文全角括号导致的 bash 3.2 变量名解析问题（`recover_pool.sh`、`catchup.sh`、
  `run_daily.sh` 的 `rc=$RRC（3=…` 分支），此前只在该分支触发时才暴露。
- 新增 `tests/test_rebuild_retry.py`（2 项断言：抖动后重试成功、成功即停）；`test_bundle_freshness.py` 增 1 项（75 分源直进 best）。

## v1.2 — 2026-12-18

**修复「best 包悄悄变成 5 天前的旧数据」**

- 发现：`subs/bundles/best.txt` 的 `generated` 停在 2026-12-12T20:13Z（74 条），而 `all.txt`/`index.txt` 每天在更新。
  当日 `out/v2rayN-*-best.txt` 与 `-mini.txt` 导出的都是这 74 条旧内容，日志里却写着「74 条」看不出异常。
- 根因：源池质量自 12 月起整体下滑（reach 均值 0.25、无任何源达到 85 分），`best` 筛出的列表为空；
  `write_bundles.publish()` 对空列表直接 `return`，**上一次的旧文件原封不动留在 bundles/**，于是被每日导出。
- 修复 ①：`publish()` 遇到空列表时删除对应的 `.txt` / `-base64.txt` 并打印 `⚠️ … 已删除过期的 *.txt`，不再留过期包。
- 修复 ②：`best` 在高分段不足 100 条时回退为「按来源分数取前 2000 条」，并在包头部注明
  `Fallback: no source reached 85 this run …`，不冒充「高分源」口径。
- 新增 `tests/test_bundle_freshness.py`（5 项断言：空包删除、回退非空、头部注明、2000 上限、文件计数）。
- 同日重新跑 `rebuild_bundles.py` + `make_v2rayn.py`：best 由 74 条（旧）恢复为 1989 条（4 个协议族齐全）。

## v1.1 — 2026-11-26

**修复「候选池暴涨把 3600s 调度器硬超时顶穿」**

- 事故：当天 07:00 的运行在 08:00:24 被调度器杀掉（`Script timed out after 3600s`），
  候选 8265（平时 ~4.9k）、待证新链接 3411（平时 6~101），prove 停在 2500/3411，当日无任何产出。
- 根因之一：`write` 退役时把记录从 `status.json` 移除，次日 `collect` 又从 README 收回同一批 URL，
  因 status 里没有而被当作「新链接」重新证明 —— 死循环让候选池与耗时逐年（逐日）上涨。
- 新增 `--retired-days N`（默认 30）：collect 写候选前剔除最近 N 天退役的 URL；`retired_recently()` 实现。
- 新增 `--max-new N`（默认 0 不限）：prove 阶段截断本轮新链接数；生产日跑设 **600**；`cap_new_links()` 实现。
- `run_daily.sh`：增量模式改为 `--only-new --max-new 600 --retired-days 30`，全量模式带 `--retired-days 30`（不设上限）。
- 新增离线测试 `tests/test_maxnew_retired.py`：10 项断言（含 collect 过滤与 prove 截断的集成路径），全绿。
- 事故当日用 `catchup_20261126.sh` 补跑：prove 3411 条 → 118 个存活源 → 重建 55374 端点 → best 1096 条，
  总耗时 1840s，产出补齐。

## v1.0 — 2026-11-01

**公开发布**

- 新增全套文档：需求规格说明书、可行性分析、系统分析与架构设计、详细设计、运维与排障手册、数据质量与评测。
- 脚本可移植化：`run_daily.sh` / `run_full.sh` 不再写死绝对路径，
  改为 `RUN="${HARVEST_RUN_DIR:-脚本所在目录}"`，并支持 `HARVEST_PYTHON` / `HARVEST_GH` / `HARVEST_NO_PROXY`。
- 首次把当日产出（v2rayN 三件套 + Free V2rayU 包 + bundles 精选档）随仓库发布到 `releases/2026-11-01/`，
  并附数据快照 `data/sources-all.txt`（2804 个存活源）与 `data/repositories.txt`（808 个仓库）。
- 沙箱回归验证：编排顺序（harvest → rebuild → export → free）与失败隔离（采集失败不导出）两路径断言通过。

## v0.9 — 2026-10-31

**修复「当日包是昨日包」的结构性缺陷**

- 新增 `rebuild_bundles.py`：用 `subs/all.txt` 的存活源重新抓配置并重写 `subs/bundles/`。
- `run_daily.sh` 在导出前调用它；摘要新增 `bundles 重建 rc=` 字段。
- 保护策略：唯一端点 < `--min-total 500` 时拒绝写入（rc=3），保留旧包，不发空包。
- 触发原因：`daily --only-new` 只证到 2 个链接 → bundles 只有 70 条配置 → 导出的 best 包与前一日 md5 完全相同。
- 实测：2804 源 → 2798 有配置 → 76400 唯一端点 → 87s → 29 个文件。

## v0.8 — 2026-10-31

**修复 Free V2rayU 附加源的 SSL EOF**

- `fetch_freev2rayu.py` 增加代理探测：`api.github.com` 探不通就改用 `ProxyHandler({})` 直连；
  并给 `http_get()` 加 3 次重试（2s / 5s 退避）。
- 根因：macOS 系统代理开启且节点已死时，`urllib` 全部 SSL EOF，而 `curl` 正常。
- 同日站点恢复更新（文章 2026-10-30，4 个资源），补跑产出 749 条存活节点。

## v0.7 — 2026-10-30

**失败不再产出「伪当日包」**

- `run_daily.sh`：采集 `rc != 0` 时跳过 `make_v2rayn.py`（`VRC=99`），日志写 `⚠️ 采集失败 … 跳过 v2rayN 导出`。
- 触发原因：采集被外部 SIGTERM（rc=143）后脚本继续用旧 bundles 导出，产物齐全但全是旧数据，摘要却显示「候选 7392 / 存活 1665」。
- 同日补充：`harvest_lite.py` 的 `http_get()` 镜像优先回退（gh-proxy.com / ghproxy.net / ghfast.top / jsdelivr），
  解决 `raw.githubusercontent.com` 国内挂起（SYN_SENT）导致的「采集卡死」。

## v0.6 — 2026-10-28

- 新增附加源 `fetch_freev2rayu.py`：三步跟随（首页 → 文章 → 上传资源），base64 解码、协议白名单、内网/示例地址过滤、独立 TCP 探测。
- 附加源独立产出，不并入主 bundles，失败不影响主流程。

## v0.5 — 2026-10-27

- 新增 `make_v2rayn.py`：`bundles/` → v2rayN 三件套（best / mini / sources，均含 base64）。
- `build_mini()` 改为跨协议轮询 + 同主机最多 2 条，避免单一源/单一协议占满精选包。
- 增加占位/内网假节点过滤（127.x、10.x、example.com、全零 UUID 等）。

## v0.4 — 2026-10-27

- 新增 `run_daily.sh`（日跑编排：锁、token 注入、增量/全量、导出、附加源、摘要）与 `run_full.sh`（全量 nohup 后台启动器）。
- 定下「日常增量 + 每周全量」双轨策略，`--max-stale-days` 放宽到 14 天以适配增量模式。

## v0.3 — 2026-10-26

- `harvest_lite.py` 完成四阶段（search / collect / prove / write）与六项权重打分。
- 引入「摘要用解码后文本 sha256」以避免 base64 源被误判为每日更新。

## v0.1 — 2026-10-25

- 初版：复刻上游 `morpheusadam/v2ray-config` 的 `harvest.py` 订阅侧，纯标准库单文件实现。
