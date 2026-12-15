import importlib
import json
import logging
import os
import traceback
from iBroker.lib import config
from iBroker.common.settings import SYSTEM_NAME
from iBroker.logone import logger
from iBroker.sdk.base.remoteCall import RemoteCall
from iBroker.sdk.conf_center.apollo_helper import get_value
from iBroker.sdk.log.log_helper import make_timing_logger
from iBroker.sdk.task.context import TaskContext
from iBroker.sdk.task.context import get_context
from iBroker.sdk.cache.redis_module import get_redis_client
from iBroker.sdk.third_process.gnetops import GnetopsApi
from iBroker.sdk.workflow.workflow import WorkflowVarUpdate, WorkflowVarQuery, WorkflowHistoricVarQuery
from iBroker.lib.sdk import gnetops

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'
_log = logging.getLogger(SYSTEM_NAME)
_log_time = make_timing_logger(_log)


def _resolve_common_env():
    """读取两个创建待办类共用的环境标识。"""
    business_flag = os.environ.get('business', 'noc')
    nbroker_flag = os.environ.get('PROJECTFLAG', 'nbroker')
    if config.is_devcloud() and not config.is_tke_nbroker():
        nbroker_flag = os.environ.get('SERVERIP', 'nbroker')
    return business_flag, nbroker_flag


def _resolve_handle_url(nbroker_flag, business_flag):
    """按环境解析待办处理地址。"""
    if business_flag != "noc":
        return get_value("handle_url")
    return "http://" + nbroker_flag + ":8080/nBroker/api/v1/task"


class _TodoCreateBase(RemoteCall):
    """流程内创建待办的公共上下文构造与执行逻辑。"""

    def _init_task_context(self, todo_params, ajax_service, ajax_method='start'):
        self.all_biz_modules = importlib.import_module("biz")
        service_cls = getattr(self.all_biz_modules, ajax_service)
        self.task_ctx = TaskContext(
            service_cls, ajax_method, self.ctx.instance_id, self.ctx.task_id, todo_params, todo_params,
            {
                'correlation_id': self.ctx.correlation_id,
                'instance_id': self.ctx.instance_id,
                'task_id': self.ctx.task_id, 'parent_id': self.ctx.parent,
                'parent_task_id': self.ctx.parent_task
            }
        )

    def call(self, method=None):
        """
        重写RemoteCall.call()方法，在当前worker内执行
        """
        logger.info('NetOpsTodoCreate call method:%s' % method)
        try:
            service_ins = self.task_ctx.service_cls()
            method = getattr(service_ins, self.task_ctx.method)
            logger.info('calling handler for %s' % self.task_ctx)

            with _log_time('ran handler for %s', self.task_ctx):
                result = method(*self.task_ctx.args, **self.task_ctx.kwargs)
                json.dumps(result)  # try encoding as json here to avoid malformed structure
            logger.info('call result:%s' % str(result))
        except Exception as exc:  # pylint: disable=broad-except
            logger.exception(exc)
            result = ''
            interceptors = []
            if hasattr(self.task_ctx.service_cls, 'EXC_INTERCEPTORS'):
                interceptors = getattr(self.task_ctx.service_cls, 'EXC_INTERCEPTORS')

            for interceptor in interceptors:
                if interceptor(exc):
                    # 如果拦截器返回了任何一次True，那么后面的拦截器都不用再运行
                    break
        return result


class NetOpsTodoCreate(_TodoCreateBase):
    """
    调用实际的待办创建方法(仅限于流程中创建，非流程中创建不允许使用该方法)
    """

    def __init__(self, todo_key, todo_name=None, todo_params=None, protocol_data=None):
        super(NetOpsTodoCreate, self).__init__()
        if todo_params is None:
            todo_params = {}
        if not protocol_data:
            protocol = json.loads(get_value('nbroker.protocol.{}'.format(todo_key)))
        else:
            protocol = json.loads(protocol_data)
        if not protocol:
            raise ProtocolUndefined()
        try:
            if not todo_name:
                todo_name = protocol.get('name', todo_key)
            ajax_service = protocol['ajax_service']
            ajax_method = 'start'
        except KeyError:  # pylint: disable=broad-except
            raise ProtocolInComplete()

        # 将传入的用于渲染的protocol_data存入流程变量
        self._init_task_context(todo_params, ajax_service, ajax_method)


class WxNetOpsTodoCreate(_TodoCreateBase):
    """
    调用实际的待办创建方法(仅限于流程中创建，非流程中创建不允许使用该方法)
    """

    def __init__(self, todo_key, todo_name=None, todo_params=None, protocol_data=None):
        super(WxNetOpsTodoCreate, self).__init__()
        if todo_params is None:
            todo_params = {}
        if not protocol_data:
            protocol = json.loads(get_value('nbroker.protocol.{}'.format(todo_key)))
        else:
            protocol = json.loads(json.dumps(protocol_data))
        if not protocol:
            raise ProtocolUndefined()
        try:
            if not todo_name:
                todo_name = protocol.get('name', todo_key)
            ajax_service = todo_key
            ajax_method = 'start'
        except KeyError:  # pylint: disable=broad-except
            raise ProtocolInComplete()

        # 将传入的用于渲染的protocol_data存入流程变量
        self._init_task_context(todo_params, ajax_service, ajax_method)


