#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/6/3 15:41

# @Site    :
# @File    : todo_base.py


# 说明：模块名 / 类常量 / 关键字参数沿用既有 SDK 公开约定，重命名会破坏调用方。
# pylint: disable=invalid-name

import copy
import json
from datetime import datetime, timedelta  # pylint: disable=unused-import

from jinja2 import Template
from iBroker.lib import config
from iBroker.lib import curl
from iBroker.lib import exception
from iBroker.lib import mysql
from iBroker.logone import logger
from iBroker.sdk.cache.redis_module import get_redis_client
from iBroker.sdk.conf_center.apollo_helper import get_value
from iBroker.sdk.task.context import get_context
from iBroker.sdk.todo.netops_todo import GnetopsTodoCreate, GnetopsTodoReassign, WxGnetopsTodoCreate
from iBroker.sdk.workflow.workflow import WorkflowVariablesWithType
from ..workflow.workflow import WorkflowVarQuery, WorkflowVarUpdate, WorkflowHistoricVarQuery, \
    WorkflowHistoricInstanceQuery, WorkflowHisTaskInfo

ISO_TIME_FORMAT = '%Y-%m-%dT%H:%M:%S.%fZ'


def common_interceptor(exc):
    ctx = get_context()
    WorkflowVarUpdate(ctx.instance_id, {'exception_%s' % ctx.task_id: str(exc)}).call()
    NetOpsTodoCreateProxy().create('AjaxExceptionTodo', '通用系统异常处理')
    return True


class _AjaxTodoBase:
    """创建流程中待办的基类，实现一套基础的创建/更新/查询/结束方法接口。"""


    PROTOCOL_KEY = 'nbroker.protocol.AjaxTodoBase'

    def __init__(self):
        self.ctx = get_context()
        self.allocated_user = self.allocate_user()
        self.is_end = 1
        self.parsed_data = {'ctx': self.ctx, 'is_end': self.is_end}

    def start(self):
        """
        启动待办项的初始化，必要动作可以在这里实现，例如通知用户，发送邮件等等
        :return:
        """
        raise NotImplementedError

    def update(self, process_data, process_user):
        """
        更新待办项进展
        :return:
        """
        raise NotImplementedError

    def query(self):
        """
        查询待办协议渲染后的结果
        :return:
        """
        return self.parse()

    def end(self, process_data, process_user):
        """
        结束当前待办节点
        :return:
        """
        raise NotImplementedError


class WxAjaxTodoBase(_AjaxTodoBase):
    """
    创建流程中待办的基类，实现一套基础的创建/更新/查询/结束方法接口。
    """
    def parse(self):
        """
        通过配置中心协议，渲染对应数据
        :return:
        """
        return_data = {}
        protocol_data = WorkflowVarQuery(self.ctx.instance_id).call().get("protocol_wx_data." + self.ctx.task_id, None)
        if not protocol_data:
            protocol_data = get_redis_client().get("netopswx:todo:{}".format(self.ctx.task_id))
            if protocol_data:
                protocol_data = protocol_data.decode("utf-8")
        if not protocol_data:
            protocol_instance = copy.copy(json.loads(get_value(self.PROTOCOL_KEY)))
        else:
            # protocol_data = protocol_data.replace("\"", "")
            if type(protocol_data) == str:
                protocol_instance = json.loads(protocol_data)
            else:
                protocol_instance = protocol_data

        form_config = protocol_instance["operate_form_schema"]["formConfig"]
        form_data = protocol_data["operate_form_schema"]["formData"]
        if "expand" in form_config:
            reqdata = form_config["expand"]
            reqdata["list"] = json.loads(reqdata["list"])
            reqdata = {"expand": json.dumps(reqdata)}
            url = config.get_config_string("wx_todo_url")
            resp = curl.post("{}-{}".format("otob", "wx-todo-get-expand"), "otob", url, json.dumps(reqdata),
                             retry_num=2)
            if int(resp.status_code) == 200 and "value" in resp.json():
                return_data["formHtml"] = resp.json().get("value")
            else:
                raise exception.LogicException("expand内容远端解析失败")
        if "name" in form_config:
            return_data["formName"] = form_config["name"]
        if "formKey" in form_config:
            return_data["formKey"] = form_config["formKey"]
        if "diyJs" in form_config:
            return_data["diyJs"] = form_config["diyJs"]
        var = self.ctx.variables
        for key in form_data:
            form_data[key] = var.get(key)
        # if view_key not in ["expand","name","formKey","diyJs"]:
        #     protocol_instance[view_key]["testTable"]["instId"] = self.ctx.instance_id
        #     protocol_instance[view_key]["testTable"]["taskId"] = self.ctx.task_id
        return_data["data"] = form_data

        return return_data

    def allocate_user(self):
        """
        分配用户逻辑函数，允许覆盖本方法实现派待办给别的用户。
        :return:
        """
        return 'netops'

    def transfer(self, target_user):
        """
        将待办转送至其他人
        :return:
        """
        GnetopsTodoReassign(self.ctx.task_id, target_user)


