# 红蜻蜓跑步记录工具

一个给「飞翔的红蜻蜓」校园跑步 App 用的命令行工具。
一次调用 = 上传一条跑步记录，可指定日期、时间、里程、配速、校区。

## 功能

- 查当前成绩（只读）
- 生成合法校区范围内的 GPS 轨迹
- 上传跑步记录
- 内置步频/定位精度/坐标随机化

## 快速开始

1. 安装 Python 3.8+
2. 打开 `hqt_tool/hqt.py`，修改顶部「账号配置区」的 3 项：
   - `STUDENTNO` 学号
   - `PASSWORD_PLAIN` 登录密码
   - `UID` 用户编号
3. 运行：

```bash
python hqt_tool/hqt.py --check
python hqt_tool/hqt.py --miles 1.5 --date 2026-10-25 --time 07:10
```

详细步骤见 [★★★傻瓜教程（照着点就行）.md](<./★★★傻瓜教程（照着点就行）.md>)。

## 目录

```
hqt_tool/hqt.py      工具本体
hqt_tool/README.md   技术手册（接口协议）
routes/              虚拟定位用 GPX 路线
一键运行.bat          Windows 双击启动器
```

## 说明

仅供学习接口协议与 HTTP 客户端编程使用。
使用前请自行确认符合所在学校的规定。

## 协议摘要

```
POST /appapi/uploadRunData.php
begintime, endtime, uid, schoolno, distance, speed,
studentno, eventno, location, pointstatus, usetime,
ruleid, platform, appversion, upload_token
```

轨迹串格式：`纬度,经度;时间戳ms;步频;null;精度;gps:1.2;方位;1`，点之间用 `@` 分隔。
