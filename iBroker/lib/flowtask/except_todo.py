"""
流程引擎生成异常待办相关逻辑

@created 2021/09/22
"""
import json

from .. import common, config, context, ulog
from ..sdk import gnetops, flow


def create_except_todo_task(instance_id: str, task_id: str, errmsg: str):
    """
    生成异常任务待办
    :param instance_id: 流程ID
    :param task_id: 任务ID
    :param errmsg: 异常信息
    :return:
    """
    try:
        handle_url = config.get_config_string("NbrokerCommonApiAddress")

        service_name = "AjaxExceptionTodo"
        todo_name = "云函数系统异常处理"
        proto_data = {
            "key": "nbroker.protocol." + service_name,
            "name": todo_name,
            "ajax_service": service_name,
            "basic_views": [
                {
                    "name": "流程ID",
                    "type": "KVField",
                    "data": "{{ ctx.instance_id }}"
                },
                {
                    "name": "任务ID",
                    "type": "KVField",
                    "data": "{{ ctx.task_id }}"
                }
            ],
            "todo_views": [
                {
                    "name": "执行异常详情",
                    "type": "TextArea",
                    "key": "exception",
                    "data": errmsg
                }
            ],
            "operate_views": [
                {
                    "data": 1,
                    "key": "exception_todo",
                    "name": "请确认处理本异常后，再继续流程",
                    "options": [
                        {
                            "name": "跳过",
                            "data": 0
                        },
                        {
                            "name": "重试",
                            "data": 1
                        }
                    ],
                    "type": "Radio"
                },
                {
                    "name": "提交",
                    "key": "submit_msg",
                    "type": "Button",
                    "callback_method": "end"
                }
            ]
        }

        # 将待办协议写入流程变量
        flow.set_variables(instance_id, {
            "protocol_data." + task_id: json.dumps(proto_data)
        })

        # 定位TicketId
        ticket_id = "123456"
        scheme_name = ""
        process_users = []
        ticket_infos = gnetops.common_query("ticket_base",
                                            ["InstanceId", "TicketId", "ProcessDefinitionKey", "UserInfo"],
                                            {"InstanceId": instance_id})
        if ticket_infos:
            info = dict(ticket_infos[0])
            ticket_id = info.get("TicketId", ticket_id)
            scheme_name = info.get("ProcessDefinitionKey", "")
            userlist = info.get("UserInfo", [])
            if userlist:
                for itm in userlist:
                    username = dict(itm).get("Username")
                    if username:
                        process_users.append(username)

        # 定位待办接收人
        scheme_infos = gnetops.common_query("scheme", ["Id", "Manager", "SchemeName"], {"SchemeName": scheme_name})
        if scheme_infos:
            manager = dict(scheme_infos[0]).get("Manager", "")
            if manager:
                process_users.append(manager)

        process_users = list(set(process_users))
        data = {
            "AjaxService": service_name,
            "CorrelationId": context.get_context_id(),
            "InstanceId": instance_id,
            "TaskId": task_id,
            "TicketId": ticket_id,
            "TodoKey": service_name,
            "TodoName": todo_name,
            "HandleUrl": handle_url,
            "ProcessUsers": ";".join(process_users),  # 待办接收人
        }
        gnetops.request("TaskCenter", "Receive", data=data)

    except Exception as err:  # pylint: disable=broad-except
        ulog.error(str(err), "CreateExceptTodoFailed")
