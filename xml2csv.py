# -*- coding: utf-8 -*-
"""
XML -> CSV 自动转换 + 局域网总表汇总  (WEI MIN Data File)
=========================================================
功能：
  1) 轮询监控某目录(默认 D:\\file)，出现新的 .XML 自动转换为 .CSV。
     输出文件名 = XML 内 <BinBarcode> + .CSV。
  2) 转换完成后，按该片晶圆的全部数据计算一行汇总统计，
     追加写入局域网主机上的总表(FullBinReport...csv)。
  3) 所有路径、头部固定字段、总表设置全部可在外部文件里配置，
     改完无需重新编译。

配置文件(与本程序/exe 放在同一目录，首次运行会自动生成默认文件)：
  * config.ini            —— 路径、轮询间隔、总表设置
  * header_template.csv   —— 整个 CSV 头部模板(可任意修改固定字段)
                             其中 {FILENAME} {TESTTIME} 两个占位符会被自动替换

纯 Python 标准库实现，无第三方依赖，便于用 PyInstaller 打包成单个 exe。
"""

import os
import sys
import re
import time
import base64
import logging
import configparser
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime

# ---------- 内置默认值(首次运行用于生成可编辑的外部配置) ----------
DEFAULT_HEADER_TEMPLATE_B64 = """
    RmlsZUlELCwiV0VJIE1JTiBEYXRhIEZpbGUiDQpGaWxlTmFtZSwsIntGSUxFTkFNRX0iDQpUZXN0
    VGltZSwsIntURVNUVElNRX0iDQpTY2FuTnVtLCwiNTEwOSINCkNvbW1Qb3J0LCwiQ09NMToiDQpU
    ZXN0ZXJOdW1iZXIsLCJBVENPVEZJOTkiDQpTcGVjaWZpY2F0aW9uLCwiWFhYIg0KU2FtcGxlQmlu
    cywsIkFMTCINClNhbXBsZVN0YW5kYXJkLCwiNTEwOSINClNhbXBsZUxldmVsLCwiU1RBTkRBUkQi
    DQpUb3RhbFRlc3RlZCwsIjE1MDAwMCINClNhbXBsZXMsLCIxNTAwMDAiDQpPcGVyYXRvciwsIiIN
    Ck1heGltdW1CaW4sLCIzMSINCkl0ZW1OYW1lLCwiQklOLENPTlRBLENPTlRDLFBPTEFSLExPUDEs
    TE9QMixWRjEoViksVkYyKFYpLFZGTTEoViksVkZNMihWKSxEVkYoViksVkYoViksVkZEKFYpLFZa
    KFYpLElSKHVBKSxXcChubSksSFcobm0pLFdkKG5tKSxQVVJJVFksVFMobVMpLFgsWSxQb3NYLFBv
    c1kiDQpEYXRhRm9ybWF0LCwiMCwwLjAwLDAuMDAsMCwsLDAuMDAwLDAuMDAwLDAuMDAwLDAuMDAw
    LDAuMDAwLDAuMDAwLDAuMDAwLDAuMCwsMC4wLDAuMCwwLjAsMC4wMDAsMCwwLjAsMC4wMDAwLDAu
    MDAwMCwsIg0KVGVzdENvbmRpdGlvbiwsIkJJTiwsLCxJRihtQSksSUYobUEpLElGMShtQSksSUYy
    KG1BKSxJRk0obUEpLElGTShtQSksSUZQKlQsLCxJWih1QSksVlIoViksSUYobUEpLCxJRihtQSks
    LElGKG1BKSxJRihtQSksLCwsIg0KQXQsLCJBTEwsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxA
    MCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAs
    LCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDEsLCIxLCwsLEAy
    MCxAMC4wMDEsQDAsQDAsQDAsQDAsQDAqMCwsLEAwLEAwLEAxMCxAMCxAMCxAMCxAMCxAMCxAMCws
    LCwsLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxA
    MCwsIg0KQmluQXQyLCwiMiwsLCxAMjAsQDAuMDAxLEAwLEAwLEAwLEAwLEAwKjAsLCxAMCxAMCxA
    MTAsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAw
    LEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsLCINCkJpbkF0MywsIjMsLCwsQDIwLEAwLjAwMSxAMCxA
    MCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAs
    QDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDQs
    LCI0LCwsLEAyMCxAMC4wMDEsQDAsQDAsQDAsQDAsQDAqMCwsLEAwLEAwLEAxMCxAMCxAMCxAMCxA
    MCxAMCxAMCwsLCwsLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCws
    LCxAMCxAMCxAMCwsIg0KQmluQXQ1LCwiNSwsLCxAMjAsQDAuMDAxLEAwLEAwLEAwLEAwLEAwKjAs
    LCxAMCxAMCxAMTAsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCws
    LEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsLCINCkJpbkF0NiwsIjYsLCwsQDIwLEAw
    LjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCws
    QDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwi
    DQpCaW5BdDcsLCI3LCwsLEAyMCxAMC4wMDEsQDAsQDAsQDAsQDAsQDAqMCwsLEAwLEAwLEAxMCxA
    MCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAs
    QDAsQDAsLCwsLCxAMCxAMCxAMCwsIg0KQmluQXQ4LCwiOCwsLCxAMjAsQDAuMDAxLEAwLEAwLEAw
    LEAwLEAwKjAsLCxAMCxAMCxAMTAsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxA
    MCxAMCwsLCwsLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsLCINCkJpbkF0OSwsIjks
    LCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAw
    LEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAw
    LEAwLEAwLCwiDQpCaW5BdDEwLCwiMTAsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCws
    QDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxA
    MCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDExLCwiMTEsLCwsQDIwLEAw
    LjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCws
    QDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwi
    DQpCaW5BdDEyLCwiMTIsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEw
    LEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxA
    MCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDEzLCwiMTMsLCwsQDIwLEAwLjAwMSxAMCxA
    MCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAs
    QDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDE0
    LCwiMTQsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAw
    LEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCws
    LCwsLEAwLEAwLEAwLCwiDQpCaW5BdDE1LCwiMTUsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxA
    MCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAs
    LCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDE2LCwiMTYsLCws
    QDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAw
    LCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAw
    LEAwLCwiDQpCaW5BdDE3LCwiMTcsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAs
    QDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxA
    MCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDE4LCwiMTgsLCwsQDIwLEAwLjAw
    MSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAs
    QDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpC
    aW5BdDE5LCwiMTksLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAw
    LEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxA
    MCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDIwLCwiMjAsLCwsQDIwLEAwLjAwMSxAMCxAMCxA
    MCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAs
    QDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDIxLCwi
    MjEsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAw
    LEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCws
    LEAwLEAwLEAwLCwiDQpCaW5BdDIyLCwiMjIsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCow
    LCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCws
    LCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDIzLCwiMjMsLCwsQDIw
    LEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCws
    LCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAw
    LCwiDQpCaW5BdDI0LCwiMjQsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAs
    QDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxA
    MCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDI1LCwiMjUsLCwsQDIwLEAwLjAwMSxA
    MCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAs
    QDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5B
    dDI2LCwiMjYsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAw
    LEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxA
    MCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDI3LCwiMjcsLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxA
    MCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAs
    QDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDI4LCwiMjgs
    LCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAw
    LEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAw
    LEAwLEAwLCwiDQpCaW5BdDI5LCwiMjksLCwsQDIwLEAwLjAwMSxAMCxAMCxAMCxAMCxAMCowLCws
    QDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCwsQDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxA
    MCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwiDQpCaW5BdDMwLCwiMzAsLCwsQDIwLEAw
    LjAwMSxAMCxAMCxAMCxAMCxAMCowLCwsQDAsQDAsQDEwLEAwLEAwLEAwLEAwLEAwLEAwLCwsLCws
    QDAsQDAsQDAsQDAsQDAsQDAsLCwsLCxAMCxAMCxAMCxAMCxAMCxAMCwsLCwsLEAwLEAwLEAwLCwi
    DQpUYXJnZXQsLCIsLCwsLCwsLCwsLCwsLCwsLCwsLCwsLCwiDQpMb3dMaW1pdCwsIiwsLCwsLCws
    LCwsLCwsLCwsLCwsLCwsLCINCkhpZ2hMaW1pdCwsIiwsLCwsLCwsLCwsLCwsLCwsLCwsLCwsLCIN
    Cg0KVEVTVCxCSU4sQ09OVEEsQ09OVEMsUE9MQVIsVkYxLFZGMixWRjMsVkY0LFZGTTEsVkZNMixE
    VkYsVkYsVkZELFZaMSxWWjIsSVIsTE9QMSxMT1AyLExPUDMsV0xQMSxXTEQxLFdMQzEsSFcxLFBV
    UklUWTEsWDEsWTEsWjEsQ0NUMSxTVDEsSU5UMSxXTFAyLFdMRDIsV0xDMixIVzIsUFVSSVRZMixY
    MixZMixaMixDQ1QyLFNUMixJTlQyLFdMUDMsV0xEMyxXTEMzLEhXMyxQVVJJVFkzLFgzLFkzLFoz
    LENDVDMsU1QzLElOVDMsUG9zWCxQb3NZDQo=
"""

