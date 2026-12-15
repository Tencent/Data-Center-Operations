#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/3/12 15:06

# @Site    :
# @File    : gnetops.py


# 说明：模块名 / 类常量 / 关键字参数沿用既有 SDK 公开约定，重命名会破坏调用方。
# pylint: disable=invalid-name

import hashlib
import hmac
import json
import os
import time

from iBroker.lib import config, ulog
from iBroker.lib.sdk import flowgw
from iBroker.sdk.base.remoteCall import RemoteCall
from iBroker.sdk.conf_center.apollo_helper import get_value


def MakeAuthorization(system_id: str, secret_key: str, request_body_data: str,  # pylint: disable=invalid-name
                      is_hmac_sha512: bool = True) -> dict:  # pylint: disable=invalid-name
    """
    生成一个签名头部, 支持HMAC-SHA-256 / HMAC-SHA-512 两种签名算法
    :param systemId:
    :param secretKey: 签名密钥
    :param requestBodyData: 向API接口所发送的请求数据的body部分
    :param isHmacSha512: 指定为 true 使用 HMAC-SHA-512算法签名, 否则使用HMAC-SHA-256算法签名
    :return: 返回完成签名的头部数据
    """
    timestamp = int(time.time())

    # 拼装需要参与签名的数据
    str_to_sig = "{}{}".format(timestamp, request_body_data)

    # 确定签名算法
    algo = hashlib.sha512
    algo_name = "HMAC-SHA-512"
    if not is_hmac_sha512:
        algo = hashlib.sha256
        algo_name = "HMAC-SHA-256"

    # 开始签名
    h = hmac.new(bytes.fromhex(secret_key), bytes(str_to_sig, "utf-8"), digestmod=algo)

    # 签名结果转换为16进制的形式
    signature = h.hexdigest()

    return {
        "Authorization": "{} Timestamp={},Signature={},SystemId={}".format(algo_name, timestamp, signature, system_id),
    }


class GnetopsRecall(RemoteCall):
    api_info = config.get_config_map("GnetopsApiInfo")
    SYSTEM_ID = api_info["SystemId"]
    SECRETKey = api_info["SecretKey"]
    URL_PREFIX = 'http://gnetops:9701/api'
    DEFAULT_METHOD = 'POST'

    def __init__(self, action, method, data: dict):
        if config.is_devcloud():
            api_info = config.get_config_map("GnetopsApiInfo")
            self.URL_PREFIX = api_info["Url"]
            self.SYSTEM_ID = api_info["SystemId"]
            self.SYSTEM_ID = api_info["SecretKey"]

            if config.is_tke_nbroker():
                self.URL_PREFIX = 'http://gnetops:9701/api'

        super(GnetopsRecall, self).__init__()
        param = {
            "Action": action,
            "Method": method,
            "SystemId": self.SYSTEM_ID
        }
        for key, value in data.items():
            param[key] = value
        self.payload = param

    def auth_generate(self):
        header = MakeAuthorization(system_id=self.SYSTEM_ID, secret_key=self.SECRETKey,
                                   request_body_data=str(json.dumps(self.payload)))
        self.req_session.headers = header


class GnetopsApi(RemoteCall):
    URL_PREFIX = 'http://gnetops:9701/api'
    DEFAULT_METHOD = 'POST'
    EOP_PASS = True

    def __init__(self, request_body):
        if config.is_devcloud() and not config.is_tke_nbroker():
            api_info = config.get_config_map("GnetopsApiInfo")
            self.URL_PREFIX = api_info["Url"]

        super(GnetopsApi, self).__init__()

        if os.environ["BRANCH"] == "dev":
            system_id = get_value("nBroker.tes.gnetops.app_id")
            app_key = get_value("nBroker.tes.gnetops.app_key")
        else:
            system_id = get_value("nBroker.gnetops.app_id")
            app_key = get_value("nBroker.gnetops.app_key")

        request_body['SystemId'] = system_id
        auth_header = MakeAuthorization(system_id, app_key, json.dumps(request_body))
        self.req_session.headers['Authorization'] = auth_header['Authorization']
        self.payload = request_body


