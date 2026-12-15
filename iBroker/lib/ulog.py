"""
日志写入模块，相当于是logger.py模块的别外，解决与nbroker已有的logger日志模块之间的冲突

@created 2020/8/15
"""

from . import logger
from . import config


def console(log_type: str, message: str, is_trace_stack: bool = False):
    """
    日志信息打印到控制台，而不是输入到ES日志系统中
    :param log_type:
    :param message:
    :param is_trace_stack:
    :return:
    """
    logger.log(log_type, message, is_trace_stack)


def info(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统信息日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    logger.u_log_system_info(content, title, is_add_trace_stack)


def error(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统错误日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    if config.is_devcloud():
        print("【系统DEBUG日志】", content)
    logger.u_log_system_error(content, title, is_add_trace_stack)


def warn(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统警告日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    if config.is_devcloud():
        print("【系统警告日志】", content)
    logger.u_log_system_warn(content, title, is_add_trace_stack)


def debug(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统DEBUG日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    if config.is_devcloud():
        print("【系统DEBUG日志】", content)
    logger.u_log_system_debug(content, title, is_add_trace_stack)


def log(content: str, is_add_trace_stack=False):
    """
    用户自定义log
    :param content: 日志内容
    :param is_add_trace_stack: 是否打印异常
    :return:
    """
    logger.u_log_customize(content, "user", is_add_trace_stack=is_add_trace_stack)


def api_access(receive: dict, response: dict, lasting: float, rec_header_info: dict = None, req_id: str = ""):
    """
    开放API服务日志
    :param receive:
    :param response:
    :param lasting: 单位 s
    :param rec_header_info:
    :param req_id: 请求ID，比如云函数的 context.get("request_id", "")
    :return:
    """
    logger.u_log_api_access(receive, response, lasting, rec_header_info, req_id)


def api_requests(title: str, request_data: str, response_data: str, rec_header: str, is_fault: int,
                 ret_code: int, status_code: int, lasting: float, url: str, system_name: str,
                 req_header=None,
                 status_message: str = "", method: str = "", append_fields: dict = None):
    """
    调用外部API请求日志
    :param title:
    :param request_data:
    :param response_data:
    :param rec_header:
    :param is_fault: 请求是否出错
    :param ret_code: 业务处理状态码
    :param status_code: http 状态码
    :param lasting: 耗时，单位s
    :param url: 请求url
    :param system_name: 系统名称
    :param req_header: 请求头部
    :param status_message: http 响应消息
    :param method:
    :param append_fields: 附加字段信息
    :return:
    """
    logger.u_log_api_requests(title, request_data, response_data, rec_header, is_fault, ret_code, status_code,
                              lasting, url, system_name, req_header, status_message, method,
                              append_fields=append_fields)


def sql_query(sql: str, err_msg: str, lasting: float):
    """
    数据库操作日志
    :param sql:
    :param err_msg:
    :param lasting: 耗时，单位 s
    :return:
    """
    logger.u_log_sql_query(sql, err_msg, lasting)
