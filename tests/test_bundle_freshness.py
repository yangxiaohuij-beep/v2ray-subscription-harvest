#!/usr/bin/env python3
"""离线验证 bundles 的「新鲜度护栏」（2026-12-18 事故）：

1) 某个包没有满足条件的配置时，必须删掉上一次的旧文件（而不是让它继续被导出）
2) 没有任何源达到 85 分时，best 必须回退到「按来源分数取前 2000 条」，而不是空包/旧包
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import harvest_lite as H  # noqa: E402

FAIL = []


def check(name, cond, detail=""):
    print(("✅ " if cond else "❌ ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        FAIL.append(name)


def cfg_uris(prefix, n):
    return [f"vless://00000000-0000-0000-0000-{i:012d}@{prefix}{i}.example.net:443" for i in range(n)]


def main():
    tmp = Path(tempfile.mkdtemp())
    H.BUNDLE_DIR = tmp

    # 预置一份「旧包」，且本轮不会有 tuic 配置
    (tmp / "tuic.txt").write_text("# stale\n", encoding="utf-8")
    (tmp / "tuic-base64.txt").write_text("c3RhbGU=", encoding="utf-8")

    results = []
    status = {"links": {}}
    for i in range(3):
        url = f"https://src.example.net/{i}.txt"
        verdict = H.Verdict(kind="configs", configs=900)
        verdict.uris = cfg_uris(f"h{i}-", 900)
        results.append((url, verdict, [], []))
        status["links"][url] = {"score": 60.0 + i}      # 全部 < 85

    files = H.write_bundles(results, status)

    check("空包被删除（不留过期文件）", not (tmp / "tuic.txt").exists())
    best = tmp / "best.txt"
    check("best 在无高分源时回退为非空", best.exists())
    text = best.read_text(encoding="utf-8")
    check("best 头部注明回退口径", "Fallback" in text)
    n = sum(1 for l in text.splitlines() if "://" in l and not l.startswith("#"))
    check("best 条数受 2000 上限约束", n <= 2000, f"{n} 条")
    check("bundles 文件数被正确统计", files > 0, str(files))

    # 阈值降到 70 后：有 75 分的源时，best 应直接用它们、不走 fallback
    tmp2 = Path(tempfile.mkdtemp())
    H.BUNDLE_DIR = tmp2
    results2, status2 = [], {"links": {}}
    for i in range(2):
        url = f"https://src.example.net/hi{i}.txt"
        verdict = H.Verdict(kind="configs", configs=800)
        verdict.uris = cfg_uris(f"hi{i}-", 800)
        results2.append((url, verdict, [], []))
        status2["links"][url] = {"score": 75.0}
    H.write_bundles(results2, status2)
    text2 = (tmp2 / "best.txt").read_text(encoding="utf-8")
    check("75 分源直接进 best（无 fallback）", "Fallback" not in text2 and "scoring 70+" in text2)

    print()
    print("全部通过" if not FAIL else f"失败 {len(FAIL)} 项: {FAIL}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