class WxGnetopsTodoCreate:
    """Gnetops创建待办
    """

    def __init__(self, todo_key, todo_name, todo_params=None, todo_user=None, todo_group=None,
                 protocol_data=None, notice=None, mobile=None):
        business_flag, nbroker_flag = _resolve_common_env()
        handle_url = _resolve_handle_url(nbroker_flag, business_flag)  # pylint: disable=unused-variable
        self.ctx = get_context()
        if todo_params is None:
            todo_params = {}
        WorkflowVarUpdate(get_context().instance_id, {'protocol_wx_data.' + self.ctx.task_id: protocol_data}).call()
        get_redis_client().set("netopswx:todo:{}".format(self.ctx.task_id), protocol_data, ex=259200)
        protocol = json.loads(json.dumps(protocol_data))
        if not protocol:
            raise ProtocolUndefined()
        try:
            if not todo_name:
                todo_name = protocol.get('name', todo_key)
            ajax_service = todo_key
        except KeyError:  # pylint: disable=broad-except
            raise ProtocolInComplete()
        if self.ctx.parent:
            parent_instance_id = self.ctx.parent
            ticket_id = WorkflowHistoricVarQuery(parent_instance_id).call().get('ticket_id', '123456')
            parent_task_id = self.ctx.parent_task
        else:
            ticket_id = self.ctx.variables.get('ticket_id', '123456')
            parent_instance_id = ""
            parent_task_id = ""

        """

        """
        gnetops_data = {
            "TitleData": [
                {
                    "key": "流程号",
                    "value": self.ctx.instance_id
                },
                {
                    "key": "单号",
                    "value": ticket_id
                }
            ],
            "ajax_todo_key": ajax_service,
            "common_order_data": [
            ],
            "customer_data": [
            ],
            "operate_flow": [
                {
                    "key": "step1",
                    "value": "请与物流预约送货上门时间，并"
                },
                {
                    "key": "step2",
                    "value": "物流上门提前申请物资放行授权"
                },
                {
                    "key": "step3",
                    "value": "园区内搬迁可按需申请物流"
                }
            ],
            "operators": "",
            "project_name": nbroker_flag,
            "ticket_type": "common-test",
            "todo_desc": [
            ]
        }
        # gnetops_data = {
        #     "CreateUser": "",
        #     "HandleUrl": handle_url,
        #     "Operator": "",
        #     "TaskId": self.ctx.task_id,
        #     "TaskKey": "xxx",
        #     "TaskName": todo_name,
        #     "TicketId": int(ticket_id),
        #     "Type": "common-test",
        #     "TitleContent": "新-通用工单1",
        #     "Context": {
        #         "InstanceId": self.ctx.instance_id,
        #         "ParentId": "",
        #         "ParentTaskId": "",
        #         "SvcKey": self.ctx.svckey,
        #         "CorrelationId": str(self.ctx.correlation_id),
        #         "ServiceName": ajax_service
        #     },
        #     "kvlist": []
        # }
        try:
            if todo_user:
                if type(todo_user) == list:
                    gnetops_data["operators"] = ";".join(todo_user)
                else:
                    gnetops_data["operators"] = todo_user
            var_dict = WorkflowVarQuery(self.ctx.instance_id).call()
            gnetops_data["CreateUser"] = var_dict.get("DealUsers", var_dict.get("Creator", None))
        except Exception as _:  # pylint: disable=broad-except
            logger.exception(traceback.format_exc())
        if parent_instance_id:
            gnetops_data['Context']["ParentId"] = parent_instance_id
            gnetops_data['Context']["ParentTaskId"] = parent_task_id
        # GnetopsApi(gnetops_params).call()
        gnetops.request_otob(action="OTaskOrder", method="Create", data=gnetops_data)
        WxNetOpsTodoCreate(todo_key, todo_name, todo_params, protocol_data).call()


