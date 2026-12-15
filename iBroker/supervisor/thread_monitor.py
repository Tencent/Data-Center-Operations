# -*- coding: utf-8 -*-
import json
import threading

from ..lib import curl
from ..lib.sdk import flow
from ..sdk.task.context import get_context
from ..sdk.workflow.workflow import WorkflowDetailService


class RecordWorkerState(object):
    def __init__(self):
        self.ctx = get_context()
        self.workflow_detail = WorkflowDetailService()

    def record(self):
        """
        在流程日志中展示正在运行线程的情况
        """
        self.workflow_detail.add_kv_table('当前有哪些线程在运行', {"count": threading.active_count() - 1})
        flow.complete_task(self.ctx.task_id)

    def get_thread_counts(self):
        """
        直接返回项目中现存的线程数量
        """
        return {"count": threading.active_count() - 1}


def ibroker_service_thread_info(ibroker_name):
    """
    获取ibroker项目中的线程数量
    ibroker_name： ibroker项目名，如：corebiz 、desk
    """
    url = "http://ibroker-{}:8080/nBroker/api/v1/task".format(ibroker_name)
    reqdata = {
        'args': {},
        'context':
            {
                'method_name': 'get_thread_counts',
                'service_name': 'RecordWorkerState',
            },
    }
    resp = curl.post(title="{}-{}".format(ibroker_name, "ibroker_service_thread_info"), system_name="ibroker-sdk",
                     url=url, postdata=json.dumps(reqdata))
    response_data = resp.json()

    return response_data
