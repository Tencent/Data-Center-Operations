"""
外部http接口请求基础封装

@created 2020-5-27
"""
import time

from requests import HTTPError

import requests

from . import common, exception, config, logger, message, ulog, context


def post(title: str, system_name: str, url: str, postdata: str = "", append_header: dict = None,
         timeout: int = 20, is_json_expected: bool = True, ret_code_callback=None,
         is_alarm: bool = True, retry_num: int = 0, **kwargs):
    """
    发起POST请求
    :param retry_num:
    :param title:
    :param system_name:
    :param url:
    :param postdata:
    :param append_header:
    :param timeout:
    :param is_json_expected:
    :param ret_code_callback:
    :param is_alarm: 调用外部API失败时是否发送告警，默认告警
    :param kwargs:
    :return:
    """
    return request(title, system_name, "POST", url, postdata, append_header, timeout, is_json_expected,
                   ret_code_callback,
                   is_alarm, retry_num, **kwargs)


def get(title: str, system_name: str, url: str, postdata: str = "", append_header: dict = None,
        timeout: int = 20, is_json_expected: bool = True, ret_code_callback=None,
        is_alarm: bool = True, retry_num: int = 0, query_params: dict = None, **kwargs):
    """
    发起GET请求
    :param retry_num:
    :param title:
    :param system_name:
    :param url:
    :param postdata:
    :param append_header:
    :param timeout:
    :param is_json_expected:
    :param ret_code_callback:
    :param is_alarm: 调用外部API失败时是否发送告警，默认告警
    :param query_params: 字典类型，自动拼接到url上，作为query参数传递
    :param kwargs:
    :return:
    """
    params = []
    if query_params:
        for key, val in query_params.items():
            params.append("{}={}".format(key, val))
        if params:
            url = url + "?{}".format("&".join(params))

    return request(title, system_name, "GET", url, postdata, append_header, timeout, is_json_expected,
                   ret_code_callback,
                   is_alarm, retry_num, **kwargs)


def input(title: str, system_name: str, url: str, postdata: str = "", append_header: dict = None,
          timeout: int = 20, is_json_expected: bool = True, ret_code_callback=None,
          is_alarm: bool = True, retry_num: int = 0, **kwargs):
    """
    发起INPUT请求
    :param retry_num:
    :param title:
    :param system_name:
    :param url:
    :param postdata:
    :param append_header:
    :param timeout:
    :param is_json_expected:
    :param ret_code_callback:
    :param is_alarm: 调用外部API失败时是否发送告警，默认告警
    :param kwargs:
    :return:
    """
    return request(title, system_name, "INPUT", url, postdata, append_header, timeout, is_json_expected,
                   ret_code_callback,
                   is_alarm, retry_num, **kwargs)


def delete(title: str, system_name: str, url: str, postdata: str = "", append_header: dict = None,
           timeout: int = 20, is_json_expected: bool = True, ret_code_callback=None, is_alarm: bool = True,
           retry_num: int = 0, **kwargs):
    """
    发起DELETE请求
    :param retry_num:
    :param title:
    :param system_name:
    :param url:
    :param postdata:
    :param append_header:
    :param timeout:
    :param is_json_expected:
    :param ret_code_callback:
    :param is_alarm: 调用外部API失败时是否发送告警，默认告警
    :param kwargs:
    :return:
    """
    return request(title, system_name, "DELETE", url, postdata, append_header, timeout, is_json_expected,
                   ret_code_callback,
                   is_alarm, retry_num, **kwargs)


def request(title: str, system_name: str, method: str, url: str, postdata: str = "", append_header: dict = None,
            timeout: int = 20, is_json_expected: bool = True, ret_code_callback=None, is_alarm: bool = True,
            retry_num: int = 0, is_conf_req: bool = False, **kwargs):
    """
    对外发起一个http请求出口，相比RawRequest方法，增加日志流水记录的功能
    :param title
    :param system_name
    :param method:
    :param url:
    :param postdata:
    :param append_header:
    :param timeout:
    :param is_json_expected: 接口正式返回是否要求为JSON类型的数据， 默认为是，如果返回的JSON不合法，抛出异常
    :param ret_code_callback: 用于获取业务接口返回码的回调逻辑，原形为 def func_name(resp_data: dict)->(int, str),
                            其中返回的第二个参数为返回的异常信息，如果存在异常信息，则直接抛出异常
    :param is_alarm: 调用外部API失败时是否发送告警，默认告警
    :param retry_num: 重试次数，默认为 0，不重试
    :param is_conf_req: 标记是否请求配置中心的情况，如果请求配置中心，日志记录需要特殊处理，否则导致循环互调
    :param kwargs:
    :return:
    :rtype: requests.Response
    """

    force_max_retry = 2  # 表示重试2次，即一共有3次请求的机会
    force_retry = 0
    retry = 0
    sleep_sec = 2
    while True:
        try:
            retry_memo = ", force_retry({}/{}), user_retry({}/{})".format(
                force_retry, force_max_retry, retry, retry_num)
            return _request(title, system_name, method, url, postdata, append_header, timeout,
                            is_json_expected, ret_code_callback, is_alarm, is_conf_req=is_conf_req,
                            retry_memo=retry_memo, **kwargs)
        except Exception as err:  # pylint: disable=broad-except
            if _need_force_retry(str(err)) and force_retry < force_max_retry:
                force_retry += 1
                time.sleep(sleep_sec)
                continue

            if retry < retry_num:
                retry += 1
                time.sleep(sleep_sec)
                continue
            raise err


