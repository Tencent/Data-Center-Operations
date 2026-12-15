# -*- coding: utf-8 -*-
"""
Exception Interception function.
"""
import json
import traceback  # pylint: disable=unused-import

from iBroker.sdk.task.context import get_context
from iBroker.sdk.todo.todo_base import NetOpsTodoCreateProxy
from .workflow.workflow import WorkflowVarUpdate


def exception_todo(exc):
    data = {
        "key": "nbroker.protocol.AjaxExceptionTodo",
        "name": "系统异常处理",
        "ajax_service": "AjaxExceptionTodo",
        "is_end": "{{ is_end }}",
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
            },
            {
                "name": "主流程ID",
                "type": "KVField",
                "data": "{{ ctx.ajax_variables.parent_id}}"
            }
        ],
        "todo_views": [
            {
                "name": "异常详情",
                "type": "TextArea",
                "key": "exception",
                "data": str(exc)
            }
        ],
        "operate_views": [
            {
                "data": 0,
                "key": "exception_todo",
                "name": "请手工确认处理本异常后，再继续流程",
                "options": [
                    {
                        "name": "跳过",
                        "data": 0
                    },
                    {
                        "name": "重试",
                        "data": 1
                    },
                    {
                        "name": "无需处理",
                        "data": 2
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
    NetOpsTodoCreateProxy().todo_create(todo_key="AjaxExceptionTodo", todo_name="通用系统异常处理",
                                        protocol_data=json.dumps(data))


def common_abnormal_interceptor(exc):
    ctx = get_context()
    WorkflowVarUpdate(instance_id=ctx.instance_id,
                      variables={"exception_" + ctx.task_id: str(exc)}).call()
    exception_todo(exc)
    return True


def common_interceptor(exc):
    exception_todo(exc)
    return True