class AjaxTodoBase(_AjaxTodoBase):
    """
    创建流程中待办的基类，实现一套基础的创建/更新/查询/结束方法接口。
    """
    def _parse_entry(self, entry, key_name='data', data=None):
        """解析单个协议字段，支持流程变量占位符与 Jinja2 模板。"""
        try:
            val = entry[key_name]
            if "ctx" in entry[key_name] or "exception" in entry[key_name]:
                if "variables" in entry[key_name] or "ajax_variables" in entry[key_name]:
                    for i in ["ctx.ajax_variables.", "ctx.variables.", "{", "}", " "]:
                        val = val.replace(i, '')
                    if data:
                        parsed_data = data.get(val)
                    elif self.ctx_variables:
                        parsed_data = self.ctx_variables.get(val)
                    else:
                        parsed_data = self.ctx_variables.get(val)
                else:
                    parsed_data = Template(entry[key_name]).render(**self.parsed_data)
                return parsed_data
            parsed_data = entry[key_name]
            if entry.get('type') in ['Table', 'OrderTable', 'MultiPlot', 'Plot', 'Radio', 'Checkbox']:
                parsed_data = eval(parsed_data)
        except Exception as err:  # pylint: disable=broad-except
            logger.error(str(err))
            parsed_data = entry[key_name]
        return parsed_data

    def _resolve_context_variables(self, instance_info):
        """按流程是否已结束，载入对应的流程变量集合。"""
        if instance_info.get('endTime'):
            self.instance_status = False
            self.ctx_variables = WorkflowHistoricVarQuery(self.ctx.instance_id).call()
        else:
            self.instance_status = True
            self.ctx_variables = WorkflowVarQuery(self.ctx.instance_id, exception_raise=False).call()

    def _read_protocol_data(self, process_definition_id, task_key):
        """取流程变量中的协议数据，缺失时回退到 FOB 画图数据。"""
        if self.PROTOCOL_KEY == "nbroker.protocol.AjaxExceptionTodo":
            self.parsed_data['exception'] = self.ctx.variables.get(
                'exception_' + self.ctx.task_id, 'exception not defined in flow var')
            return get_value(self.PROTOCOL_KEY)
        protocol_data = self.ctx_variables.get("protocol_data." + self.ctx.task_id, None)
        if not protocol_data:
            fob_db_obj = mysql.new_mysql_instance("gnetops")
            flow_data = fob_db_obj.get_dictionary(
                table="scheme_deployment_version", fields=["FlowData"],
                conditions={"ProcessDefinitionId": process_definition_id})
            flow_dict = json.loads(flow_data.get("FlowData"))
            node_list = flow_dict.get("childShapes").get("nodeList")
            for node_info in node_list:
                if node_info.get("id") == task_key:
                    protocol_data = node_info.get("properties").get("variables").get("protocol_data")
                    break
        return protocol_data

    def _render_views(self, protocol_instance, views):
        """渲染 basic/todo/operate 三类视图中的动态字段。"""
        for view_key in views:
            for view_entry in protocol_instance[view_key]:
                if 'data' in view_entry:
                    view_entry['data'] = self._parse_entry(view_entry, 'data')
                if 'name' in view_entry:
                    view_entry['name'] = self._parse_entry(view_entry, 'name')
                if 'header' in view_entry:
                    view_entry['header'] = self._parse_entry(view_entry, 'header')
                if 'options' in view_entry:
                    try:
                        view_entry['options'] = self._parse_entry(view_entry, 'options')
                        for entry in view_entry["options"]:
                            if entry.get('data'):
                                entry['data'] = self._parse_entry(entry, 'data')
                            if entry.get('name'):
                                entry['name'] = self._parse_entry(entry, 'name')
                    except Exception as err:  # pylint: disable=broad-except
                        logger.error(err)

    def _render_form(self, protocol_instance, data):
        """渲染表单设计器字段。"""
        if isinstance(protocol_instance, dict) and protocol_instance.get('operate_form_data'):
            form = copy.deepcopy(protocol_instance['operate_form_data'])
            if form and isinstance(form, dict):
                try:
                    for k in form:
                        protocol_instance['operate_form_data'][k] = self._parse_entry(form, k, data)
                except Exception as err:  # pylint: disable=broad-except
                    logger.error(err)

    def parse(self, data=None):
        """
        通过配置中心协议，渲染对应数据
        :return:
        """
        self.ctx_variables = None
        views = ['basic_views', 'todo_views', 'operate_views']
        instance_info = WorkflowHistoricInstanceQuery(self.ctx.instance_id).call()
        process_definition_id = instance_info.get("processDefinitionId")
        task_info = WorkflowHisTaskInfo(self.ctx.task_id).call()
        task_key = task_info.get("taskDefinitionKey")
        self._resolve_context_variables(instance_info)
        protocol_data = self._read_protocol_data(process_definition_id, task_key)
        if not protocol_data:
            protocol_instance = copy.copy(json.loads(get_value(self.PROTOCOL_KEY)))
        else:
            protocol_instance = json.loads(protocol_data)
        self._render_views(protocol_instance, views)
        self._render_form(protocol_instance, data)
        return protocol_instance

    def allocate_user(self):
        """
        分配用户逻辑函数，允许覆盖本方法实现派待办给别的用户。
        :return:
        """
        return 'netops'

    def transfer_logic(self, process_data, now_person, target_user):
        """
        转单时用户想执行的逻辑
        :return:
        """
        pass

    def transfer(self, target_user):
        """
        将待办转送至其他人
        :return:
        """
        GnetopsTodoReassign(self.ctx.task_id, target_user)