MASTER_HEADER = ("Barcode,Machine No.,Bin,OP,Lot,Day,Qty,VF1Min,VF1Avg,VF1Max,VF1Std,VF2Min,VF2Avg,VF2Max,VF2Std,VF3Min,VF3Avg,VF3Max,VF3Std,LOP1Min,LOP1Avg,LOP1Max,LOP1Std,LOP2Min,LOP2Avg,LOP2Max,LOP2Std,WLD1Min,WLD1Avg,WLD1Max,WLD1Std,WLD2Min,WLD2Avg,WLD2Max,WLD2Std,IRMin,IRAvg,IRMax,IRStd,WLP1Min,WLP1Avg,WLP1Max,WLP1Std")

DEFAULT_CONFIG = """\
[paths]
; 监控目录(机台输出 XML 的文件夹)
watch_dir = D:\\file
; CSV 输出目录(留空=与监控目录相同)
output_dir =
; 轮询间隔(秒)
poll_seconds = 2

[master]
; 是否在转换后往局域网总表追加一行汇总
enabled = true
; 总表完整路径，支持 UNC 路径或映射盘符，例如:
;   \\\\192.168.1.10\\share\\FullBinReport-2026-5-S020.CSV
;   Z:\\report\\FullBinReport-2026-5-S020.CSV
file = \\\\HOST-PC\\share\\FullBinReport-2026-5-S020.CSV
; 若总表不存在则自动创建并写表头
create_if_missing = true
; 若该条码已是总表最后一行则跳过，避免重复追加
skip_if_duplicate = true
; 标准差算法: population(总体) 或 sample(样本)
std_mode = population

[behavior]
; 转换成功后是否把已处理的 XML 移动到子目录 _done (true/false)
move_done = false
"""

