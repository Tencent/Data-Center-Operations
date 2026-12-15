"""
Flowable接口相关业务逻辑

@created 2020/8/11
"""
import json
import time

from .. import common
from .. import exception
from . import flowgw
from ...sdk.cache import redis_module


def start_process(definition_key: str, process_title: str, variables: dict = None) -> str:
    """
    发起一个流程
    :param definition_key:
    :param process_title: 流程标题
    :param variables: key -value 形式
    :return: 返回流程ID instance_id
    """
    uri = "/runtime/process-instances"
    reqdata = {
        "processDefinitionKey": definition_key,
        "name": process_title,
        "returnVariables": True,
    }
    if variables and isinstance(variables, dict):
        varlist = []
        for k, item in variables.items():
            node = {
                "name": k,
                "value": item,
                "scope": "local",
            }
            if item and isinstance(item, (dict, list)):
                node["type"] = "json"
            varlist.append(node)
        reqdata["variables"] = varlist
    result = request("StartProcess", "POST", uri, reqdata)
    instance_id = result.get("id", "")
    if not instance_id:
        exception.LogicException("start process failed, no instance_id returned", exception.EC_INNER_ERR)
    return instance_id


def complete_task(task_id: str, variables: dict = None) -> dict:
    """
    提交单个流程任务
    :param task_id:
    :param variables:
    :return:
    """
    # 检查任务ID
    _chk_task_id(task_id)

    uri = "/runtime/tasks/{}".format(task_id)
    reqdata = {
        "action": "complete",
    }

    # 整理流程变量
    if variables and isinstance(variables, dict):
        varlist = []
        for key, val in variables.items():
            node = {
                "name": key,
                "value": val,
                "scope": "local"
            }
            if isinstance(val, (dict, list)):
                node["type"] = "json"
            varlist.append(node)
        if varlist:
            reqdata["variables"] = varlist

    result = request("CompleteTask", "POST", uri, reqdata, is_json_expected=False)
    return result


def complete_change_task(instance_id, task_id: str, variables: dict = None) -> dict:
    """
    变更中用到的流转节点方法，需考虑当前是否为暂停状态
    :param instance_id:流程id，主要用于判断当前是否是暂停状态
    :param task_id:
    :param variables:
    :return:
    """
    # 检查任务ID
    _chk_task_id(task_id)

    uri = "/runtime/tasks/{}".format(task_id)
    reqdata = {
        "action": "complete",
    }

    # 整理流程变量
    if variables and isinstance(variables, dict):
        varlist = []
        for key, val in variables.items():
            node = {
                "name": key,
                "value": val,
                "scope": "local"
            }
            if isinstance(val, (dict, list)):
                node["type"] = "json"
            varlist.append(node)
        if varlist:
            reqdata["variables"] = varlist
    result = {}

    # 判断该流程是否处于暂停状态
    pause_flag = get_change_pause_status

    client = redis_module.get_redis_client()

    # 处于暂停状态则记录当前信息到redis
    if pause_flag:
        # 记录当前节点信息到redis
        if client.exists(instance_id + "_pause_list") == 0:
            # 第一个被暂停的节点
            client.set(instance_id + "_pause_list", [task_id], ex=86400 * 3)
        else:
            # 非第一个被暂停的节点，先取出之前的暂停列表，然后更新后重新记录到redis
            cur_pause_list = list(eval(client.get(instance_id + "_pause_list")))
            cur_pause_list.append(task_id)
            client.set(instance_id + "_pause_list", cur_pause_list, ex=86400 * 3)
    # 非暂停状态直接节点往后流转
    else:
        result = request("CompleteTask", "POST", uri, reqdata, is_json_expected=False)

    return result


def get_change_pause_status(instance_id: str):
    """
    判断变更流程是否处于暂停状态
    :param instance_id: 流程id
    :return:
    """
    client = redis_module.get_redis_client()
    return client.exists(instance_id + ":pause_flag") == 1


def get_variables(instance_id: str, keylist: list = None) -> dict:
    """
    获取某个运行中流程的流程变量
    :param instance_id:
    :param keylist:
    :return:
    """

    _chk_instance_id(instance_id)

    if is_instance_end(instance_id):
        # 说明流程已结束
        return get_history_variables(instance_id, keylist)
    else:
        return get_runtime_variables(instance_id, keylist)


def get_runtime_variables(instance_id: str, keylist: list = None):
    """
    获取运行中的流程变量
    :param instance_id:
    :param keylist:
    :return:
    """
    _chk_instance_id(instance_id)

    uri = "/runtime/process-instances/{}/complexvariables".format(instance_id)
    # 成功返回流程变量的key-value
    # {
    #     "next": 7,
    #     "code": 1,
    #     "name_standby": "VA-STL-101-B27-CE6856THI-LA-01",
    #     "parent_task_id": "9abf290f-94fc-11ea-9092-d60a85498894",
    #     "UpDownLinks": 1
    # }
    result = request("GetRuntimeVariables", "GET", uri)
    if not result:
        return {}
    if not keylist:
        return result
    retval = {}
    for i in keylist:
        if i in result:
            retval[i] = result[i]

    return retval


