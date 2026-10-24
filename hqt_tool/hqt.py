#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
红蜻蜓跑步记录工具 v2（新疆大学）
================================================
一次调用 = 上传一条跑步记录。

用法：
  python hqt.py --check                              # 只看当前成绩（只读）
  python hqt.py --miles 1.5 --date 2026-10-24 --time 07:10 --dry-run
  python hqt.py --miles 1.5 --date 2026-10-24 --time 07:10

服务端规则（getRunParam 实测）：
  单次入账 >= 1000 米      每天最多 5 次
  速度 1.5 ~ 5 m/s        时段 00:00:00 ~ 23:55:00
  规则期 2026-09-22 ~ 2027-01-15
  三个校区多边形（getRunArea 实测）

注意：
  汇总数据是批量聚合的，上传后不会立刻变，等几分钟到几十分钟再看。
"""
import argparse
import datetime
import gzip
import hashlib
import json
import math
import random
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

# ==================================================================
#  账号配置区 —— 换一个人用，只改这一段
# ==================================================================
#  这些值从哪来：手机装 ProxyPin 抓一次「登录」请求，请求体长这样：
#
#    schoolno=10755&subtype=student&studentno=你的学号
#    &pwd=<32位MD5>&machineno=<32位MD5>
#    &phonebrand=Redmi&phonemodel=24122RKC7C
#    &systype=android&sysrelease=16&appversion=1.2.20
#
#  把里面 5 个值抄到下面即可：schoolno / studentno / pwd / machineno /
#  phonebrand / phonemodel。UID 从登录返回的 data.userid 里拿。
# ==================================================================

SCHOOLNO = "10755"              # ① 学校编号（新疆大学 10755）
STUDENTNO = ""                  # ② 在这里填你的学号
UID = ""                        # ③ 在这里填你的 UID（抓包获得，见教程）

# ④ 密码：两种填法，二选一
#    填明文 → 工具自动算 MD5（推荐，省事）
#    填 MD5  → 32 位小写十六进制；PASSWORD_PLAIN 留空时用这个
PASSWORD_PLAIN = ""             # ③ 在这里填你的登录密码
PWD_MD5 = ""                    # 留空即可，填了明文密码就不用这个

MACHINE = ""                    # ⑤ 设备指纹，可留空
PHONE_BRAND = ""           # ⑥ 手机品牌
PHONE_MODEL = ""      # ⑦ 手机型号
SYS_RELEASE = ""              # ⑧ 安卓版本号
APP_VERSION = "1.2.20"          # 别改！1.2.21 起强制业务数据签名，会失败

# 学校接口地址。同一个 App，不同学校指向不同服务器：
#   新疆大学    https://zhty.xju.edu.cn/appapi/
#   北京化工    https://tygl.buct.edu.cn/appapi/
#   北京服装    https://tyjxgl.bift.edu.cn/appapi/
#   北京语言    http://tyjx.blcu.edu.cn/appapi/
#   广西科技    https://sportsinfo.gxust.edu.cn/appapi/
#   西南林业    https://xyjkp.swfu.edu.cn/appapi/
#   哈医大      http://210.46.90.74/appapi/
#   其它学校    抓包看请求域名，格式一样，末尾带 /appapi/
BASE = "https://zhty.xju.edu.cn/appapi/"
CTX = ssl.create_default_context()
HDR = {
    "user-agent": "Dart/3.11 (dart:io)",
    "content-type": "application/x-www-form-urlencoded",
    "accept-encoding": "gzip",
}

# ---------------- 校区多边形（来自 getRunArea，lat,lon） ----------------
CAMPUS = {
    "benbu": [(43.769898, 87.614168), (43.769309, 87.620562), (43.766985, 87.625068),
              (43.762429, 87.627128), (43.757562, 87.62348), (43.761499, 87.620648),
              (43.761406, 87.615541), (43.763761, 87.612022)],
    "honghu": [(43.822835, 87.581002), (43.823454, 87.582697), (43.824646, 87.588362),
               (43.820714, 87.590057), (43.817195, 87.5795), (43.821364, 87.577719),
               (43.822154, 87.578899), (43.825219, 87.576303), (43.826102, 87.577998)],
    "beiqu": [(43.857105, 87.733488), (43.856672, 87.75237), (43.838907, 87.751426),
              (43.839526, 87.732114)],
}


def post(ep, params, timeout=45):
    body = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(BASE + ep, data=body, headers=HDR, method="POST")
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", "ignore")


def _pwd():
    """密码：PASSWORD_PLAIN 有值就用它算 MD5，否则直接用 PWD_MD5"""
    if PASSWORD_PLAIN:
        return hashlib.md5(PASSWORD_PLAIN.encode("utf-8")).hexdigest()
    return PWD_MD5


def login():
    d = json.loads(post("login.php", {
        "schoolno": SCHOOLNO, "subtype": "student", "studentno": STUDENTNO,
        "pwd": _pwd(), "machineno": MACHINE,
        "phonebrand": PHONE_BRAND, "phonemodel": PHONE_MODEL,
        "systype": "android", "sysrelease": SYS_RELEASE, "appversion": APP_VERSION,
    }))
    if d.get("code") != 0:
        raise SystemExit("登录失败: %s" % d)
    return d["data"]


def summary():
    """读取当前成绩（只读，不上传）"""
    d = json.loads(post("getRunDataSummary.php",
                        {"schoolno": SCHOOLNO, "studentno": STUDENTNO}))
    for it in d.get("data", []):
        if it.get("eventno") == "803":
            return float(it.get("cj", 0)), it.get("dw", "")
    return 0.0, ""


def hav(a, b):
    R = 6371000.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp = p2 - p1
    dl = math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def make_track(poly, target_m, speed_ms, rng):
    """沿多边形内缩 8 米循环跑，生成带随机抖动的轨迹点"""
    clat = sum(p[0] for p in poly) / len(poly)
    clon = sum(p[1] for p in poly) / len(poly)
    inner = []
    for (la, lo) in poly:
        d = hav((la, lo), (clat, clon))
        k = max(0.0, 1 - 8.0 / d) if d > 0 else 1.0
        inner.append((clat + (la - clat) * k, clon + (lo - clon) * k))

    ring = []
    for i in range(len(inner)):
        a, b = inner[i], inner[(i + 1) % len(inner)]
        seg = hav(a, b)
        n = max(2, int(seg / 4.0))
        for j in range(n):
            t = j / n
            ring.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    ring.append(ring[0])

    acc = [0.0]
    for i in range(1, len(ring)):
        acc.append(acc[-1] + hav(ring[i - 1], ring[i]))
    per_loop = acc[-1]

    pts = []
    travelled = 0.0
    while travelled < target_m:
        for i in range(1, len(ring)):
            if travelled >= target_m:
                break
            pts.append(ring[i])
            travelled = len(pts) * (per_loop / (len(ring) - 1))
    return pts


def build_location(pts, begin_epoch, speed_ms, rng):
    """生成 location 串： lat,lon;ts_ms;步频;null;精度;gps:1.2;方位;1"""
    out = []
    prev = None
    t = 0.0
    for i, (lat, lon) in enumerate(pts):
        # 每个点的瞬时速度做轻微波动，模拟真实配速起伏
        inst = speed_ms * rng.uniform(0.88, 1.12)
        if prev is not None:
            step = hav(prev, (lat, lon))
            t += step / max(inst, 0.5)
        ts = int(begin_epoch * 1000 + t * 1000)
        if prev is None:
            brg = 0.0
        else:
            dlat, dlon = lat - prev[0], lon - prev[1]
            brg = (math.degrees(math.atan2(dlon * math.cos(math.radians(lat)), dlat)) + 360) % 360
        prev = (lat, lon)

        stepfreq = rng.randint(138, 178)                       # 真实步频区间
        acc = rng.choice([1.2, 1.5, 2.0, 2.5, 3.0, 3.5, 5.0])  # 定位精度跳变
        # 坐标抖动：真实 GPS 会在 1~4 米内漂移
        jlat = lat + rng.uniform(-2.5e-5, 2.5e-5)
        jlon = lon + rng.uniform(-2.5e-5, 2.5e-5)
        out.append("%.14f,%.14f;%d;%d;null;%.1f;gps:1.2;%.1f;1"
                   % (jlat, jlon, ts, stepfreq, acc, brg))
    return "@".join(out), t


def main():
    ap = argparse.ArgumentParser(description="红蜻蜓跑步记录工具 v2")
    ap.add_argument("--miles", type=float, help="里程（公里）")
    ap.add_argument("--date", help="日期 YYYY-MM-DD")
    ap.add_argument("--time", default="07:10", help="开始时间 HH:MM（北京时间），默认 07:10")
    ap.add_argument("--pace", type=float, default=6.0, help="配速 分/公里，默认 6.0")
    ap.add_argument("--campus", default="benbu", choices=list(CAMPUS), help="校区")
    ap.add_argument("--seed", type=int, help="随机种子（复现用）")
    ap.add_argument("--dry-run", action="store_true", help="只生成不提交")
    ap.add_argument("--check", action="store_true", help="只读：查当前成绩")
    a = ap.parse_args()

    if a.check:
        cj, dw = summary()
        print("当前成绩：%s %s" % (cj, dw))
        return

    if not a.miles or not a.date:
        ap.error("需要 --miles 和 --date（或用 --check 只查成绩）")

    if not (3.3 <= a.pace <= 11.0):
        raise SystemExit("配速必须在 3.3 ~ 11 分/公里之间")

    speed_ms = 1000.0 / (a.pace * 60)          # m/s
    if not (1.5 <= speed_ms <= 5.0):
        raise SystemExit("换算后速度 %.2f m/s 超出规则区间 1.5~5" % speed_ms)

    target = a.miles * 1000
    if target < 1100:
        print("提示：规则要求单次 >= 1000 米，已自动补到 1100 米")
        target = 1100

    y, m, d = map(int, a.date.split("-"))
    hh, mm = map(int, a.time.split(":"))
    bj = datetime.timezone(datetime.timedelta(hours=8))
    begin_dt = datetime.datetime(y, m, d, hh, mm, tzinfo=bj)
    begin = int(begin_dt.timestamp())

    rng = random.Random(a.seed if a.seed is not None else begin)
    pts = make_track(CAMPUS[a.campus], target, speed_ms, rng)
    loc, dur = build_location(pts, begin, speed_ms, rng)
    end = begin + int(dur)

    print("校区      : %s" % a.campus)
    print("目标里程  : %.2f km" % a.miles)
    print("轨迹点    : %d 个" % len(pts))
    print("速度      : %.2f m/s = %.2f km/h  配速 %.1f 分/公里"
          % (speed_ms, speed_ms * 3.6, a.pace))
    print("时间窗    : %s ~ %s  (%.1f 分钟)"
          % (begin_dt.strftime("%Y-%m-%d %H:%M:%S"),
             datetime.datetime.fromtimestamp(end, bj).strftime("%H:%M:%S"), dur / 60))
    print("location  : %d 字符" % len(loc))

    if a.dry_run:
        print("\n[dry-run] 未提交。前两个点：")
        for p in loc.split("@")[:2]:
            print("  " + p)
        return

    data = login()
    before, dw = summary()
    payload = {
        "begintime": str(begin), "endtime": str(end), "uid": UID,
        "schoolno": SCHOOLNO, "distance": str(int(target)),
        "speed": "%.15f" % (speed_ms * 3.6), "studentno": STUDENTNO,
        "atttype": "", "eventno": "803", "location": loc,
        "pointstatus": "3", "usetime": str(int(dur)), "path": "",
        "ruleid": "25", "platform": "android", "appversion": APP_VERSION,
        "upload_token": data["upload_token"],
    }
    r = post("uploadRunData.php", payload)
    print("\n上传返回  : %s" % r)
    print("提交前成绩: %.2f %s" % (before, dw))
    print("汇总为批量聚合，稍后再用 --check 查看是否入账")


if __name__ == "__main__":
    main()
