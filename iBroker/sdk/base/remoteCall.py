# 说明：模块名 / 类常量 / 关键字参数沿用既有 SDK 公开约定，重命名会破坏调用方。
# pylint: disable=invalid-name

import json
import time
import traceback
from datetime import datetime
from urllib3.util.retry import Retry

import requests
from requests.adapters import HTTPAdapter
from iBroker.lib import ulog, common, config
from iBroker.lib import exception
from iBroker.logone import logger
from iBroker.sdk import settings
from iBroker.sdk.task.context import get_context
from iBroker.sdk.cache.redis_module import get_redis_client


def _remote_check_light_signal(obj):
    """红绿灯检查：命中信号时中断当前步骤。"""
    if not settings.SDK_STANDALONE and obj.ctx.instance_id and not obj.EOP_PASS and \
            obj.DEFAULT_METHOD != 'GET':
        signal = get_redis_client().get(obj.ctx.instance_id + ':light_signal')
        if signal:
            signal = signal.decode("utf-8")
            if signal == '1' and obj.ctx.eop_flag == '0':
                raise exception.EopException("收到红绿灯信号，中断该步骤执行")


def _remote_send_request(obj, request_method, endpoint):
    """按 HTTP 方法发起请求，返回异常堆栈文本（无异常时为空串）。"""
    exceptions = ''
    try:
        obj.req_session.headers['FollowFrom'] = config.get_safe_system_en_name()
        if request_method == 'GET':
            obj.resp = obj.req_session.get(endpoint, params=obj.payload, timeout=obj.TIME_OUT)
        elif request_method == 'POST':
            if obj.CONTENT_TYPE == 'application/json':
                obj.resp = obj.req_session.post(endpoint, json=obj.payload, timeout=obj.TIME_OUT)
            else:
                obj.req_session.headers['Content-Type'] = obj.CONTENT_TYPE
                obj.resp = obj.req_session.post(endpoint, data=obj.payload, timeout=obj.TIME_OUT)
        elif request_method == 'DELETE':
            obj.resp = obj.req_session.delete(endpoint, timeout=obj.TIME_OUT)
        elif request_method == 'PUT':
            obj.resp = obj.req_session.put(endpoint, json=obj.payload, timeout=obj.TIME_OUT)
        if obj.resp:
            obj.resp.encoding = 'utf-8'
    except Exception as err:  # pylint: disable=broad-except
        exceptions = traceback.format_exc()
        logger.exception(err)
    return exceptions


def _remote_write_access_log(obj, request_method, endpoint, stime, exceptions):
    """记录一次远程调用的访问日志（等价于原 finally 分支）。"""
    if isinstance(obj.resp, requests.models.Response):
        obj.response_code = str(obj.resp.status_code)
        resp_text = str(obj.resp.text)
    else:
        resp_text = ''
    try:
        request_body = json.dumps(obj.payload)
    except Exception:  # pylint: disable=broad-except
        request_body = str(obj.payload)
    lasting = common.diff_now_before_time(stime)
    json_body = {
        'correlation_id': obj.correlation_id,
        'task_id': obj.ctx.task_id,
        'header': str(obj.req_session.headers),
        'is_async': obj.IS_ASYNC,
        'result': 'requtst success' if len(resp_text) > 1024 else resp_text,
        'exceptions': exceptions,
        'call_time': lasting,
        'url': endpoint,
        'request_body': request_body,
        'request_method': request_method,
        'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
        'system_name': obj.__class__.__name__,
        'log_name': 'remoteCall'
    }
    logger.info(json_body)
    append_fields = {
        'CorrelationId': obj.correlation_id,
        'TaskId': obj.ctx.task_id,
        'IsAsync': obj.IS_ASYNC,
        'Exceptions': exceptions,
    }
    if isinstance(obj.resp, requests.models.Response):
        ulog.api_requests("notitle", request_body, resp_text, str(obj.resp.headers),
                          0, 0, obj.resp.status_code, lasting, endpoint, obj.__class__.__name__,
                          str(obj.req_session.headers),
                          obj.resp.reason, request_method, append_fields=append_fields)
    else:
        ulog.api_requests("notitle", request_body, resp_text, "no header",
                          0, 0, -1, lasting, endpoint, obj.__class__.__name__,
                          str(obj.req_session.headers),
                          "no reason", request_method, append_fields=append_fields)