def get_history_variables(instance_id: str, keylist: list = None):
    """
    获取已结束流程的流程变量
    :param instance_id:
    :param keylist:
    :return:
    """
    _chk_instance_id(instance_id)

    uri = "/query/historic-complex-variable-instances?size=500"
    reqdata = {
        "processInstanceId": instance_id,
    }
    # 成功返回流程变量的key-value
    # {
    #     "next": 7,
    #     "code": 1,
    #     "name_standby": "VA-STL-101-B27-CE6856THI-LA-01",
    #     "parent_task_id": "9abf290f-94fc-11ea-9092-d60a85498894",
    #     "UpDownLinks": 1
    # }
    result = request("GetHistoryVariables", "POST", uri, reqdata)
    if not result:
        return {}
    if not keylist:
        return result
    retval = {}
    for i in keylist:
        if i in result:
            retval[i] = result[i]

    return retval


def set_variables(instance_id: str, variables_kv: dict):
    """
    设置流程变量
    :param instance_id:
    :param variables_kv:
    :return:
    """
    _chk_instance_id(instance_id)

    if not variables_kv or not isinstance(variables_kv, dict):
        return

    uri = "/runtime/process-instances/{}/complexvariables".format(instance_id)
    result = request("SetVariables", "POST", uri, variables_kv)
    return result


def get_instance_info(instance_id: str) -> dict:
    """
    查询流程实例信息
    :param instance_id:
    :return:
    """
    _chk_instance_id(instance_id)
    uri = "/history/historic-process-instances/{}".format(instance_id)
    result = request("HistoricInstanceInfo", "GET", uri)
    return result


def is_instance_end(instance_id: str) -> bool:
    """
    判断某一个流程实例是否结束，已结束返回 true，进行中返回 false
    :param instance_id:
    :return:
    """
    inst_info = get_instance_info(instance_id)
    if inst_info.get("endTime", ""):
        return True
    else:
        return False


def get_task_list(instance_id: str, status_flag: int = 0, is_start_time_asc=True) -> list:
    """
    获取某一个流程的任务列表
    :param instance_id:
    :param status_flag: 0-返回全部， 1-返回已完成，2-返回未完成
    :param is_start_time_asc：是否按开始时间升降返回
    :return:
    """
    _chk_instance_id(instance_id)

    # 该接口本质上可以支持对所有流程所有任务进行查询
    uri = "/query/historic-task-instances"

    # 请求数据
    reqdata = {
        "processInstanceId": instance_id,
        "sort": "startTime",
        "order": "asc",
        "size": 1000,
    }
    if status_flag == 1:
        reqdata["finished"] = True
    if status_flag == 2:
        reqdata["finished"] = False

    if is_start_time_asc is False:
        reqdata["order"] = "desc"

    result = request("GetTaskList", "POST", uri, reqdata)

    # 该接口返回的数据形式为
    # {
    #     "data": [
    #         {
    #             "id": "3bb2c7da-dc53-11ea-bced-4a9781e4327a",
    #             "processDefinitionId": "test:11:177cde6e-6846-11ea-8f7b-a65db611c210",
    #             "processDefinitionUrl": "http://example.com/flowable-rest/service/repository/process-definitions/test:11:177cde6e-6846-11ea-8f7b-a65db611c210",
    #             "processInstanceId": "3bb2c7ce-dc53-11ea-bced-4a9781e4327a",
    #             "processInstanceUrl": "http://example.com/flowable-rest/service/history/historic-process-instances/3bb2c7ce-dc53-11ea-bced-4a9781e4327a",
    #             "executionId": "3bb2c7d6-dc53-11ea-bced-4a9781e4327a",
    #             "name": "任务",    #
    #             "startTime": "2020-08-12T04:21:03.019Z",
    #             "endTime": "2020-08-12T04:21:03.153Z",
    #             "durationInMillis": 134,    #
    #             "url": "http://example.com/flowable-rest/service/history/historic-task-instances/3bb2c7da-dc53-11ea-bced-4a9781e4327a",
    #             "variables": [
    #             ],
    #              .....
    #         },
    #         ......
    #     ],
    #     "total": 1,
    #     "start": 0,
    #     "sort": "startTime",
    #     "order": "asc",
    #     "size": 1
    # }
    datalist = result.get("data")
    if not datalist:
        return []
    for itm in datalist:
        itm["startTime"] = _utc_to_localtime(itm.get("startTime"))
        itm["endTime"] = _utc_to_localtime(itm.get("endTime"))
    return datalist


