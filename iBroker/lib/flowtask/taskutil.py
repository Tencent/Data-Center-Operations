"""
流程任务处理相关工具封装

@created 2020/11/17
"""
from .. import context, exception, mysql, common


def get_task_info() -> dict:
    """
    从上下文中获取流程任务信息体
    :return:
    """
    cxt_data = context.get_context()
    return cxt_data.get("TaskInfo", {})


def get_instance_id() -> str:
    """
    从上下文中获取流程ID
    :return:
    """
    data = get_task_info()
    instance_id = data.get("InstanceId", "")
    if not instance_id:
        raise exception.LogicException("流程InstanceId在上下文中丢失", exception.EC_INNER_ERR)
    return instance_id


def get_safe_instance_id() -> str:
    """
    尝试从上下文中获取流程ID，如果流程ID不存在，则返回空
    """
    data = get_task_info()
    return data.get("InstanceId", "")


def get_parent_instance_id() -> str:
    """
    如果当前流程为子流程，调用该函数可以获取父流程的实例ID；如果当前流程非子流程，则返回空
    :return:
    """
    data = get_task_info()
    return data.get("ParentInstanceId", "")


def get_parent_task_id() -> str:
    """
    如果当前流程为子流程，调用该函数可以获取生成该子流程的父流程所对应的任务ID；如果当前流程非子流程，则返回空
    :return:
    """
    data = get_task_info()
    return data.get("ParentTaskId", "")


def get_task_id() -> str:
    """
    从上下文中获取流程任务ID
    :return:
    """
    data = get_task_info()
    task_id = data.get("TaskId", "")
    if not task_id:
        raise exception.LogicException("流程TaskId在上下文中丢失", exception.EC_INNER_ERR)
    return task_id


def get_svc_key() -> str:
    """
    从上下文中获取流程引擎标识
    :return:
    """
    # SvcKey
    data = get_task_info()
    return data.get("SvcKey", "")


def get_variables() -> dict:
    """
    获取当前任务所有相关的流程变量
    """
    data = get_task_info()
    return data.get("Variables", {})


def set_kv(key: str, value: str):
    """
    该函数仅限于任务处理逻辑
    在任务处理过程中，设置key-value值，该key仅与当前任务绑定，即作用域仅为当前任务
    任务范围内key-value存储非常适合需要重复执行的轮询任务，即上一次执行时设置的值，下一次执行时可以获取到
    :param key:
    :param value:
    :return:
    """
    # 定位当前任务ID
    task_id = get_task_id()

    inserted = {
        "TaskId": task_id,
        "DataKey": key,
        "DataValue": value,
        "CreateTime": common.nowtime(),
    }

    db = mysql.new_mysql_nbroker()
    db.insert_on_duplicate_key_update("flow_task_kv_store", inserted)


def get_kv(key: str) -> str:
    """
    该函数仅限于任务处理逻辑
    获取当前任务作用域范围内的key所对应的值，如果值不存在，则返回 空串
    :param key:
    :return:
    """
    # 定位当前任务ID
    task_id = get_task_id()

    db = mysql.new_mysql_nbroker()
    info = db.get_dictionary("flow_task_kv_store", ["DataValue"], {"TaskId": task_id, "DataKey": key})
    if info:
        return info.get("DataValue", "")
    return ""
