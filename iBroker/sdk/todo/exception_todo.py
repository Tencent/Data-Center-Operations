# -*- coding: utf-8 -*-

from iBroker.sdk.todo.todo_base import AjaxTodoBase
from iBroker.sdk.workflow.workflow import WorkflowTaskRetry, WorkflowContinue
from iBroker.sdk.todo.netops_todo import GnetopsTodoEnd

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'


class AjaxExceptionTodo(AjaxTodoBase):
    PROTOCOL_KEY = 'nbroker.protocol.AjaxExceptionTodo'

    def __init__(self):
        super().__init__()
        # self.parsed_data['exception'] = self.ctx.variables.get('exception_' + self.ctx.task_id,
        #                                                        'exception not defined in flow var')

    def start(self):
        pass

    def update(self, process_data, process_user):
        pass

    def end(self, process_data, process_user):
        GnetopsTodoEnd(self.ctx.task_id)
        if process_data["exception_todo"] == 1:
            WorkflowTaskRetry(self.ctx.instance_id, self.ctx.task_id).call()
        elif process_data["exception_todo"] == 0:
            WorkflowContinue(self.ctx.task_id).call()
        else:
            pass