class GnetopsTodoCreate:
    """Gnetops创建待办
    """

    def __init__(self, todo_key, todo_name, todo_params=None, todo_user=None, todo_group=None,
                 protocol_data=None, mobile=None, notice=None, TodoDesc="", Type=""):
        business_flag, nbroker_flag = _resolve_common_env()
        handle_url = _resolve_handle_url(nbroker_flag, business_flag)
        self.ctx = get_context()
        if todo_params is None:
            todo_params = {}
        if not protocol_data:
            protocol_string = get_value('nbroker.protocol.{}'.format(todo_key))
            protocol = json.loads(protocol_string)
            # WorkflowVarUpdate(get_context().instance_id, {'protocol_data.' + self.ctx.task_id: protocol_string},
            #                   exception_raise=False).call()
            # get_redis_client().set("netops:todo:{}".format(self.ctx.task_id), protocol_string, ex=259200)
        else:
            # WorkflowVarUpdate(get_context().instance_id, {'protocol_data.' + self.ctx.task_id: protocol_data},
            #                   exception_raise=False).call()
            # get_redis_client().set("netops:todo:{}".format(self.ctx.task_id), protocol_data, ex=259200)
            protocol = json.loads(protocol_data)
        if not mobile:
            mobile = "0"
        if not protocol:
            raise ProtocolUndefined()
        try:
            if not todo_name:
                todo_name = protocol.get('name', todo_key)
            ajax_service = protocol['ajax_service']
        except KeyError:  # pylint: disable=broad-except
            raise ProtocolInComplete()
        if self.ctx.parent:
            parent_instance_id = self.ctx.parent
            ticket_id = WorkflowHistoricVarQuery(parent_instance_id).call().get('ticket_id', '123456')
            parent_task_id = self.ctx.parent_task
        else:
            ticket_id = self.ctx.variables.get('ticket_id', '123456')
            parent_instance_id = ""
            parent_task_id = ""
        gnetops_data = {
            "AjaxService": ajax_service,
            "CorrelationId": str(self.ctx.correlation_id),
            "InstanceId": self.ctx.instance_id,
            "TaskId": self.ctx.task_id,
            "TicketId": ticket_id,
            "TodoKey": todo_key,
            "TodoName": todo_name,
            "HandleUrl": handle_url,
            "MobileTask": mobile,
            "SvcKey": self.ctx.svckey,
            "TodoDesc": str(TodoDesc),
            "Type": Type
        }
        try:
            if notice:
                gnetops_data["TodoNoticeTypes"] = notice.split(";")
            if todo_user:
                if type(todo_user) == list:
                    gnetops_data["ProcessUsers"] = ";".join(todo_user)
                else:
                    gnetops_data["ProcessUsers"] = todo_user
            elif todo_group:
                gnetops_data["RoleIdentity"] = todo_group
            else:
                var_dict = WorkflowVarQuery(self.ctx.instance_id).call()
                gnetops_data["ProcessUsers"] = var_dict.get("DealUsers", var_dict.get("Creator", None))
        except Exception as _:  # pylint: disable=broad-except
            logger.exception(traceback.format_exc())
        if parent_instance_id:
            gnetops_data['ParentInstanceId'] = parent_instance_id
            gnetops_data['ParentTaskId'] = parent_task_id
        # GnetopsApi(gnetops_params).call()
        gnetops.request(action="TaskCenter", method="Receive", data=gnetops_data)
        # NetOpsTodoCreate(todo_key, todo_name, todo_params, protocol_data).call()
        # super(GnetopsTodoCreate, self).__init__(
        #     system_id=system_id,
        #     app_key=app_key,
        #     request_body=gnetops_params
        # )


class GnetopsTodoEnd:
    """结束待办
    """

    def __init__(self, task_id, real_operator=""):
        # self.ctx = get_context()
        # app_key_dict = json.loads(get_value('nBroker.taskcenter.app_key'))
        # if os.environ['BRANCH'] == 'dev':
        #     app_key_dict = app_key_dict['dev']
        # else:
        #     app_key_dict = app_key_dict['release']
        # system_id = app_key_dict['system_id']

        # gnetops_params = {
        #     "Action": "TaskCenter",
        #     "Data": {
        #         "TaskId": task_id,
        #         "RealOperator": real_operator,
        #     },
        #     "Method": "Remove",
        #     "SystemId": system_id
        # }
        gnetops_data = {
            "TaskId": task_id,
            "RealOperator": real_operator,
        }
        # GnetopsApi(gnetops_params).call()
        gnetops.request(action="TaskCenter", method="Remove", data=gnetops_data)


class GnetopsTodoReassign:

    def __init__(self, task_id, new_user):
        self.ctx = get_context()
        app_key_dict = json.loads(get_value('nBroker.taskcenter.app_key'))
        if os.environ['BRANCH'] == 'dev':
            app_key_dict = app_key_dict['dev']
        else:
            app_key_dict = app_key_dict['release']
        system_id = app_key_dict['system_id']

        gnetops_params = {
            "Action": "TaskCenter",
            "Data": {
                "TaskId": task_id,
                "ProcessUsers": new_user,
            },
            "Method": "AssignProcessUsers",
            "SystemId": system_id
        }
        return_code = GnetopsApi(gnetops_params).call().get("Return")
        # 如果返回值为2001，说明已经默认指定Creator为待办处理人
        current_user = WorkflowVarQuery(self.ctx.instance_id).call().get("Creator",
                                                                         None)  #
        if return_code == 2001:
            # 调用gnetops reassign接口，重新制定待办处理人
            gnetops_params["Data"] = {
                "TaskId": task_id,
                "NewPrincipals": new_user,
                "OperateUser": current_user
            }
            gnetops_params["Method"] = "Reassign"
            GnetopsApi(gnetops_params).call()


class ProtocolInComplete(Exception):
    def __init__(self, err='protocol definition is incomplete'):
        Exception.__init__(self, err)


class ProtocolUndefined(Exception):
    def __init__(self, err='could not find protocol definition in config center'):
        Exception.__init__(self, err)
