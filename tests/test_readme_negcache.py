#!/usr/bin/env python3
"""离线验证 README 负缓存（2026-12-28 事故：无 README 的仓库每天重试，把 collect 顶到 60 分钟）。"""
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import harvest_lite as H  # noqa: E402

FAIL = []
calls = {"n": 0}


def check(name, cond, detail=""):
    print(("✅ " if cond else "❌ ") + name + (f"  {detail}" if detail else ""))
    if not cond:
        FAIL.append(name)


def main():
    H.CACHE_DIR = Path(tempfile.mkdtemp())

    def none_get(*a, **k):
        calls["n"] += 1
        return None

    H.http_get = none_get

    # 1) 首次：会重试 7 个 README 文件名，失败后写负缓存
    r = H.fetch_readme("demo/noreadme")
    check("首次抓取失败返回 None", r is None)
    neg = H._noreadme_path("demo/noreadme")
    check("写下负缓存文件", neg.exists())
    first_calls = calls["n"]
    check("首次确实尝试了多个文件名", first_calls == len(H.README_NAMES), f"{first_calls} 次")

    # 2) 二次：直接命中负缓存，不再发请求
    calls["n"] = 0
    r2 = H.fetch_readme("demo/noreadme")
    check("二次命中负缓存返回 None", r2 is None)
    check("二次零网络请求", calls["n"] == 0, f"{calls['n']} 次")

    # 3) 负缓存过期（>7 天）后会重试
    old = time.time() - (H.NOREADME_DAYS + 1) * 86400
    os.utime(neg, (old, old))
    calls["n"] = 0
    H.fetch_readme("demo/noreadme")
    check("过期后重新尝试", calls["n"] == first_calls, f"{calls['n']} 次")

    # 4) 有 README 的仓库：正常缓存并清掉负缓存
    neg2 = H._noreadme_path("demo/withreadme")
    neg2.parent.mkdir(parents=True, exist_ok=True)
    neg2.write_text("0", encoding="utf-8")
    os.utime(neg2, (old, old))          # 负缓存过期，才会再次尝试抓取

    class Resp:
        ok = True
        status = 200
        body = b"# hello"

        @staticmethod
        def text():
            return "# hello"

    H.http_get = lambda *a, **k: Resp()
    got = H.fetch_readme("demo/withreadme")
    check("有 README 时返回内容", got == "# hello")
    check("命中后清掉负缓存", not neg2.exists())

    print()
    print("全部通过" if not FAIL else f"失败 {len(FAIL)} 项: {FAIL}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