def get_task_info(task_id: str) -> dict:
    """
    通过任务ID，获取某个流程下的某个任务信息
    :param task_id:
    :return:
    """
    uri = "/history/historic-task-instances/{}".format(task_id)
    try:
        result = request("GetTaskInfo", "GET", uri)
    except exception.LogicException as exc:
        if exc.get_code() != 404:
            raise

        # 404 考虑重试一次
        time.sleep(2)
        result = request("GetTaskInfo", "GET", uri)

    # 返回的数据信息格式 如
    # {
    #     "id": "38af5cb3-44fe-11ea-81da-faf01b6ad61e",
    #     "processDefinitionId": "DCIEvaluation:8:3a32b194-32ed-11ea-bce3-26668b4f9884",
    #     "processInstanceId": "38af3599-44fe-11ea-81da-faf01b6ad61e",
    #     "executionId": "38af5caf-44fe-11ea-81da-faf01b6ad61e",
    #     "name": "等待",
    #     "description": null,
    #     "startTime": "2020-02-01T14:22:05.162Z",
    #     "endTime": "2020-02-01T14:22:15.252Z",
    #     "durationInMillis": 10090,
    #     "taskDefinitionKey": "sid-c965ebe4-610b-4b1d-a191-b30bb4f71ade",
    #     "parentTaskId": null
    # }
    if result:
        result["startTime"] = _utc_to_localtime(result.get("startTime"))
        result["endTime"] = _utc_to_localtime(result.get("endTime"))

    return result


def is_task_end(task_id) -> bool:
    """
    检查某个任务是否结束
    :param task_id: 流程任务ID
    :return:
    """
    task = get_task_info(task_id)
    if task and task.get("endTime", ""):
        # 存在任务结束时间，说明任务已结束
        return True
    return False


def _utc_to_localtime(time_str: str) -> str:
    """
    将flowable中的UTC时间转换为本地标准时间
    :param time_str:
    :return:
    """
    return common.utc_to_localtime(time_str, "%Y-%m-%dT%H:%M:%S.%fZ")


def _chk_instance_id(instance_id: str):
    """
    检查流程instance_id是否存在
    :param instance_id:
    :return:
    """
    if not instance_id:
        raise exception.LogicException("parameter instance_id is required", exception.EC_DATA_LOST)


def _chk_task_id(task_id: str):
    """
    检查流程instance_id是否存在
    :param task_id:
    :return:
    """
    if not task_id:
        raise exception.LogicException("parameter task_id is required", exception.EC_DATA_LOST)


def request(title: str, method: str, uri: str, reqdata: dict = None, timeout: int = 60, is_json_expected=True) -> dict:
    """
    请求flowable接口统一出口逻辑
    :param title:
    :param method:
    :param uri:
    :param reqdata:
    :param timeout:
    :param is_json_expected:
    :return: retdata
    """
    data = {
        "HttpMethod": method,
        "LogTitle": title,
        "TargetSvcInfo": {
            "SvcKey": flowgw.get_flow_svckey()
        },
        "Uri": uri,
    }
    if reqdata:
        data["BodyData"] = json.dumps(reqdata)
    result = flowgw.request(action="Flow", method="CommonProxy", data=data, timeout=timeout)
    return result


# def request(title: str, method: str, uri: str, reqdata: dict = None, timeout: int = 20, is_json_expected=True) -> dict:
#     """
#     请求flowable接口统一出口逻辑
#     :param title:
#     :param method:
#     :param uri:
#     :param reqdata:
#     :param timeout:
#     :param is_json_expected:
#     :return: retdata
#     """
#
#     cinfo = config.get_config_map("FlowableApiInfo")
#     base_url = cinfo.get("FlowableBaseApi")
#
#     user = cinfo.get("FlowableUser")
#     password = cinfo.get("FlowablePassword")
#
#     url = str(base_url).rstrip('/') + "/" + uri.lstrip("/")
#
#     headers = {
#         'Content-Type': 'application/json;charset=utf-8',
#     }
#
#     if isinstance(reqdata, dict):
#         reqdata = json.dumps(reqdata)
#
#     # 开始发起请求
#     # 如果返回的http状态码不为 2xx，则考虑再进行一次重试
#     resp = None
#     status_code = 0
#     for i in range(0, 1):
#         resp = curl.request(title, "flowable", method, url, reqdata, append_header=headers, timeout=timeout,
#                             ret_code_callback=None, is_json_expected=is_json_expected,
#                             auth=HTTPBasicAuth(user, password))
#         status_code = resp.status_code
#         if 200 <= status_code < 300:
#             break
#
#     if is_json_expected:
#         retdata = resp.json()
#         if isinstance(retdata, dict):
#             errmsg = ""
#             if status_code < 200 or status_code > 299:
#                 # 定位异常信息
#                 errmsg = _get_errmsg(retdata)
#                 if not errmsg:
#                     errmsg = resp.reason
#             if errmsg:
#                 raise exception.LogicException(errmsg, resp.status_code)
#         return retdata
#     else:
#         if status_code < 200 or status_code > 299:
#             retdata = common.decode_json(resp.text)
#             errmsg = _get_errmsg(retdata)
#             if not errmsg:
#                 errmsg = resp.reason
#             if errmsg:
#                 raise exception.LogicException(errmsg, resp.status_code)
#         return resp.text


def _get_errmsg(retdata: dict) -> str:
    if not retdata or not isinstance(retdata, dict):
        return ""
    errmsg = retdata.get("exception", "")
    if not errmsg:
        errmsg = retdata.get("message", "")
    if not errmsg:
        errmsg = retdata.get("error", "")
    return errmsg
