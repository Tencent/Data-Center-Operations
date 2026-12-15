# -*- coding: utf-8 -*-
import importlib
import os
import time
import traceback
from datetime import datetime

from threading import get_ident
from iBroker.lib import discovery, ulog, common
from iBroker.lib import exception, context, config
from iBroker.logone import logger
from iBroker.sdk.task.context import TaskContext
from iBroker.sdk.task.context_data import _CONTEXT_
from iBroker.sdk.third_process.gnetops import judge_ticket_end_by_instance_id
from iBroker.sdk.workflow.workflow import WorkflowDetailService
from iBroker.sdk.workflow.workflow import WorkflowTaskInfoNoRetry
from iBroker.sdk.notification.chatops import ChatOpsSend
os.environ['PYTHONVERBOSE'] = '1'

ALL_BIZ_MODULES = {}


def get_biz_modules():
    global ALL_BIZ_MODULES
    if not ALL_BIZ_MODULES:
        try:
            import biz
            # ALL_BIZ_MODULES = importlib.import_module("biz")
            ALL_BIZ_MODULES = biz
        except Exception:  # pylint: disable=broad-except
            logger.exception(traceback.format_exc())
            quit()  # 退出进程
    return ALL_BIZ_MODULES


get_biz_modules()


def get_service_object(service_name: str):
    """
    通过一个服务名（即类名），在biz包在搜索对应的类，并返回
    :param service_name:
    :return:
    """
    _, class_to_modulepath = discovery.service_discover("biz")
    if service_name not in class_to_modulepath:
        exception.LogicException("service_name({})未定义".format(service_name), exception.EC_DATA_INVALID)
    modulename = class_to_modulepath[service_name]
    mobj = importlib.import_module(modulename)

    if not hasattr(mobj, service_name):
        exception.LogicException("service_name({})未定义".format(service_name), exception.EC_DATA_INVALID)

    return getattr(mobj, service_name)


def handler_err(service_cls, exc):
    interceptors = []
    if hasattr(service_cls, 'EXC_INTERCEPTORS'):
        interceptors = getattr(service_cls, 'EXC_INTERCEPTORS')
    else:
        from iBroker.sdk import interceptor
        interceptors = [interceptor.common_abnormal_interceptor]
    try:
        for interceptor in interceptors:
            if interceptor(exc):
                # 如果拦截器返回了任何一次True，那么后面的拦截器都不用再运行
                break
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception('service_cls:%s interceptor:%s exc:%s' % (service_cls, interceptors, exc))


def cycle_check_task_id(task_id):
    """
    轮询flowable，获取task_id是否达到可执行的状态
    """

    try:
        # 判空
        if not task_id:
            return False

        interval_str = config.get_config_string("async_by_flowable_interval")
        interval_list = interval_str.split(";")

        # 开始轮询
        for idx in range(len(interval_list)):
            wait_seconds = int(interval_list[idx])
            if wait_seconds:
                time.sleep(wait_seconds)

            # 查询一次flowable
            res = WorkflowTaskInfoNoRetry(task_id=task_id, exception_raise=False).call()

            # 记录日志
            msg_info = '轮询任务[{}]状态，第{}次查询结果：{}'.format(task_id, str(idx + 1), str(res))
            ulog.info(msg_info, 'cycle_check_task_id')
            logger.info(msg_info)

            # 检查结果
            if res and isinstance(res, dict) and res.get('id'):
                return True

        return False
    except Exception as err:  # pylint: disable=broad-except
        ulog.error("{}\n{}".format(str(err), traceback.format_exc()), 'cycle_check_task_id')
        return False


def check_service_name(instance_id, service_name):
    """
    根据service_name判断是否进行异步轮询
    :param instance_id:
    :param service_name:
    :return:
    """

    try:
        # 校验长度
        if not isinstance(instance_id, str) or len(instance_id) != len("2f44108b-f36c-11ec-8e83-d209c32a2faf"):
            return False

        service_names = config.get_config_string('service_name_async_whitelist')
        if service_name and service_names and service_name in service_names.split(";"):
            return True

        return False
    except Exception as err:  # pylint: disable=broad-except
        ulog.error("{}\n{}".format(str(err), traceback.format_exc()), 'check_service_name')
        return False


def run_task_after_check(task_info, service_ins, method_name, func_info):
    """
    异步方式执行任务：
        只有轮询task_id可执行时，才执行任务；
        达到轮询次数仍不可执行，则认为该task_id已被flowable回滚；
    """

    # 获取任务ID
    task_id = task_info.get("TaskId", 0)

    # 开始时间
    start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 轮询flowable
    is_task_ready = cycle_check_task_id(task_id)

    # 结束时间
    end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 检查轮询结果
    if not is_task_ready:
        # 消息通知
        message = "{}结束轮询后，任务{}在flowable仍未就绪，未执行，请检查前面节点是否发生了乐观锁（轮询时间{}～{}）".format(
            str(task_info), task_id, start_time, end_time)
        ChatOpsSend("", message, "text", "single").call()

        # 记录日志
        ulog.warn(message, "run_task_after_check")

        return {
            "task_id": task_id,
            "err_info": "task_id is invalid in flowable during {} to {}".format(start_time, end_time)
        }

    # 调用具体的业务逻辑
    method = getattr(service_ins, method_name)
    args = func_info.get('args', [])
    kwargs = func_info.get('kwargs', {})

    return method(*args, **kwargs)