def _need_force_retry(errmsg: str) -> bool:
    """
    是否考虑强制重试，当出现连接问题时考虑强制重试
    :param errmsg:
    :return:
    """
    # 报错形式如
    # Max retries exceeded with url: /api (Caused by NewConnectionError('<urllib3.connection.HTTPConnection object
    # at 0x7f8fa2633cc0>: Failed to establish a new connection: [Errno -2] Name or service not known',)
    if not errmsg:
        return False
    if errmsg.find("Failed to establish a new connection") != -1 and errmsg.find("Errno") != -1:
        # 说明可以进行强制重试
        return True
    return False


def _request(title: str, system_name: str, method: str, url: str, postdata: str = "", append_header: dict = None,
             timeout: int = 20, is_json_expected: bool = True, ret_code_callback=None,
             is_alarm: bool = True, is_conf_req: bool = False, retry_memo: str = "", **kwargs):
    # 首先设置TraceId和FollowFrom两个头部字段，FollowFrom以标识当前调用方系统,与raw_request内容重叠，注释停用
    if not append_header:
        append_header = dict()
    # append_header["TraceId"] = context.get_trace_id()
    # append_header["FollowFrom"] = config.get_safe_system_en_name()

    stime = time.time()
    errmsg = ""
    is_fault = 0
    ret_code = 0
    response_data = ""
    resp_headers = ""
    status_code = -1
    reason = ""
    try:
        resp = raw_request(method, url, postdata, append_header, timeout, **kwargs)
        if resp is None:
            raise exception.LogicException("requests.request返回句柄为空", exception.EC_INNER_ERR)
        # 返回信息
        response_data = resp.text

        resp_headers = str(resp.headers)
        status_code = resp.status_code
        reason = resp.reason

        # 检查HTTP状态
        # resp.raise_for_status()
        if is_json_expected:
            ret_result = common.decode_json(resp.text)
            if ret_result is False:
                # 预期返回JSON数据类型，但是返回的数据无法进行正常的JSON解析
                _raise_request_err(system_name,
                                   "the returned data cannot be parsed by json. details:{}".format(resp.text),
                                   is_alarm, url, title, retry_memo=retry_memo)

            # 定位业务逻辑的返回码，以便于日志记录
            if ret_code_callback and hasattr(ret_code_callback, '__call__') \
                    and ret_code_callback.__code__.co_argcount == 1:
                # 通过回调外部注入逻辑，来获取具体的外部接口返回码
                ret_code, logic_err_msg = ret_code_callback(ret_result)
                if not common.empty(logic_err_msg):
                    raise exception.LogicException(
                        "[{}]{}, ErrCode: {}, RequestUrl: {}".format(system_name, str(logic_err_msg), ret_code, url),
                        exception.EC_OUTER_API_LOGIC_ERR)
        return resp
    except HTTPError as err:
        # 外部接口系统级别请求失败
        errmsg = str(err)
        is_fault = 1
        _raise_request_err(system_name, errmsg, is_alarm, url, title, retry_memo=retry_memo)
    except exception.LogicException as err:
        # is_fault = 1
        raise err
    except Exception as err:  # pylint: disable=broad-except
        errmsg = str(err)
        is_fault = 1
        _raise_request_err(system_name, errmsg, is_alarm, url, title, retry_memo=retry_memo)
    finally:
        # 记录访问日志
        if errmsg:
            errmsg += retry_memo
        if errmsg and not response_data:
            response_data = errmsg
        logger.u_log_api_requests(title, postdata, response_data, resp_headers, is_fault, ret_code, status_code,
                                  common.diff_now_before_time(stime), url, system_name, append_header, reason,
                                  method, is_conf_req=is_conf_req, errmsg=errmsg, **kwargs)


def raw_request(method: str, url: str, postdata: str = "", append_header: dict = None,
                timeout: int = 20, **kwargs):
    """
    对外发起一个http请求统一出口，仅是请求，无日志流水记录
    :param method:
    :param url:
    :param postdata:
    :param append_header:
    :param timeout:
    :param kwargs:
    :return: :class:`Response <Response>` object
    :rtype: requests.Response
    """
    trace_info = context.get_trace_id()
    # 如果为空，说明不是在流程中发起的请求，而是本地直接调用curl进行请求调试，为了避免form类请求，如果请求头有''，可能会报错
    if not trace_info:
        trace_info = "local-direct-request-debug"
    header = {
        "Content-Type": "application/json",
        "TraceId": trace_info,
        "FollowFrom": config.get_safe_system_en_name(),
    }

    if not common.empty(append_header):
        # 附加额个的请求http header
        for key, val in append_header.items():
            header[key] = val
    # 开始请求时间点
    stime = time.time()
    resp = requests.request(method.upper(), url, data=postdata, headers=header, timeout=timeout, **kwargs)
    exptime = common.diff_now_before_time(stime)
    if exptime > 2:
        ulog.console("WARN", "access {}, consume time: {}s".format(url, exptime))
    return resp


def _raise_request_err(system_name: str, errmsg: str, is_alarm: bool = True, url: str = "", logtitle: str = "",
                       retry_memo: str = ""):
    """
    抛出接口访问异常(系统级)
    :param system_name
    :param errmsg:
    :param is_alarm 异常是否发送告警
    :param url 接口地址
    :param logtitle 日志标题
    :param retry_memo 重试信息
    :return:
    """
    exc_msg = "[Local:{}:{} -> {}] {}, API URL:{}".format(
        config.system_en_name(),
        config.get_env_flag(),
        system_name, str(errmsg), url)
    if is_alarm:
        title = "Request [{}] API Failed".format(system_name)
        send_msg = "[{}]{}\nTitle:{}\nAPI URL:{}\nLogId:{}".format(
            title, errmsg + retry_memo, logtitle, url, context.get_context_id())
        message.send_system_alarm(title, send_msg)
    raise exception.LogicException(exc_msg, exception.EC_OUTER_API_ERR)
