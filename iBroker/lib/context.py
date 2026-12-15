"""
同一个线程内处理逻辑的上下文跟踪

@created 2020-5-26
"""
import copy
import threading

from . import common

# 定义上下文存储栈
_context_stack = {}

# 存取_contextStack时保证线程安全
_rwlock = threading.Lock()


def build_context(extend_data: dict = None, unique_id: str = "", trace_id: str = "", follow_from: str = ""):
    """
    构建线程上下文环境
    :param extend_data: 需要写入到上下文环境的额外自定义数据
    :param unique_id: 支持显式传入上下文ID，如果不传入，默认生成一个uuid
    :param trace_id: 全链路日志跟踪ID
    :param follow_from: 请求来源，即上游调用系统标识
    :return:
    """
    thread_id = common.get_current_thread_id()
    if not unique_id:
        unique_id = common.get_unique_id()

    if not trace_id:
        trace_id = unique_id

    _rwlock.acquire()
    if thread_id not in _context_stack:
        _context_stack[thread_id] = {
            "Id": unique_id,
            "TraceId": trace_id,
            "FollowFrom": follow_from,
        }
    if extend_data:
        for key, val in extend_data.items():
            _context_stack[thread_id][key] = val
    _rwlock.release()


def build_context_by_parent(parent_thread_id: int):
    """
    通过父线程ID所关联的上下文信息，构建当前线程的上下文环境
    :param parent_thread_id:
    :return:
    """
    data = _get_context_by_thread_id(parent_thread_id)
    thread_id = common.get_current_thread_id()

    # 操作全局变量加锁
    _rwlock.acquire()
    _context_stack[thread_id] = data
    _rwlock.release()


def set_context_extend_data(extend_data: dict):
    """
    将额外的数据设置到上下文环境中
    :param extend_data:
    :return:
    """
    thread_id = common.get_current_thread_id()

    _rwlock.acquire()
    if thread_id not in _context_stack:
        _context_stack[thread_id] = {
            "Id": common.get_unique_id(),
        }

    if extend_data:
        for key, val in extend_data.items():
            _context_stack[thread_id][key] = val
    _rwlock.release()


def remove_context():
    """
    移除当前线程的上下文环境，避免内存泄漏
    :return:
    """
    thread_id = common.get_current_thread_id()
    _rwlock.acquire()
    if thread_id in _context_stack:
        del _context_stack[thread_id]
    _rwlock.release()


def remove_context_according_id(coroutine_id: int):
    """
    用于协程超时终止时使用，终止协程的同时，删除监控字典中相应协程的信息
    移除当前线程的上下文环境，避免内存泄漏
    :return:
    """
    _rwlock.acquire()
    if coroutine_id in _context_stack:
        del _context_stack[coroutine_id]
    _rwlock.release()


def get_context() -> dict:
    """
    获取当前线程上下文信息
    :return:
    """
    thread_id = common.get_current_thread_id()
    return _get_context_by_thread_id(thread_id)


def get_context_id() -> str:
    """
    获取当前线程上下文环境的唯一标识
    :return:
    """
    data = get_context()
    if 'Id' in data:
        return data['Id']
    return ""


def get_trace_id() -> str:
    """
    获取当前线程上下文环境的TraceId设置
    :return:
    """
    data = get_context()
    if 'TraceId' in data:
        return data['TraceId']
    return ""


def get_follow_from() -> str:
    """
    获取当前线程上文环境的FollowFrom设置
    :return:
    """
    data = get_context()
    if 'FollowFrom' in data:
        return data['FollowFrom']
    return ""


def get_context_by_key(key: str, default_val=None):
    """
    获取上下文所保存的某一个key的值
    :return:
    """
    data = get_context()
    if key in data:
        return data[key]
    return default_val


def get_context_ext_info() -> dict:
    """
    获取通过API请求传入的ExtInfo信息，为一个字典
    :return:
    """
    return get_context_by_key("ExtInfo", dict())


def _get_context_by_thread_id(thread_id: int) -> dict:
    data = {}

    if thread_id in _context_stack:
        # 操作全局对象加锁
        _rwlock.acquire()
        data = copy.deepcopy(_context_stack[thread_id])
        _rwlock.release()

    return data