# 每片测项 -> 在 55 列单片 CSV 里的列下标(用于汇总统计)
PERDIE_COLS = {
    "VF1": 5, "VF2": 6, "VF3": 7,
    "LOP1": 17, "LOP2": 18,
    "WLD1": 21, "WLD2": 32,
    "IR": 16, "WLP1": 20,
}
# 总表汇总列顺序
MASTER_STAT_ORDER = ["VF1","VF2","VF3","LOP1","LOP2","WLD1","WLD2","IR","WLP1"]

# 单片数据区列映射: CSV列下标 -> XML字段下标(f0..f19); TEST列为行序号
COL_MAP = {1:4, 4:4, 5:7, 7:6, 16:9, 17:11, 20:13, 21:12, 23:8, 53:0, 54:1}
NUM_COLS = 55


def app_dir():
    """exe/脚本所在目录(用于定位配置文件)。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def ensure_config_files(base):
    cfg_path = os.path.join(base, "config.ini")
    tpl_path = os.path.join(base, "header_template.csv")
    if not os.path.exists(cfg_path):
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(DEFAULT_CONFIG)
        logging.info("已生成默认配置文件: %s (请按需修改)", cfg_path)
    if not os.path.exists(tpl_path):
        tpl = base64.b64decode("".join(DEFAULT_HEADER_TEMPLATE_B64.split())).decode("utf-8")
        with open(tpl_path, "w", encoding="utf-8", newline="") as f:
            f.write(tpl)
        logging.info("已生成默认头部模板: %s (可修改固定字段)", tpl_path)
    return cfg_path, tpl_path


def load_header_template(tpl_path):
    with open(tpl_path, "r", encoding="utf-8-sig", newline="") as f:
        return f.read()


def _tag(xml_text, name):
    m = re.search(r"<%s>([^<]*)</%s>" % (name, name), xml_text)
    return m.group(1) if m else ""


def fmt2(x):
    """四舍五入到2位小数并去掉多余的0(38.00->38, 3.20->3.2, 0.00->0)。"""
    d = Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def parse_xml(xml_path):
    with open(xml_path, "r", encoding="utf-8-sig") as f:
        xml = f.read()
    strings = re.findall(r"<string>(.*?)</string>", xml, re.S)
    die_fields = [s.partition("=")[2].split(",") for s in strings]
    return xml, die_fields


def build_perdie_rows(die_fields):
    rows = []
    for i, f in enumerate(die_fields):
        r = [""] * NUM_COLS
        r[0] = str(i + 1)
        for ci, xi in COL_MAP.items():
            r[ci] = f[xi] if xi < len(f) else ""
        rows.append(r)
    return rows


def make_csv(xml, perdie_rows, header_template):
    barcode = _tag(xml, "BinBarcode").strip()
    ot = _tag(xml, "OutputTime").strip()
    if ot:
        dt = datetime.strptime(ot[:19], "%Y-%m-%dT%H:%M:%S")
        ampm = "\u4e0a\u5348" if dt.hour < 12 else "\u4e0b\u5348"
        h12 = dt.hour % 12 or 12
        test_time = "%d/%d/%d %s %02d:%02d:%02d" % (
            dt.year, dt.month, dt.day, ampm, h12, dt.minute, dt.second)
    else:
        test_time = ""
    header = header_template.replace("{FILENAME}", barcode + ".csv").replace("{TESTTIME}", test_time)
    body = "".join(",".join(r) + "\r\n" for r in perdie_rows)
    return barcode, (header + body).encode("utf-8")   # 无 BOM


def stats_of(values, std_mode):
    vals = []
    for v in values:
        v = (v or "").strip()
        if v == "":
            continue
        try:
            vals.append(float(v))
        except ValueError:
            pass
    if not vals:
        return ["0", "0", "0", "0"]
    n = len(vals)
    mn, mx = min(vals), max(vals)
    avg = sum(vals) / n
    denom = n if std_mode == "population" else max(n - 1, 1)
    std = (sum((v - avg) ** 2 for v in vals) / denom) ** 0.5
    return [fmt2(mn), fmt2(avg), fmt2(mx), fmt2(std)]


def build_master_row(xml, perdie_rows, std_mode):
    ot = _tag(xml, "OutputTime").strip()
    if ot:
        dt = datetime.strptime(ot[:19], "%Y-%m-%dT%H:%M:%S")
        day = "%d/%02d/%02d %02d:%02d" % (dt.year, dt.month, dt.day, dt.hour, dt.minute)
    else:
        day = ""
    row = [_tag(xml, "BinBarcode"), _tag(xml, "MachineNumber"), _tag(xml, "BinNumber"),
           _tag(xml, "OpName"), _tag(xml, "BigLotNumber"), day, _tag(xml, "FrameTotalCount")]
    for name in MASTER_STAT_ORDER:
        col = PERDIE_COLS[name]
        row += stats_of([r[col] for r in perdie_rows], std_mode)
    return ",".join(row)


def master_last_barcode(path):
    try:
        with open(path, "rb") as f:
            try:
                f.seek(-4096, os.SEEK_END)
            except OSError:
                f.seek(0)
            tail = f.read().decode("utf-8", "ignore")
        lines = [l for l in tail.replace("\r\n", "\n").split("\n") if l.strip()]
        if lines:
            return lines[-1].split(",", 1)[0]
    except OSError:
        pass
    return None


def append_master(path, row_text, mcfg):
    """安全追加到总表，处理文件被 Excel 占用/网络抖动的重试与简单文件锁。"""
    if mcfg["skip_if_duplicate"]:
        bc = row_text.split(",", 1)[0]
        if master_last_barcode(path) == bc:
            logging.info("总表末行已是 %s，跳过追加(防重复)。", bc)
            return True

    lock = path + ".lock"
    for attempt in range(1, 31):          # 最多重试 ~30 次
        try:
            # 简单跨主机文件锁: 独占创建 .lock
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        except FileExistsError:
            time.sleep(0.5)
            continue
        except OSError as e:
            logging.warning("创建锁失败(%s)，直接尝试写入。", e)
        try:
            need_header = mcfg["create_if_missing"] and not os.path.exists(path)
            d = os.path.dirname(path)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(path, "ab") as f:
                if need_header:
                    f.write((MASTER_HEADER + "\r\n").encode("utf-8"))
                f.write((row_text + "\r\n").encode("utf-8"))
            logging.info("已写入总表: %s", path)
            return True
        except PermissionError:
            logging.warning("总表被占用(可能在 Excel 中打开)，第 %d 次重试...", attempt)
            time.sleep(1.0)
        except OSError as e:
            logging.warning("写总表失败(%s)，第 %d 次重试...", e, attempt)
            time.sleep(1.0)
        finally:
            try:
                os.remove(lock)
            except OSError:
                pass
    logging.error("多次重试后仍无法写入总表: %s", path)
    return False


def process_file(xml_path, cfg, header_template):
    try:
        xml, die_fields = parse_xml(xml_path)
        perdie_rows = build_perdie_rows(die_fields)
        barcode, data = make_csv(xml, perdie_rows, header_template)

        out_dir = cfg["output_dir"]
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, barcode + ".CSV")
        with open(out_path, "wb") as f:
            f.write(data)
        logging.info("转换成功: %s -> %s (%d 行)",
                     os.path.basename(xml_path), os.path.basename(out_path), len(perdie_rows))

        if cfg["master"]["enabled"]:
            row = build_master_row(xml, perdie_rows, cfg["master"]["std_mode"])
            append_master(cfg["master"]["file"], row, cfg["master"])

        if cfg["move_done"]:
            done = os.path.join(os.path.dirname(xml_path), "_done")
            os.makedirs(done, exist_ok=True)
            try:
                os.replace(xml_path, os.path.join(done, os.path.basename(xml_path)))
            except OSError as e:
                logging.warning("移动已处理文件失败: %s", e)
        return True
    except Exception as e:
        logging.exception("处理失败: %s (%s)", xml_path, e)
        return False


def file_stable(path, checks=2, interval=0.4):
    last, stable = -1, 0
    for _ in range(checks * 6):
        try:
            sz = os.path.getsize(path)
        except OSError:
            return False
        if sz == last and sz > 0:
            stable += 1
            if stable >= checks:
                return True
        else:
            stable, last = 0, sz
        time.sleep(interval)
    return True


def load_cfg(base):
    cp = configparser.ConfigParser()
    cp.read(os.path.join(base, "config.ini"), encoding="utf-8")
    watch = cp.get("paths", "watch_dir", fallback=r"D:\file")
    out = cp.get("paths", "output_dir", fallback="").strip() or watch
    return {
        "watch_dir": watch,
        "output_dir": out,
        "poll_seconds": cp.getfloat("paths", "poll_seconds", fallback=2.0),
        "move_done": cp.getboolean("behavior", "move_done", fallback=False),
        "master": {
            "enabled": cp.getboolean("master", "enabled", fallback=True),
            "file": cp.get("master", "file", fallback=""),
            "create_if_missing": cp.getboolean("master", "create_if_missing", fallback=True),
            "skip_if_duplicate": cp.getboolean("master", "skip_if_duplicate", fallback=True),
            "std_mode": cp.get("master", "std_mode", fallback="population").strip().lower(),
        },
    }


def main():
    base = app_dir()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)s  %(message)s",
        handlers=[logging.StreamHandler(sys.stdout),
                  logging.FileHandler(os.path.join(base, "xml2csv.log"), encoding="utf-8")],
    )
    ensure_config_files(base)
    cfg = load_cfg(base)
    header_template = load_header_template(os.path.join(base, "header_template.csv"))

    once = "--once" in sys.argv[1:]
    logging.info("监控目录: %s | 输出目录: %s | 间隔: %ss",
                 cfg["watch_dir"], cfg["output_dir"], cfg["poll_seconds"])
    logging.info("总表: %s (%s)", cfg["master"]["file"],
                 "启用" if cfg["master"]["enabled"] else "停用")

    if not os.path.isdir(cfg["watch_dir"]):
        logging.error("监控目录不存在: %s (请在 config.ini 中修改 watch_dir)", cfg["watch_dir"])
        if getattr(sys, "frozen", False):
            input("按回车退出...")
        return

    seen = set()
    def scan():
        for name in sorted(os.listdir(cfg["watch_dir"])):
            if not name.lower().endswith(".xml"):
                continue
            full = os.path.join(cfg["watch_dir"], name)
            if full in seen:
                continue
            if file_stable(full):
                seen.add(full)
                process_file(full, cfg, header_template)

    scan()
    if once:
        logging.info("一次性转换完成。")
        return
    logging.info("开始持续监控(Ctrl+C 退出)...")
    try:
        while True:
            time.sleep(cfg["poll_seconds"])
            scan()
    except KeyboardInterrupt:
        logging.info("已停止。")


if __name__ == "__main__":
    main()
