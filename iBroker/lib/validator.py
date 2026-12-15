"""
数据校验相关逻辑封装

@created 2020-3-18
"""
import importlib
import re

from . import common
from .exception import LogicException, EC_DATA_INVALID, EC_INNER_ERR


def chk_string(data: any) -> bool:
    """
    判断某个数据是否为字符串类型, 同时也兼容int/float类型的判断
    :param data:
    :return:
    """
    if isinstance(data, (str, float, int)):
        return True
    else:
        return False


def chk_int(data: any) -> bool:
    """
    判断某个数据是否为int数值类型
    :param data:
    :return:
    """
    if isinstance(data, (str, float, int)):
        data = str(data)
        result = re.match(r'^[\-\+]?\d+$', data)
        if result is None:
            return False
        else:
            return True
    else:
        return False


def chk_float(data: any) -> bool:
    """
    判断某个数据是否为float类型
    :param data:
    :return:
    """
    if isinstance(data, (str, float, int)):
        data = str(data)
        result = re.match(r'^[\-\+]?\d+(\.?\d+)?$', data)
        if result is None:
            return False
        else:
            return True
    else:
        return False


def chk_list(data: any) -> bool:
    """
    某判断某个数据类型是否为列表类型, 其实本质上还是string类型, 只是列表的形式使用分号 ; 隔开
    :param data:
    :return:
    """
    return chk_string(data)


def chk_json(data: any) -> bool:
    """
    检查某个数据是否为JSON类型, 如果是非 string/int/float的基本数据结果, 也认为是合法的的JSON类型
    :param data:
    :return:
    """
    if isinstance(data, (str, int, float)):
        data = str(data)
        if data.startswith("{") and data.endswith("}"):
            # 认为是JSON数据
            return True
        if data.startswith("[") and data.endswith("]"):
            # 认为是JSON数据
            return True

        return False
    else:
        return True


def chk_any(data: any) -> bool:
    """
    不定义具体的数据类型，即支持任意的数据类型，所有的类型都通过校验
    :param data:
    :return:
    """
    return True


def data_checker(data: dict, rules: list):
    """
    数据合法性校验器， 如果数据校验失败， 抛出异常
    :param data: 待校验的数据， 也就是接口中传入的Data字段的内容
    :param rules: 校验规则， 对应API接口定义实现中的 struct in_data中的内容
    :return:
    """
    if len(rules) == 0:
        return

    if not isinstance(data, dict):
        LogicException("Data字段数据不合法, 非map数据类型", EC_DATA_INVALID)

    modobj = importlib.import_module(__name__)

    for rule in rules:
        field = rule.get('Field')
        ftype = rule.get('Type')
        name = rule.get('Name', field)
        not_empty = rule.get('NotEmpty', 1)
        validator = rule.get('Validator', {})
        handler = validator.get('Handler', '')
        param = validator.get('Param', '')
        if not_empty == 1:
            # 传入的数据不允许为空
            if field not in data or common.empty(data[field]):
                # 要求不为空的字段没有被传入或传入为空
                _err(name, field, "需要指定并且不允许为空")

        # 数据类型检查
        if field in data:
            val = data[field]
            if not common.empty(val):
                # 指定了数据的前提下, 进行数据类型检查
                funcname = "chk_" + ftype
                if not hasattr(modobj, funcname):
                    _err(name, field, "没有配置对应的数据类型校验器({})".format(funcname), EC_INNER_ERR)

                func = getattr(modobj, funcname)
                if not hasattr(func, '__call__'):
                    _err(name, field, "配置的数据类型校验器({})不是一个可调用的处理逻辑".format(funcname), EC_INNER_ERR)

                if not func(val):
                    _err(name, field, "要求{}数据类型， 实际传入为 {}".format(ftype, val))

                # 指定了数据的前提下， 进行数据的合法性检查
                if len(handler) > 0:
                    funcname = "validator_" + handler
                    if not hasattr(modobj, funcname):
                        _err(name, field, "没有配置对应的数据合法性校验处理器({})".format(funcname), EC_INNER_ERR)

                    func = getattr(modobj, funcname)
                    if not hasattr(func, '__call__'):
                        _err(name, field, "配置的数据合法性校验处理器({})不是一个可调用的逻辑".format(funcname), EC_INNER_ERR)

                    # 查看待调用逻辑的参数个数
                    argcount = func.__code__.co_argcount
                    if argcount == 3 or len(param) == 0:
                        # 只要求一个参数, 或者用户没有提供参数的情况下
                        func(name, field, val)
                    elif argcount == 4:
                        # 要求两个参数， 第二个参数即为用户提供的参数
                        func(name, field, val, param)
                    else:
                        _err(name, field, "配置的数据合法性校验处理器({})实现逻辑不合法，接收参数个数为3-4个，实际要求接收{}个参数".format(funcname, argcount),
                             EC_INNER_ERR)


def validator_range(name: str, field: str, val: str, param: str):
    vlist = common.string_to_list(param)
    if str(val) not in vlist:
        _err(name, field, "指定的值不在合法的范围内({}), 实际值为 {}".format(','.join(vlist), val))


def _err(name: str, field: str, msg: str, code: int = EC_DATA_INVALID):
    raise LogicException("{}({}) {}".format(name, field, msg), code)
