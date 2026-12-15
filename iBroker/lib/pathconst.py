"""
    定义一系列的路径常量

    @created 2019-11-1
"""

import os.path

# 目录分隔符
DS = os.path.sep

# 项目根目录
ROOT_DIR = os.path.abspath(os.path.curdir)

# 配置目录
CONFIG_DIR = ROOT_DIR + DS + "configs"

# var可写入数据统一目录，可设置为 0777 权限, 云函数SCF唯一可写入的目录为 /tmp
VAR_DIR = ROOT_DIR + DS + "var"
if '/var/user' in ROOT_DIR:
    # 说明是云函数环境
    VAR_DIR = "/tmp"

# 缓存目录
CACHE_DIR = VAR_DIR + DS + "cache"
if not os.path.exists(CACHE_DIR):
    os.makedirs(CACHE_DIR, 0o777, True)

# 日志目录
LOG_DIR = VAR_DIR + DS + "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR, 0o777, True)

# 临时文件目录
TMEP_DIR = VAR_DIR + DS + "temp"
if not os.path.exists(TMEP_DIR):
    os.makedirs(TMEP_DIR, 0o777, True)
