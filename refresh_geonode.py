#!/usr/bin/env python3
"""拉 GeoNode 公开免费代理清单，筛 elite 高匿，生成 Clash 订阅 geonode.yaml。
只用标准库，GitHub Actions 和本地都能跑。"""
import json
import urllib.request
from datetime import datetime, timezone, timedelta

API = ("https://proxylist.geonode.com/api/proxy-list"
       "?page=1&limit=500&sort_by=responseTime&sort_type=asc")
MAX_NODES = 30
MIN_UPTIME = 70  # 在线率太低的活不久，直接筛掉


def fetch():
    req = urllib.request.Request(API, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["data"]


def pick(rows):
    seen, out = set(), []
    for row in rows:  # API 已按 responseTime 升序
        if row.get("anonymityLevel") != "elite":
            continue
        if (row.get("upTime") or 0) < MIN_UPTIME:
            continue
        protos = row.get("protocols") or []
        proto = "socks5" if "socks5" in protos else (
            "http" if ("http" in protos or "https" in protos) else None)
        if not proto:
            continue
        key = (row["ip"], row["port"])
        if key in seen:
            continue
        seen.add(key)
        out.append((row.get("country") or "XX", proto, row["ip"], row["port"]))
        if len(out) >= MAX_NODES:
            break
    return out


def render(nodes):
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# GeoNode 免费代理 {now} CST 自动刷新（elite 高匿，公开代理，失效快，勿登重要账号）",
        "mixed-port: 7890", "allow-lan: true", "mode: rule", "log-level: info",
        "", "proxies:",
    ]
    names = []
    for i, (cc, proto, ip, port) in enumerate(nodes, 1):
        name = f"免费-{cc}-{i:02d}"
        names.append(name)
        udp = ", udp: true" if proto == "socks5" else ""
        lines.append(
            f'  - {{name: "{name}", type: {proto}, server: {ip}, port: {port}{udp}}}')
    lines += ["", "proxy-groups:", "  - name: PROXY", "    type: url-test",
              "    url: http://www.gstatic.com/generate_204", "    interval: 300",
              "    proxies:"]
    lines += [f'      - "{n}"' for n in names]
    lines += ["", "rules:", "  - MATCH,PROXY", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    nodes = pick(fetch())
    if len(nodes) < 5:  # 拉到的数据不对劲就别覆盖旧文件
        raise SystemExit(f"only {len(nodes)} nodes, abort")
    with open("geonode.yaml", "w", encoding="utf-8") as f:
        f.write(render(nodes))
    print(f"wrote geonode.yaml with {len(nodes)} nodes")
