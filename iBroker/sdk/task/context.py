"""
Getting context data in co-routine local
"""
import threading
from datetime import datetime

from iBroker.common.utils import new_call_id
from iBroker.lib import cache  # pylint: disable=unused-import
from iBroker.sdk.task.context_data import _CONTEXT_


class TaskContext(object):
    """
    Task context data. reflection from service_name to service_ins
    """

    def __init__(
            self, service_cls, method_name, instance_id=None, task_id=None,
            args=None, kwargs=None, req_ctx=None, variables=None
    ):
        # reflected service cls
        if req_ctx is None:
            req_ctx = {}
        self.service_cls = service_cls
        self.method = method_name

        self.instance_id = instance_id if instance_id else req_ctx.get('instanceId')
        self.task_id = task_id if task_id else req_ctx.get('taskId')
        self.args = args if args is not None else ()
        self.kwargs = kwargs if kwargs is not None else {}
        self.metadata = req_ctx
        self.correlation_id = self.metadata.get('correlation_id', new_call_id())
        self.parent = req_ctx.get('parent_id', None)
        self.parent_task = req_ctx.get('parent_task_id', None)
        self.ident_id = threading.get_ident()
        self.eop_flag = req_ctx.get('eop_flag', '0')
        self.param = req_ctx.get('variables', None)
        self.test_flag = req_ctx.get('test_flag', None)
        self.svckey = req_ctx.get('svckey', None)

        # record task start time
        self.task_start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def __str__(self):
        return '%s %s %s %s' % (self.instance_id, self.correlation_id, self.service_cls, self.method)

    @property
    def full_call_id(self):
        return '{}.{}.{}'.format(self.service_cls, self.method, self.correlation_id)

    def __repr__(self):
        cls_name = type(self).__name__
        return '<{} [{}.{}] at 0x{:x}>'.format(
            cls_name, self.service_cls, self.method, id(self))

    def get_var(self, key, default_val=None):
        """
        获取某个流程变量
        :param key: 关键字
        :param default_val: 默认值.
        :return:
        """
        from iBroker.sdk.workflow.workflow import WorkflowVarGet
        try:
            var = WorkflowVarGet(self.instance_id, key).call()
            if var is None and default_val is not None:
                var = default_val
        except Exception:  # pylint: disable=broad-except
            var = default_val
        finally:
            return var

    @property
    def variables(self):
        """流程实例变量查询，对应查询的是runtime的实例的变量表。
        如果流程实例已经结束了，本接口无法正确返回值

        :return:runtime流程变量表
        """
        if self.param:
            return self.param
        from iBroker.sdk.workflow.workflow import WorkflowVarQuery
        res = WorkflowVarQuery(self.instance_id).call()
        if not res:
            return {}
        return res

    @property
    def ajax_variables(self):
        """流程实例变量查询，先确认流程实例的状态，如果已经结束，则查询历史接口；
        否则查询runtime接口。建议用在待办配置上

        :return:优先返回runtime流程变量表，否则返回historic流程变量表
        """
        from iBroker.sdk.workflow.workflow import WorkflowHistoricVarQuery, WorkflowVarQuery, \
            WorkflowHistoricInstanceQuery
        instance_status = WorkflowHistoricInstanceQuery(self.instance_id).call()
        if instance_status and instance_status.get('endTime'):
            return WorkflowHistoricVarQuery(self.instance_id).call()
        else:
            return WorkflowVarQuery(self.instance_id).call()

    @property
    def cache_param(self):
        """流程实例变量查询，先确认流程实例的状态，如果已经结束，则查询历史接口；
        否则查询runtime接口。建议用在待办配置上

        :return:优先返回runtime流程变量表，否则返回historic流程变量表
        """
        from iBroker.sdk.workflow.workflow import WorkflowHistoricVarQuery, WorkflowVarQuery, \
            WorkflowHistoricInstanceQuery
        instance_status = WorkflowHistoricInstanceQuery(self.instance_id).call()
        if instance_status and instance_status.get('endTime'):
            return WorkflowHistoricVarQuery(self.instance_id).call()
        else:
            return WorkflowVarQuery(self.instance_id).call()

    @property
    def parent_variables(self):
        from iBroker.sdk.workflow.workflow import WorkflowVarQuery
        # if not self.parent:
        #     return {}
        return WorkflowVarQuery(self.parent).call()


def get_context() -> TaskContext:
    """ 获取nBroker当前任务下的上下文变量信息

    :return: `TaskContext`对象，保存了流程相关的上下文信息
    """
    return _CONTEXT_.get(threading.get_ident(), TaskContext('StandaloneService', 'empty_method'))
