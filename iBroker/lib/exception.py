"""
    自定义业务异常

    @created 2019-11-2
"""

import inspect

# 一系列的错误码常量定义

EC_DEFAULT_ERR = 1

EC_NO_OPERATION = 201

EC_JSON_INVALID = 400
EC_ACCESS_DENIED = 401
EC_ACCESS_EXCEED = 402
EC_DATA_INVALID = 403
EC_DATA_LOST = 405
EC_DATA_DUPLICATE = 406

EC_DICT_KEY_NOT_EXIST = 450

EC_INNER_ERR = 500
EC_DB_ERR = 501
EC_OUTER_API_ERR = 502  # 外部接口请求系统级异常
EC_OUTER_API_LOGIC_ERR = 5020  # 外部接口请求逻辑级异常
EC_OUTER_API_SYNC_TIMEOUT = 5021  # 同步调用外部接口超时
EC_EOP_SIGNAL = 599


class CustomBaseException(Exception):
    """自定义标准基础异常类, 所有其它自定义类均继承该类"""

    def __init__(self, errmsg: str, errcode: int = EC_DEFAULT_ERR):
        self.args = (errmsg, errcode)
        self.__errmsg = errmsg
        self.__errcode = errcode

    def get_message(self) -> str:
        """获取错误信息"""
        return self.__errmsg

    def get_code(self) -> int:
        """获取错误代码"""
        return self.__errcode


class LogicException(CustomBaseException):
    """业务逻辑异常类"""

    def __init__(self, errmsg: str, errcode: int = EC_DEFAULT_ERR):
        CustomBaseException.__init__(self, errmsg, errcode)


class DBException(CustomBaseException):
    """数据库异常类"""

    def __init__(self, errmsg: str, errcode: int = EC_DB_ERR):
        CustomBaseException.__init__(self, errmsg, errcode)


class FuncArgsException(CustomBaseException):
    def __init__(self, func_arg_name: str, func_arg_value):
        """函数传参非法异常"""

        # 定位抛出异常的源函数名称
        raw_func_name = inspect.stack()[1][3]
        errmsg = "Call function: {}, ArgName: `{}`, ArgValue: `{}`, is invalid.".format(raw_func_name, func_arg_name,
                                                                                        func_arg_value)
        errcode = EC_DEFAULT_ERR
        CustomBaseException.__init__(self, errmsg, errcode)


class EopException(CustomBaseException):

    def __init__(self, errmsg: str, errcode: int = EC_EOP_SIGNAL):
        CustomBaseException.__init__(self, errmsg, errcode)