def _remote_handle_response(obj):
    """按同步/异步模式整理响应结果。"""
    if isinstance(obj.resp, requests.models.Response):
        if not obj.IS_ASYNC:
            try:
                return obj.resp.json()
            except Exception:  # pylint: disable=broad-except
                return obj.resp.text
        return obj.post_handler(obj.resp.json())
    return None


class RemoteCall:
    """Base class for remote call implementation

    """

    URL_PREFIX = None  #: url prefix for remote system

    DEFAULT_METHOD = 'GET'  #: default request method enum: GET/POST/DELETE/PUT

    CONTENT_TYPE = 'application/json'  #: Content-Type definition

    EXTRA_HEADER = {}  #: Extra Header for call

    RETRY_TIME = 3  #: Retry params

    IS_ASYNC = False  #: Async HTTP request

    ASYNC_TIMEOUT = None  #: Async Timeout, None as no timeout

    EOP_PASS = False

    TIME_OUT = 60  # 接口超时时间

    RETRY_STATUS_LIST = []  # 接口重试状态码列表

    BACKOFF_FACTOR = 0.1  # 接口重试间隔时间

    def __init__(self, call_suffix=''):
        self.ctx = get_context()
        self.payload = {}  # 大多数场景，需要覆盖本变量用于构造自己的参数
        self.req_session = requests.session()
        self.correlation_id = self.ctx.correlation_id
        # 通过改变这个参量，直接可以调用同一个namespace下的多个子方法
        self.call_suffix = call_suffix
        retries = Retry(total=self.RETRY_TIME, backoff_factor=self.BACKOFF_FACTOR,
                        status_forcelist=self.RETRY_STATUS_LIST)
        self.req_session.mount('http://', HTTPAdapter(max_retries=retries))
        self.req_session.mount('https://', HTTPAdapter(max_retries=retries))
        self.resp = None
        self.response_code = '-1'
        # bind kafka instance
        # self.kafka_instance = kafka_instance

        if self.URL_PREFIX:
            logger.debug(self.correlation_id + ' to ' + self.URL_PREFIX)

    def call(self, method=None):
        """
        远程调用基本函数。除非有特殊需求，不建议覆盖本方法
        :param method: 本次使用的method，优先级高于`METHOD`定义
        :return:
        """
        _remote_check_light_signal(self)
        self.auth_generate()
        request_method = method or self.DEFAULT_METHOD
        endpoint = self.URL_PREFIX + self.call_suffix
        logger.info('endpoint:%s  params:%s' % (endpoint, self.payload))
        stime = time.time()
        exceptions = ''
        try:
            exceptions = _remote_send_request(self, request_method, endpoint)
        finally:
            if not settings.SDK_STANDALONE:
                _remote_write_access_log(self, request_method, endpoint, stime, exceptions)
        return _remote_handle_response(self)

    def auth_generate(self):
        """
        Auth体生成函数。默认为空。需要时覆盖本方法。
        只有生成于header或者Basic验证才需要经过此方法，
        如果相关认证参数被嵌入至请求体内，不应该在此处处理
        :return:
        """
        pass

    def post_handler(self, future, timeout=None):
        """
        对于HTTP异步任务，需要根据返回的payload来做进一步的后处理。
        需要后处理的remoteCall，需要将后处理方法实现在此处
        :param future: 任务提交后返回的HTTP组成的future data
        :param timeout:
        :return:
        """
        pass
