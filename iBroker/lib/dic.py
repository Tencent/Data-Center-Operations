"""
    安全的字典类型操作封装

    @created 2019-11-4
"""
from . import exception
from . import common
from .exception import LogicException, EC_DATA_LOST


def get(dicobj: dict, key: str, default=None, errmsg: str = ""):
    """
    获取一个字典数据中的key所对应的值
    :param dicobj:
    :param key:
    :param default: 如果存不存在,返回该默认值
    :param errmsg:  如果存不存在,则以该信息封装异常抛出
    :return:
    """
    if key in dicobj and not common.empty(dicobj[key]):
        return dicobj[key]
    else:
        if len(errmsg) > 0:
            # key不存在, 抛出异常
            raise LogicException(errmsg, EC_DATA_LOST)
        else:
            return default


def getpath(dicobj: dict, keypath: str, default=None, errmsg: str = ""):
    """
    获取某一个字典数据中的某一个层级的数据值
    :param dicobj:
    :param keypath: key路径，格式如 a.b.c
    :param default:
    :param errmsg: 如果指定，当获取失败时，则抛出异常
    :return:
    """
    if not isinstance(dicobj, dict):
        # 目标数据不是一个字典类型
        if errmsg:
            _raise_err(errmsg, keypath)
        else:
            return default
    keylist = str(keypath).split(".")
    if len(keylist) == 0:
        # key path没有指定时
        raise exception.LogicException("keypath not specified in dic.getpath function", exception.EC_INNER_ERR)

    targe_val = dicobj
    for k in keylist:
        if k in targe_val:
            targe_val = targe_val[k]
        else:
            if errmsg:
                _raise_err(errmsg, keypath)
            else:
                return default

    # 非空判断
    if common.empty(targe_val) and errmsg:
        _raise_err(errmsg, keypath)

    return targe_val


def _raise_err(errmsg: str, keypath: str):
    raise exception.LogicException(errmsg + ", {} not found.".format(keypath), exception.EC_DATA_INVALID)