def render_template(val: str):
    instance_data = {'ctx': get_context(), 'is_end': 1}
    parsed_data = Template(val).render(**instance_data)
    if isinstance(val, str) and ("ctx.ajax_variables" in val or "ctx.variables" in val):
        # 获取变量类型
        v_type = get_variable_type(get_context().instance_id, val)
        # 变量转换
        parsed_data = transfer_variable(v_type, parsed_data)
        return parsed_data


class WxNetOpsTodoCreateProxy:
    """
    代理工厂方法，实际会调用remoteCall来创建，可以给用户在流程图显式定义创建待办
    """
    EXC_INTERCEPTORS = [common_interceptor]

    def create(self, todo_key, todo_name=None):
        WxGnetopsTodoCreate(todo_key, todo_name)

    def todo_create(self, todo_key, todo_name=None, todo_user=None, todo_group=None, protocol_data=None, mobile=None,
                    notice=None):
        WxGnetopsTodoCreate(todo_key=todo_key, todo_name=todo_name, todo_user=todo_user, todo_group=todo_group,
                            protocol_data=protocol_data, mobile=mobile, notice=notice)


class NetOpsTodoCreateProxy:
    """
    代理工厂方法，实际会调用remoteCall来创建，可以给用户在流程图显式定义创建待办
    """
    EXC_INTERCEPTORS = [common_interceptor]

    def create(self, todo_key, todo_name=None):
        GnetopsTodoCreate(todo_key, todo_name)

    def todo_create(self, todo_key, todo_name=None, todo_user=None, todo_group=None, protocol_data=None, mobile=None,
                    notice=None, TodoDesc="", Type=""):
        """
        新创建方法，支持指定分派人或者工作包

        :param protocol_data: 流程渲染模版，为空则默认从配置中心获取
        :param mobile: 是否支持移动端待办, 0为不支持，1为支持
        :param notice: 提醒方式

        输入示例：
        {
    "key": "nbroker.protocol.AjaxFastRollBack",
    "name": "快速回退",
    "ajax_service": "AjaxFastRollBack",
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
        }
    ],
    "todo_views": [
        {
            "name": "操作指引",
            "type": "KVField",
            "data": "快速恢复配置，触发该功能流程会立即进行回切并结束流程"
        }
    ],
    "operate_views": [
        {
            "data": 1,
            "key": "confirm_msg",
            "name": "快速回退",
            "options": [
                {
                    "name": "快速回退",
                    "data": 1
                }
            ],
            "type": "Radio"
        },
        {
            "name": "提交",
            "key": "submit_msg",
            "type": "Button",
            "callback_method": "end"}]}
        :return:
        """

        GnetopsTodoCreate(todo_key=todo_key, todo_name=todo_name, todo_user=todo_user, todo_group=todo_group,
                          protocol_data=protocol_data, mobile=mobile, notice=notice, TodoDesc=TodoDesc, Type=Type)


def get_variable_type(instance_id: str, val: str):
    """
    获取流程变量类型
    """

    try:
        if "ctx.ajax_variables" not in val and "ctx.variables" not in val:
            return ""

        # 获取变量名
        for i in ["ctx.ajax_variables.", "ctx.variables.", "{", "}", " "]:
            val = val.replace(i, '')
        if not val:
            return ""

        condition = {"processInstanceId": instance_id, 'variableName': val}

        result = WorkflowVariablesWithType(condition).call()

        if result.get('data') and result['data'][0].get('variable'):
            if result['data'][0]['variable'].get('type'):
                return result['data'][0]['variable']['type']

        return ""
    except Exception as err:  # pylint: disable=broad-except
        logger.exception(err)
        return ""


def transfer_variable(v_type: str, v_value):
    """
    变量转换
    """

    try:
        if not isinstance(v_value, str):
            return v_value

        if v_type == 'string':
            return v_value
        elif v_type == 'boolean':
            if v_value in ['false', 'False', '0']:
                return False
            elif v_value in ['true', 'True', '1']:
                return True
        elif v_type == 'integer':
            return int(v_value)
        elif v_type == 'double':
            return float(v_value)
        elif v_type == 'json':
            return eval(v_value)

        return v_value
    except Exception as err:  # pylint: disable=broad-except
        logger.exception(err)
        return v_value
