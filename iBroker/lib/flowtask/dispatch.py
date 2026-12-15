"""
流程引擎任务处理相关基础逻辑实现

@created 2020/11/17
"""
import json
import threading
import time
from datetime import datetime

from ..flowtask import retdef, retry
from ..sdk import flow
from . import taskutil, statusdef, except_todo
from .. import mysql, context, exception, ulog, common, message, config, logger


def scan_and_execute(system: str, max_execution_timeout: int):
    """
    扫描并执行流程任务逻辑
    :return:
    """
    _log("INFO", "start scan and execute...")
    stime = time.time()

    dbobj = mysql.new_mysql_nbroker()

    # 获取待执行的任务一次只获取10个任务进行执行
    # 这样处理的原因是可以让云函数启动更多的实例的处理任务
    datalist = dbobj.get_list("flow_tasks", ["Id", "InstanceId", "TaskId", "ParentInstanceId", "ParentTaskId",
                                             "System", "ServiceName", "MethodName", "Args", "Status",
                                             "RetryTimes", "SvcKey"],
                              {"Status": [statusdef.WAIT, statusdef.ERROR], "System": system}, "", "0, 10")
    if not datalist:
        # 不存在需要执行的任务
        _log("INFO", "find tasks 0, and wait for next execution")
        return 0

    _log("INFO", "find tasks {}".format(len(datalist)))

    execute_task_num = 0
    tasks = []
    for itm in datalist:
        itm = dict(itm)
        if not _set_run_status(itm.get("Id"), ori_status=itm.get("Status")):
            continue
        execute_task_num = execute_task_num + 1
        tasks.append(ExecuteTask(itm))

    _log("INFO", "successfully locked tasks {}".format(len(tasks)))

    for task in tasks:
        task.start()

    for task in tasks:
        # 任务执行等待多少秒超时
        if int(max_execution_timeout) > 0:
            task.join(int(max_execution_timeout))
        else:
            task.join()

    _log("INFO", "scan and execution end, consume time {}s".format(round(time.time() - stime)))
    return execute_task_num


