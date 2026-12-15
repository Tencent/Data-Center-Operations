"""
环境相关的逻辑封装

@created 2021-12-23
"""
import os

__ANT_FRAMEWORK: bool = False


def is_tke_nbroker() -> bool:
    """
    当前环境是否为nbroker的tke环境
    :return:
    """
    if os.getenv("PROJECTFLAG", ""):
        return True
    else:
        return False


def is_ant_framework() -> bool:
    """
    判断当前环境是否在使用ant框架
    :return:
    """
    return __ANT_FRAMEWORK


def set_ant_framework(flag: bool):
    """
    根据Flag入参设置当前环境是否在使用ant框架
    :param: flag:bool
    :return:
    """
    global __ANT_FRAMEWORK
    __ANT_FRAMEWORK = flag