def run_task_woker(reqdata: dict, headers: dict):
    """
    调口调用逻辑执行总入口
    :param reqdata: 用户请求数据
    :param headers: HTTP请求头信息
    :return:
    """

    # 时间起点
    stime = time.time()

    ctx = reqdata.get('context', {})
    cor_id = ctx.get("correlation_id", "")

    trace_id = ""
    follow_from = ""
    if headers and isinstance(headers, dict):
        trace_id = headers.get("TraceId", "")
        follow_from = headers.get("FollowFrom", "")

    # 添加上下文环境，主要用于日志跟踪，以及会话内上下文数据共享
    # 考虑上下文ID复用correlation_id的值以及TraceId承继
    context.build_context(unique_id=cor_id, trace_id=trace_id, follow_from=follow_from)

    # 返回数据格式
    retval = {
        "code": 0,
        "exc_info": "",
        "result": None,
        "call_stack": "",
        'system_name': 'proxy',
    }

    func_info = {
        'service_name': ctx.get('service_name', ''),
        'method_name': ctx.get('method_name', ''),
        'kwargs': reqdata.get('args', {}),
    }

    # 初始化上下文信息
    service_name = func_info.get('service_name')
    method_name = func_info.get('method_name')
    task_ctx = TaskContext(service_name, method_name, req_ctx=ctx)

    # 获取协程ID（绿色线程ID）
    co_ident = get_ident()

    # 设置流程信息上下文环境
    _CONTEXT_[co_ident] = task_ctx

    # 将流程实例设置到环境的上下文中，便于lib/sdk/tnc.py中的检查逻辑感知流程任务的运行环境
    task_info = {
        "InstanceId": task_ctx.instance_id,
        "TaskId": task_ctx.task_id,
    }
    context.set_context_extend_data({
        "TaskInfo": task_info,
    })

    retval['req_id'] = task_ctx.correlation_id
    reqdata['system_name'] = 'proxy'
    logger.info(reqdata)

    try:
        if not service_name:
            logger.info('服务名称不能为空:' + str(reqdata))
        else:
            # task_ctx.work_base_log(reqdata)
            # 这里抛出的所有异常给到最外层逻辑run_task中统一处理
            global ALL_BIZ_MODULES
            service_cls = getattr(ALL_BIZ_MODULES, service_name)
            service_ins = service_cls()
            logger.info('开始执行服务:{} 方法:{}'.format(service_name, method_name))

            # 检查循环任务
            instance_id = ctx.get("instanceId", "")
            if ctx.get("request_type", "") == "cycle_task" and \
                    judge_ticket_end_by_instance_id(instance_id):
                retval["result"] = {"success": True, "data": {"info": "ticket status id end"}}

            # 检查异步执行任务
            elif ctx.get("request_type", "") == "async_by_flowable" or \
                    check_service_name(instance_id, ctx.get("service_name")):
                retval["result"] = run_task_after_check(task_info, service_ins, method_name, func_info)

            # 正常同步执行任务
            else:
                method = getattr(service_ins, method_name)
                args = func_info.get('args', [])
                kwargs = func_info.get('kwargs', {})
                # 调用具体的业务逻辑
                retval["result"] = method(*args, **kwargs)

            logger.info('结束执行服务:{} 方法:{}'.format(service_name, method_name))
    except exception.LogicException as err:
        retval["code"] = err.get_code()
        retval["exc_info"] = err.get_message()
        logger.exception(err)
        service_cls = getattr(get_biz_modules(), service_name)
        handler_err(service_cls, err)
    except exception.EopException as err:
        retval["code"] = err.get_code()
        retval["exc_info"] = err.get_message()
        logger.exception(err)
    except Exception as err:  # pylint: disable=broad-except
        retval["code"] = 500
        retval["exc_info"] = str(err)
        retval["call_stack"] = traceback.format_exc()
        logger.exception(err)
        service_cls = getattr(get_biz_modules(), service_name)
        handler_err(service_cls, err)
    finally:
        if retval.get("code") != 0:
            WorkflowDetailService().add_kv_table('运行出现错误', {
                'code': retval.get("code"),
                'exc_info': retval.get("exc_info"),
                'traceback': retval.get("call_stack"),
                'req_id': task_ctx.correlation_id,
            })
    try:
        # 记录开放API访问日志
        ulog.api_access(reqdata, retval, common.diff_now_before_time(stime), dict(headers))
    except Exception as exc:  # pylint: disable=broad-except
        # 忽略掉因日志记录抛出的所有异常
        logger.info('open api ulog upload failed：{}'.format(str(exc)))
        pass

    # 移除上下文环境数据，避免内存漏洞
    context.remove_context()

    # 移除 _CONTEXT_ 中的上下文环境信息
    if co_ident in _CONTEXT_:
        del _CONTEXT_[co_ident]

    return retval


if __name__ == '__main__':
    data = {
        'args': {},
        'context':
            {
                'instanceId': 'e3b07eb2-1ce7-11eb-99af-c6ccfefb836b',
                'method_name': 'check_ndb_data',
                'service_name': 'DataReday',
                'taskId': 'eeb4ee54-1ce7-11eb-99af-c6ccfefb836b',
                'correlation_id': 'b4a77d60-6c96-4cce-82ce-19548a9cf1ef'
            },
        'system_name': 'proxy'
    }
    run_task_woker(data, {})