class ExecuteTask(threading.Thread):
    """
    使用多线程的方式来执行任务
    """

    def __init__(self, data: dict):
        threading.Thread.__init__(self)
        self.data = data

    def run(self) -> None:
        # 暂停10ms，以避免线程标识一样的情况出现
        time.sleep(0.01)

        # 记录执行开始时间点
        stime = time.time()

        data = self.data

        # 定位逻辑动态调用的相关数据
        service_name = data.get("ServiceName", "")
        method_name = data.get("MethodName", "")
        args_str = data.get("Args", "")

        # InstanceId
        instance_id = data.get("InstanceId")

        # TaskId
        task_id = data.get("TaskId")

        # record task start time
        data["task_start_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        module_path = "com.flowbiz." + service_name

        record_id = data.get("Id", 0)
        err_code = 0
        err_msg = ""
        result = ""

        try:
            # 设置上下文信息
            context.build_context({
                "TaskInfo": data,
            }, unique_id="flowbiz-{}".format(task_id))

            # 根跟踪线程的上下文环境，并将任务信息设置到上下文环境中
            # 获取流程全量的流程变量，放入Variables变量中
            data["Variables"] = flow.get_variables(instance_id),  # 设置流程变量

            # 默认结果状态
            result_status = statusdef.FINISHED

            # 检查任务的有效性，以及补全相关信息
            if not _check_task(record_id, task_id, stime):
                context.remove_context()
                return None
            # 优先写入本次执行的LogId到任务表中
            _set_log_id(record_id)

            # 生成动态调用函数
            func = common.get_callable_func(module_path, method_name)

            # 准备入参数据
            args = []
            kwargs = {}
            if args_str:
                kwargs = json.loads(args_str)

            # 执行动态调用，正式开始任务逻辑处理
            result = func(*args, **kwargs)

            if result == retdef.CONTINUE:
                # 考虑重试，不需要提交流程，状态重置为 等待执行
                result_status = statusdef.WAIT
            else:
                # 提交流程任务
                flow_vars = {}
                if result and isinstance(result, dict):
                    flow_vars = result
                try:
                    flow.complete_task(task_id, flow_vars)
                    _log("INFO", "complete task id = {}".format(task_id))
                except exception.LogicException as err:
                    err_code = err.get_code()
                    if err_code == 404:
                        # 说明任务已完成，设置结束
                        err_msg = err.get_message()
                    else:
                        # 继续抛出异常
                        raise err

        except retry.LogicException as err:
            err_msg = err.get_message()
            err_code = err.get_code()
            result_status = statusdef.ERROR

            # 记录错误日志
            _log("ERR", err_msg, True)

        except exception.LogicException as err:
            err_msg = err.get_message()
            err_code = err.get_code()
            result_status = statusdef.FATAL

            # 记录错误日志
            _log("ERR", err_msg, True)

            # 生成异常待办
            except_todo.create_except_todo_task(instance_id, task_id, err_msg)

        except Exception as err:  # pylint: disable=broad-except
            # 工具调用执行异常
            err_code = 500
            err_msg = str(err)

            # 记录错误日志
            _log("ERR", err_msg, True)

            # 如果抛出非自定义的LogicException异常，说明是预期之外的异常，一律使用FATAL状态，不再重试
            result_status = statusdef.FATAL

            # 发送异常告警
            show_msg = err_msg + "\nTrace Stack:\n" + common.get_trace_stack()
            message.send_system_alarm("flowbiz执行异常告警", show_msg)

            # 生成异常待办
            except_todo.create_except_todo_task(instance_id, task_id, show_msg)

        # 记录错误日志以及跟踪栈
        if len(err_msg) > 0:
            if config.get_env_flag(False) == "dev":
                # 对于本地调式环境，打印日志到控制吧
                ulog.console("ERR", err_msg, is_trace_stack=True)

        # 记录结果状态
        # 异常处理
        try:
            _set_non_run_status(record_id, result_status, stime, result, err_code, err_msg)
        except Exception as err:  # pylint: disable=broad-except
            ulog.error(str(err))
            message.send_system_alarm("flowbiz执行异常", "Task状态更新失败，详情：" + str(err))

        # 删除上下文环境数据，避免内存漏泄
        context.remove_context()
        return None


def _check_task(record_id: int, task_id: str, stime: float) -> bool:
    """
    检查任务的有效性，并且尝试补全流程名称以及任务名称
    :param record_id:
    :param task_id:
    :param stime:
    :return:
    """
    result_status = statusdef.FINISHED
    try:
        # 检查待处理的任务是否是流程运行中状态
        if flow.is_task_end(task_id):
            # 说明流程已经结束，设置结束
            _set_non_run_status(record_id, result_status, stime, "", 404, "任务已结束，跳过处理")
            return False
    except exception.LogicException as err:
        if err.get_code() == 404:
            # 说明流程任务不存在
            _set_non_run_status(record_id, result_status, stime, "",
                                404, "任务ID({})不存在，跳过处理".format(task_id))
            return False
    return True


def _set_run_status(record_id: int, ori_status: str) -> bool:
    """
    尝试将某个任务从某个指定状态设置为运行中状态，如果设置成功，则返回True，否则返回False
    返回False的情况：该任务已经被其它任务抢占并执行
    :param record_id:
    :param ori_status:
    :return:
    """
    dbobj = mysql.new_mysql_nbroker()
    updated = {
        "LastRunTime": common.nowtime(),
        "Status": statusdef.RUNNING,
        "LastMainThreadLogId": context.get_context_id(),
    }
    affects = dbobj.update("flow_tasks", updated, {"Id": record_id, "Status": ori_status})
    if affects == 0:
        # 更新语句影响行数为 0，说明更新条件不存在 (记录已被其它线程抢占)
        return False
    return True


def _set_log_id(record_id: int):
    """
    设置某一个任务的LastLogId，用于任务开始执行时首先设置LogId，便于问题定位
    :param record_id:
    :return:
    """
    dbobj = mysql.new_mysql_nbroker()
    updated = {
        "LastLogId": context.get_context_id(),
    }
    dbobj.update("flow_tasks", updated, {"Id": record_id})


def _set_non_run_status(record_id: int, status: str, start_timestamp: float, result, code: int,
                        err_msg: str = "") -> bool:
    """
    将任务从运行状态设置为非运行中状态，此逻辑必须在具体的任务处理线程中执行，需要感知上文文件环境
    可变更的目标状态为 finished / error / fatal / wait (针对循环任务的场景，需要重复设置wait循环执行)
    :param record_id:
    :param status:
    :param start_timestamp: 本次任务开始执行时间，timestamp形式
    :param result: 任务执行返回结果
    :param code: 异常码，如果无异常为0，如果逻辑中抛出异常为非0
    :param err_msg: 错误信息，如果异常码为非0时，存在异常信息
    :return: bool
    """

    if status not in [statusdef.FINISHED, statusdef.ERROR, statusdef.FATAL, statusdef.WAIT]:
        return False

    # 获取上下文的任务信息
    task_info = taskutil.get_task_info()
    retry_times = task_info.get("RetryTimes", 0)

    # 任务完成时间
    finished_time = common.nowtime()

    # 任务持续时间
    consume_secs = round(time.time() - start_timestamp, 3)

    # 定位日志ID
    log_id = context.get_context_id()

    if isinstance(result, (dict, list)):
        # 如果返回结果是dict或list类型，则转换成json形式的数据进行存储
        result = json.dumps(result)

    dbobj = mysql.new_mysql_nbroker()
    updated = {
        "FinishedTime": finished_time,
        "Status": status,
        "ConsumeSecs": consume_secs,
        "RetryTimes": retry_times + 1,
        "LastResult": result,
        "LastCode": code,
        "LastErrMsg": err_msg,
        "LastLogId": log_id,
    }
    affects = dbobj.update("flow_tasks", updated, {"Id": record_id, "Status": statusdef.RUNNING})
    if affects == 0:
        return False

    # 进一步写入任务跟踪表
    inserted = {
        "TaskId": task_info.get("TaskId", ""),
        "StartTime": common.timestamp_to_date(start_timestamp),
        "EndTime": finished_time,
        "ConsumeSecs": consume_secs,
        "Result": result,
        "Code": code,
        "ErrMsg": err_msg,
        "LogId": log_id,
    }
    dbobj.insert("flow_task_trace", inserted)
    return True


def _log(logtype: str, content: str, is_add_trace_stack=False):
    """
    记录flowbiz系统日志
    :param logtype:
    :param content:
    :param is_add_trace_stack:
    :return:
    """
    logger.log(logtype, "[flowbiz]{}".format(content))
    logger.u_log_system(logtype, "flowbiz", content, is_add_trace_stack)
