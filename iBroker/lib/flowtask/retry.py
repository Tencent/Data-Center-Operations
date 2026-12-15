"""
自定义异常类，可并标识为可重试状态

@created 2020/11/18
"""
from .. import exception


class LogicException(exception.CustomBaseException):
    """业务逻辑异常类"""

    def __init__(self, errmsg: str, errcode: int = exception.EC_DEFAULT_ERR):
        exception.CustomBaseException.__init__(self, errmsg, errcode)