def add_cycle_task(system_id, app_key, execute_time, limit_count, span, task_key, task_name, task_parameter, url,
                   group_name=None):
    """注册周期任务
    :param system_id:
    :param app_key:
    :param execute_time:
    :param limit_count:
    :param span:
    :param task_key:
    :param task_name:
    :param task_parameter:
    :param url:
    :param group_name:
    :return:
    {
    "Action":"CycleTaskCenter",     //原样填写
    "Data":{
        "ExecuteTime":"[string]",     //(*必填) 开始执行时间
        "LimitCount":"[int]",     //(*必填) 最大执行次数
        "Span":"[int]",     //(*必填) 任务执行间隔(单位秒)
        "TaskKey":"[string]",     //(*必填) 任务Key
        "TaskName":"[string]",     //(*必填) 任务名称
        "TaskParameter":"[string]",     //(*必填) 任务参数(json字符串)
        "Url":"[string]"     //(*必填) 回调URL
    },
    "Method":"AddTask",     //原样填写
    "SystemId":"[string]"     //(*必填) (可取值区间为[>0]) (要求数据类型[int]) 调用方系统标识
    }
    """
    if "svckey" not in task_parameter["context"]:
        task_parameter["context"]["svckey"] = flowgw.get_flow_svckey()
    if os.environ["BRANCH"] == "dev":
        system_id = get_value("nBroker.tes.gnetops.app_id")
        app_key = get_value("nBroker.tes.gnetops.app_key")
    else:
        system_id = get_value("nBroker.gnetops.app_id")
        app_key = get_value("nBroker.gnetops.app_key")

    # 流程工单注册的循环任务打上标记
    task_parameter["context"]["request_type"] = "cycle_task"

    custom_params = {
        "Action": "CycleTaskCenter",
        "Data": {
            "ExecuteTime": str(execute_time),
            "LimitCount": int(limit_count),
            "Span": int(span),
            "TaskKey": str(task_key),
            "TaskName": str(task_name),
            "TaskParameter": json.dumps(task_parameter),
            "Url": str(url)
        },
        "Method": "AddTask",
        "SystemId": system_id
    }
    if group_name:
        custom_params['Data']['GroupName'] = group_name

    add_result = GnetopsApi(custom_params).call()
    return add_result


def get_todo_task(system_id, app_key, instance_id):
    """通过流程实例id查询其包含的待办任务信息
    :param system_id:
    :param app_key:
    :param instance_id:实例id
    :return:{
                "Data":{
                    "List":[
                            {
                                "Id":id,
                                "InstanceId":实例id,
                                "ProcessDefinitionKey":流程标识符,
                                "TaskId":待办任务id,
                                "TaskKey":待办标识符,
                                "TaskName":待办名称
                            }
                            ],
                    "TotalRows":0
                    },
                "Details":"",
                "Return":0
            }
    """
    if os.environ["BRANCH"] == "dev":
        system_id = get_value("nBroker.tes.gnetops.app_id")
        app_key = get_value("nBroker.tes.gnetops.app_key")
    else:
        system_id = get_value("nBroker.gnetops.app_id")
        app_key = get_value("nBroker.gnetops.app_key")
    custom_params = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": system_id,
        "SchemaId": "task_center_todo_runtime",
        "ReturnTotalRows": 0,
        "Data": {
            "ResultColumns": {
                "Id": "",
                "InstanceId": "",
                "ProcessDefinitionKey": "",
                "TaskId": "",
                "TaskKey": "",
                "TaskName": ""
            },
            "SearchCondition": {
                "InstanceId": instance_id
            },
            "Sorts": [
            ],
            "Limit": {
                "Size": 20,
                "Start": 0
            }
        }
    }
    todo_task_res = GnetopsApi(custom_params).call()
    return todo_task_res


