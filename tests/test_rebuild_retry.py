#!/usr/bin/env python3
"""离线验证 rebuild_bundles.check 的重试：首次抓取失败应重试并最终成功。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import harvest_lite as H  # noqa: E402
import rebuild_bundles as RB  # noqa: E402

calls = {"n": 0}
state = {"fail_first": True}


def fake_get(url, **kwargs):
    calls["n"] += 1
    if state["fail_first"] and calls["n"] == 1:
        return None                                    # 模拟首次抓到空响应
    body = (b"vless://00000000-0000-0000-0000-000000000001@a.example.net:443\n"
            b"vless://00000000-0000-0000-0000-000000000002@b.example.net:443\n")
    return H.Response(url, 200, body, {"Content-Type": "text/plain"})


RB.H.http_get = fake_get
url, verdict = RB.check("https://x.example.net/sub.txt", timeout=1, max_bytes=4096,
                        per_source=10, attempts=3)
ok = verdict.kind == "configs" and calls["n"] == 2 and len(verdict.uris) == 2
print(("✅ " if ok else "❌ ") + f"重试生效：调用 {calls['n']} 次，kind={verdict.kind}，uris={len(verdict.uris)}")

# 单次就成功时不应多抓
calls["n"] = 0
state["fail_first"] = False
RB.check("https://y.example.net/sub.txt", timeout=1, max_bytes=4096, per_source=10, attempts=3)
ok2 = calls["n"] == 1
print(("✅ " if ok2 else "❌ ") + f"成功即停：调用 {calls['n']} 次")

sys.exit(0 if (ok and ok2) else 1)
