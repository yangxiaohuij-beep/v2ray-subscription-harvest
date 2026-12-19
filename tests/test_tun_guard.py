#!/usr/bin/env python3
"""离线验证 TUN 假确认检测（2026-12-19 事故：TUN 开着导致 reachRatio/存活率全虚高）。"""
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import harvest_lite as H  # noqa: E402
import fetch_freev2rayu as F  # noqa: E402

FAIL = []


def check(name, cond):
    print(("✅ " if cond else "❌ ") + name)
    if not cond:
        FAIL.append(name)


class FakeConn:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


orig = socket.create_connection

# 1) 模拟 TUN：连任何地址都秒成功
socket.create_connection = lambda *a, **k: FakeConn()
check("TUN 存在时 harvest_lite.tun_detected() 返回 True", H.tun_detected(timeout=0.1) is True)
check("TUN 存在时 fetch_freev2rayu.tun_suspected() 返回 True", F.tun_suspected(timeout=0.1) is True)

# 2) 模拟正常网络：连接被拒
def refuse(*a, **k):
    raise OSError("connection refused")


socket.create_connection = refuse
check("正常网络下 tun_detected() 返回 False", H.tun_detected(timeout=0.1) is False)
check("正常网络下 tun_suspected() 返回 False", F.tun_suspected(timeout=0.1) is False)

socket.create_connection = orig
print()
print("全部通过" if not FAIL else f"失败 {len(FAIL)} 项: {FAIL}")
sys.exit(1 if FAIL else 0)