def judge_ticket_end_by_instance_id(instance_id):
    """通过流程实例instance_id查询工单是否结束
    :param instance_id:
    return:
    """

    # 判空
    if not instance_id:
        return False

    # 校验长度
    if len(instance_id) != len("2f44108b-f36c-11ec-8e83-d209c32a2faf"):
        return False

    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "ticket_base",
        "ReturnTotalRows": 0,
        "Data": {
            "ResultColumns": {
                "TicketStatus": ""
            },
            "SearchCondition": {
                "InstanceId": instance_id
            },
            "Sorts": [
            ],
            "Limit": {
                "Size": 20,
                "Start": 0
            }
        }
    }

    try:
        ticket_info = GnetopsApi(data).call()

        if ticket_info.get('Data') and ticket_info['Data'].get('List'):
            status = ticket_info["Data"]["List"][0].get('TicketStatus')
            if status == "END":
                return True
    except Exception as err:  # pylint: disable=broad-except
        ulog.error(str(err), "judge_ticket_end_by_instance_id")

    return False


def get_instance_info_by_netchange(netchange_id):
    """
    获取工单信息
    :param netchange_id: 变更id
    :return:
    """
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "ticket_custom_vars_kv",
        "ReturnTotalRows": 0,
        "Data": {
            "ResultColumns": {
                "ProcessDefinitionKey": "",
                "TicketId": "",
                "VarName": "",
                "VarValue": "",
                "FlowServiceKey": ""
            },
            "SearchCondition": {
                "VarKey": "sniper_netchange_id",
                "VarValue": netchange_id
            },
            "Sorts": [
            ],
            "Limit": {
                "Size": 999,
                "Start": 0
            }
        }
    }
    ticket_var_info = GnetopsApi(data).call()
    return ticket_var_info


def get_instance_id_by_ticket_id(ticket_id):
    """
    通过工单号查询流程实例号
    :param instance_id:
    :return:
    """
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "ticket_base",
        "ReturnTotalRows": 0,
        "Data": {
            "ResultColumns": {
                "CurrentAllProcessUsers": "",
                "InstanceId": "",
                "ProcessDefinitionKey": "",
                "SchemeNameCn": "",
                "Title": "",
                "FlowServiceKey": "",
            },
            "SearchCondition": {
                "TicketId": ticket_id,
                "TicketStatus": "OPEN"
            },
            "Sorts": [
            ],
            "Limit": {
                "Size": 999,
                "Start": 0
            }
        }
    }
    ticket_info = GnetopsApi(data).call()
    return ticket_info


def get_flow_data_by_key(flow_key):
    """
    通过流程定义key查询流程描述数据
    :param flow_key:
    :return:
    """
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "scheme",
        "ReturnTotalRows": 0,
        "Data": {
            "ResultColumns": {
                "FlowData": ""
            },
            "SearchCondition": {
                "SchemeName": flow_key
            },
            "Sorts": [
            ],
            "Limit": {
                "Size": 999,
                "Start": 0
            }
        }
    }
    flow_data = GnetopsApi(data).call()
    return flow_data


def get_ticket_info_by_var(var: dict):
    """
    根据中间变量查询ticket信息
    :param var:
    :return:
    """
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "ticket_base",
        "ReturnTotalRows": 1,
        "Data": {
            "ResultColumns": {
                "CustomKV": "",
                "InstanceId": "",
                "ProcessDefinitionKey": "",
                "TicketId": "",
                "FlowServiceKey": ""
            },
            "SearchCondition": {
                "CustomKV": var,
                "TicketStatus": "OPEN"
            },
            "Sorts": [
            ],
            "Limit": {
                "Size": 999,
                "Start": 0
            }
        }
    }
    ticket_var_info = GnetopsApi(data).call()
    return ticket_var_info


def query_cap_exit_data(search_condition: dict, result_column: list, start_index=0, page_size=2000):
    """
    根据查询条件获取CAP出口信息
    :param search_condition: 查询条件
    :param result_column: 结果字段
    :param start_index: 起始位置
    :param page_size: 记录条数
    :return:
    """
    columns = {}
    for key in result_column:
        columns[key] = ''
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "cap_idc_exit",
        "ReturnTotalRows": 1,
        "Data": {
            "ResultColumns": columns,
            "SearchCondition": search_condition,
            "Sorts": [
            ],
            "Limit": {
                "Size": page_size,
                "Start": start_index
            }
        }
    }
    result = GnetopsApi(data).call()
    return result


def query_cap_schedule_data(search_condition: dict, result_column: list, start_index=0, page_size=2000):
    """
    根据查询条件获取CAP调度任务信息
    :param search_condition: 查询条件
    :param result_column: 结果字段
    :param start_index: 起始位置
    :param page_size: 记录条数
    :return:
    """
    columns = {}
    for key in result_column:
        columns[key] = ''
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "cap_schedule",
        "ReturnTotalRows": 1,
        "Data": {
            "ResultColumns": columns,
            "SearchCondition": search_condition,
            "Sorts": [
            ],
            "Limit": {
                "Size": page_size,
                "Start": start_index
            }
        }
    }
    result = GnetopsApi(data).call()
    return result


def operate_cap_schedule_data(op_type: str, conditions: dict, columns: dict):
    """
    根据定位条件修改CAP调度任务信息(支持Add、Update、Delete)
    :param op_type: 操作类型
    :param conditions: 定位条件
    :param columns: 操作字段内容
    :return:
    """
    data = {
        "Action": "OperateData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": "cap_schedule",
        "OpType": op_type,
        "Columns": columns,
        "Conditions": conditions
    }
    result = GnetopsApi(data).call()
    return result


class QueryWorkflowLog(GnetopsApi):

    def __init__(self, instance_id):
        super(QueryWorkflowLog, self).__init__(
            request_body={
                "Action": "TaskCenter",
                "Method": "QueryWorkflowLog",
                "SystemId": "13",
                "Data": {
                    "InstanceId": instance_id,
                    "isFetchChild": True
                }
            }
        )


def general_query_data(schema_id: str, search_condition: dict, result_column: list, sort_rule_list: list = None,
                       start_index=0, page_size=2000):
    """通用查询接口
    :param schema_id: 查询schema
    :param search_condition: 查询条件
    :param result_column: 结果字段
    :param sort_rule_list: 排序规则列表
    :param start_index: 起始位置
    :param page_size: 记录条数
    :return:
    """
    columns = {}
    for key in result_column:
        columns[key] = ''
    if sort_rule_list is None:
        sort_rule_list = list()
    data = {
        "Action": "QueryData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": schema_id,
        "ReturnTotalRows": 1,
        "Data": {
            "ResultColumns": columns,
            "SearchCondition": search_condition,
            "Sorts": sort_rule_list,
            "Limit": {
                "Size": page_size,
                "Start": start_index
            }
        }
    }
    result = GnetopsApi(data).call()
    return result


def general_operate_data(schema_id: str, op_type: str, data_dict: dict, condition_dict: dict = None):
    """通用操作接口
    :param schema_id:
    :param op_type: Add Delete Update
    :param data_dict:
    :param condition_dict:
    :return:
    """
    assert op_type in ['Update', 'Add', 'Delete']
    base_param = {
        "Action": "OperateData",
        "Method": "Run",
        "SystemId": "1",
        "SchemaId": schema_id,
        "OpType": op_type
    }
    if op_type == 'Update':
        base_param['Columns'] = data_dict
        base_param['Conditions'] = condition_dict
    elif op_type == 'Add':
        base_param['Columns'] = data_dict
    else:
        base_param['Conditions'] = condition_dict
    result = GnetopsApi(base_param).call()
    return result
