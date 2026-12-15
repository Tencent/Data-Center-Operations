import time
import json
from datetime import datetime

from iBroker.sdk.task.context import get_context
from iBroker.logone import logger
from iBroker.lib.logger import u_log_detail
from iBroker.lib.sdk import flowgw
from iBroker.sdk import settings
from iBroker.sdk.cache.redis_module import get_redis_client
from iBroker.lib import exception
from iBroker.lib import config as sdk_config

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'


def _flow_call(obj, flow_method):
    """Flowable 通用请求封装，供两个调用基类复用。"""
    data = {
        "HttpMethod": obj.DEFAULT_METHOD,
        "LogTitle": obj.__class__.__name__,
        "TargetSvcInfo": {
            "SvcKey": flowgw.get_flow_svckey()
        },
        "Uri": obj.call_suffix.lstrip("service"),
    }
    if obj.svc_key:
        data["TargetSvcInfo"]["SvcKey"] = obj.svc_key

    if not settings.SDK_STANDALONE and obj.ctx.instance_id and not obj.EOP_PASS and \
            obj.DEFAULT_METHOD != 'GET':
        signal = get_redis_client().get(obj.ctx.instance_id + ':light_signal')
        if signal:
            signal = signal.decode("utf-8")
            if signal == '1' and obj.ctx.eop_flag == '0':
                raise exception.EopException("收到红绿灯信号，中断该步骤执行")

    if obj.payload:
        data["BodyData"] = json.dumps(obj.payload)
        # action: str, method: str, data: dict = None, ext_data: dict = None, timeout: int = 60
    if obj.exception_raise:
        res = flowgw.request(action="Flow", method=flow_method, data=data)
    else:
        try:
            res = flowgw.request(action="Flow", method=flow_method, data=data)
        except Exception as exp:  # pylint: disable=broad-except
            print(exp)
            return None
    return res

    # wait_time = 0.2
    # if get_context().test_flag:
    #     return
    # if os.environ.get("PROJECTFLAG", "") == "iBroker-overlay":
    #     wait_time = random.randint(5, 10) / 5
    # for _ in range(10):
    #     res = flowgw.request()
    #     if 300 > int(obj.response_code) >= 200:
    #         return res
    #     if int(obj.response_code) >= 500:
    #         if obj.resp.text.find("expression") != -1:
    #             raise Exception(str(res))
    #     time.sleep(wait_time)
    # if int(obj.response_code) >= 500:
    #     raise Exception(str(res))


class WorkflowBaseCall(object):
    """
    Flowable流程引擎调用基类
    """
    DEFAULT_METHOD = "POST"
    call_suffix = ""
    payload = None
    exception_raise = True
    EOP_PASS = False
    svc_key = None

    def __init__(self):
        self.ctx = get_context()

    def call(self, method=None):
        """
        对于流程引擎的请求，由于乐观锁的问题，采取单独的请求模式，对于请求异常重试60次
        :param method:
        :return:
        """
        return _flow_call(self, "CommonProxy")


class WorkflowBaseNoRetryCall(object):
    """
    Flowable流程引擎调用基类(不允许失败重试)
    """
    DEFAULT_METHOD = "POST"
    call_suffix = ""
    payload = None
    exception_raise = True
    EOP_PASS = False
    svc_key = None

    def __init__(self):
        self.ctx = get_context()

    def call(self, method=None):
        """
        不允许失败重试的流程引擎请求走 CommonProxyNoRetry。
        :param method:
        :return:
        """
        return _flow_call(self, "CommonProxyNoRetry")


def construct_var(variables_map):
    variables_list = []
    if not variables_map:
        return variables_list
    for key, value in variables_map.items():
        variables_unit = {
            "name": key,
            "type": "",
            "value": value,
        }
        if isinstance(value, str):
            variables_unit["type"] = "string"
        elif isinstance(value, bool):
            variables_unit["type"] = "boolean"
        elif isinstance(value, int):
            if abs(value) < 2147483647:
                variables_unit["type"] = "integer"
            else:
                variables_unit["type"] = "long"
        elif isinstance(value, float):
            variables_unit["type"] = "double"
        elif isinstance(value, list):
            variables_unit["type"] = "json"
        elif isinstance(value, tuple):
            variables_unit['type'] = 'json'
        elif isinstance(value, dict):
            variables_unit["type"] = "json"
        else:
            variables_unit["type"] = "string"
        variables_list.append(variables_unit)
    return variables_list


class WorkflowContinue(WorkflowBaseCall):
    """
    完成流程节点
    """

    def __init__(self, task_id, variables_map=None, exception_raise=True):
        """

        :param task_id: 需要完成的流程的任务ID号
        """
        super(WorkflowContinue, self).__init__()
        self.exception_raise = exception_raise
        self.payload = {"action": "complete", "variables": construct_var(variables_map)}
        self.call_suffix = 'service/runtime/tasks/{}'.format(task_id)
        self.variables_map = variables_map
        self.task_id = task_id

    def call(self, method=None):
        if not self.task_id:
            return
        if self.ctx.test_flag and self.payload:
            self.ctx.param.update(self.payload)
            return
        # if self.variables_map:
        #     from iBroker.sdk.cache.redis_module import get_redis_client
        #     for key, value in self.variables_map.items():
        #         get_redis_client().setex(name=str(self.ctx.instance_id) + ":" + str(key), value=json.dumps(value),
        #                                  time=10)
        return super(WorkflowContinue, self).call()


class WorkflowStart(WorkflowBaseCall):
    """
    启动流程
    """

    def __init__(self, process_name, variables: list = None):
        super(WorkflowStart, self).__init__()
        self.call_suffix = 'service/runtime/process-instances'
        variables_map = {

        }
        for var_info in variables:
            variables_map[var_info.get("name")] = var_info.get("value")
        variables_list = construct_var(variables_map)
        self.payload = {
            "processDefinitionKey": process_name,
            "variables": variables_list
        }


class WorkflowVarUpdate(WorkflowBaseCall):
    DEFAULT_METHOD = 'PUT'
    EOP_PASS = True

    def __init__(self, instance_id, variables: dict, exception_raise=True):
        super(WorkflowVarUpdate, self).__init__()
        self.exception_raise = exception_raise
        self.call_suffix = 'service/runtime/process-instances/{}/variables'.format(instance_id)
        self.payload = construct_var(variables)
        self.instance_id = instance_id
        self.variables = variables

    def call(self, method=None, safe_update=False, safe_wait_time=5):
        if not self.instance_id:
            return
        if self.ctx.test_flag and self.payload:
            self.ctx.param.update(self.payload)
            return
        result = super(WorkflowVarUpdate, self).call()
        if safe_update:
            now_ts = time.time()
            update_status = False
            while time.time() - now_ts < safe_wait_time and not update_status:
                update_status = _safe_var_check(self.ctx.instance_id, self.variables)
                if not update_status:
                    time.sleep(0.1)
            if not update_status:
                logger.warn(f'更新变量超时. 更新等待时间: {safe_wait_time}. 更新变量: {self.variables}')

        # if self.variables and result is not None:
        #     # 进入热点数据池
        #     from iBroker.sdk.cache.redis_module import get_redis_client
        #     for key, value in self.variables.items():
        #         get_redis_client().setex(name=str(self.instance_id) + ":" + str(key),
        #         value=json.dumps(value), time=10)
        return result


class WorkflowHistoricVarQuery(WorkflowBaseCall):
    """查询某个流程实例的信息(历史数据)
    """
    DEFAULT_METHOD = 'POST'

    def __init__(self, instance_id):
        super(WorkflowHistoricVarQuery, self).__init__()
        self.call_suffix = 'service/query/historic-complex-variable-instances?size=500'
        self.payload = {'processInstanceId': instance_id}


class WorkflowVarQuery(WorkflowBaseCall):
    DEFAULT_METHOD = 'GET'

    def __init__(self, instance_id, exception_raise=True):
        super(WorkflowVarQuery, self).__init__()
        self.exception_raise = exception_raise
        self.call_suffix = 'service/runtime/process-instances/{}/complexvariables'.format(instance_id)
        self.instance_id = instance_id
        self.exception_raise = False

    # def call(self, method=None):
    #     workflow_var = super(WorkflowVarQuery, self).call()
    #     if self.instance_id:
    #         from iBroker.sdk.cache.redis_module import get_redis_client
    #         hot_key_list = get_redis_client().keys(self.instance_id + ":*")
    #
    #         if hot_key_list:
    #             temp_hot_key_map = {
    #
    #             }
    #             for key_info in hot_key_list:
    #                 try:
    #                     key_info = key_info.decode("utf-8")
    #                     key_value = get_redis_client().get(key_info)
    #                     if key_value:
    #                         if key_value.decode("utf-8"):
    #                             if key_value.decode("utf-8") == "None":
    #                                 key_value = None
    #                             else:
    #                                 key_value = json.loads(key_value.decode("utf-8"))
    #                             temp_hot_key_map[":".join(key_info.split(":")[1:])] = key_value
    #                 except json.JSONDecodeError as error:
    #                     print(error)
    #                     logger.info("异常数据:" + str(key_value))
    #             if workflow_var:
    #                 workflow_var.update(temp_hot_key_map)
    #     return workflow_var


class WorkflowVarGet(WorkflowBaseCall):
    DEFAULT_METHOD = 'GET'

    def __init__(self, instance_id, key):
        super(WorkflowVarGet, self).__init__()
        self.call_suffix = 'service/runtime/process-instances/{}/variables/{}'.format(instance_id, key)
        self.key = key
        self.ctx = get_context()

    def call(self, method=None):
        """
        自动查询重试
        :param method:
        :return:
        """
        if self.ctx.instance_id:
            from iBroker.sdk.cache.redis_module import get_redis_client
            key_info = self.ctx.instance_id + ":" + self.key
            try:
                key_value = get_redis_client().get(key_info)
                if key_value:
                    if key_value.decode("utf-8"):
                        if key_value.decode("utf-8") == "None":
                            key_value = None
                        else:
                            key_value = json.loads(key_value.decode("utf-8"))
                        return key_value
            except json.JSONDecodeError as error:
                print(error)
                WorkflowDetailService().add_kv_table("系统异常,不影响流程运行，"
                                                     "请告知", {"异常数据": str(key_value)})
        res = super(WorkflowVarGet, self).call()
        for _ in range(10):
            if res:
                return res.get("value")
            else:
                time.sleep(0.2)
        return None


class WorkflowInstanceStop(WorkflowBaseCall):
    """
    强制停止某个流程实例
    """
    DEFAULT_METHOD = 'DELETE'

    def __init__(self, instance_id):
        super(WorkflowInstanceStop, self).__init__()
        self.call_suffix = 'service/runtime/process-instances/{}'.format(instance_id)


class WorkflowLogQuery(WorkflowBaseCall):
    """
    强制停止某个流程实例
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, instance_id):
        super(WorkflowLogQuery, self).__init__()
        self.call_suffix = 'service/history/historic-task-instances'
        self.payload = {
            'processInstanceId': instance_id
        }


class WorkflowHistoricInstanceQuery(WorkflowBaseCall):
    """
    查询某个流程实例的信息
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, instance_id):
        super(WorkflowHistoricInstanceQuery, self).__init__()
        self.call_suffix = 'service/history/historic-process-instances/{}'.format(instance_id)


def judge_flow_end(instance_id: str):
    """
    判断流程是否结束
    :param instance_id: 流程id
    :return:
    """
    data = WorkflowHistoricInstanceQuery(instance_id).call()
    if data.get("endTime"):
        return True
    else:
        return False


class WorkflowInfoQuery(WorkflowBaseCall):
    """
    查询某个正在执行流程的实例信息
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, instance_id):
        super(WorkflowInfoQuery, self).__init__()
        self.call_suffix = 'service/runtime/process-instances/{}'.format(instance_id)


class WorkflowTaskRetry(WorkflowBaseCall):
    """
    流程节点任务重试
    """
    DEFAULT_METHOD = 'POST'

    def __init__(self, instance_id, task_id):
        super(WorkflowTaskRetry, self).__init__()
        self.call_suffix = 'service/control/operate/retry'
        self.payload = {
            'instanceId': instance_id,
            'taskId': task_id
        }


class WorkflowTaskList(WorkflowBaseCall):
    """
    流程运行任务查询
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, instance_id):
        super(WorkflowTaskList, self).__init__()
        self.call_suffix = 'service/runtime/tasks?processInstanceId={}&size=1000'.format(instance_id)


class WorkflowTaskInfo(WorkflowBaseCall):
    """流程任务查询
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, task_id):
        super(WorkflowTaskInfo, self).__init__()
        self.call_suffix = 'service/runtime/tasks/{0}'.format(task_id)


class WorkflowHisTaskInfo(WorkflowBaseCall):
    """流程任务查询
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, task_id):
        super(WorkflowHisTaskInfo, self).__init__()
        self.call_suffix = 'service/history/historic-task-instances/{0}'.format(task_id)


class WorkflowTaskInfoNoRetry(WorkflowBaseNoRetryCall):
    """
    流程任务状态查询（无失败重试）
    """
    DEFAULT_METHOD = 'GET'

    def __init__(self, task_id, exception_raise=True):
        super(WorkflowTaskInfoNoRetry, self).__init__()
        self.exception_raise = exception_raise
        self.call_suffix = 'service/runtime/tasks/{0}'.format(task_id)


class WorkflowHistoricProcessInstances(WorkflowBaseCall):
    # 查询历史流程方法 通用
    DEFAULT_METHOD = 'GET'

    def __init__(self, suffix: dict = None):
        super(WorkflowHistoricProcessInstances, self).__init__()
        self.call_suffix = 'service/history/historic-process-instances'
        if suffix:
            self.call_suffix += "?"
            temp_list = []
            for key, value in suffix.items():
                temp_list.append(key + "=" + str(value))
            self.call_suffix += "&".join(temp_list)


class WorkflowVariablesWithType(WorkflowBaseCall):
    # 查询带有类型信息的流程变量列表 通用
    DEFAULT_METHOD = 'GET'

    def __init__(self, suffix: dict = None):
        super(WorkflowVariablesWithType, self).__init__()
        self.call_suffix = 'service/history/historic-variable-instances'

        # 1、processInstanceId 流程ID
        # 2、variableName 特定的流程变量名称，如果指定，则仅返回对应的一个流程变量信息，
        # 3、限制数目，最大返回流程变量数量为1000
        if not suffix:
            suffix = dict()
        suffix["size"] = "1000"

        if suffix:
            self.call_suffix += "?"
            temp_list = []
            for key, value in suffix.items():
                temp_list.append(key + "=" + str(value))
            self.call_suffix += "&".join(temp_list)


class WorkflowProcessDefinitions(WorkflowBaseCall):
    # 查询流程定义
    DEFAULT_METHOD = 'GET'

    def __init__(self, suffix: dict = None, process_definition_id=None):
        super(WorkflowProcessDefinitions, self).__init__()
        self.call_suffix = 'service/repository/process-definitions'
        if process_definition_id:
            self.call_suffix += "/{}".format(process_definition_id)
        if suffix:
            self.call_suffix += "?"
            temp_list = []
            for key, value in suffix.items():
                temp_list.append(key + "=" + str(value))
            self.call_suffix += "&".join(temp_list)


class WorkflowHistoryActivity(WorkflowBaseCall):
    # 查询流程活动任务历史
    DEFAULT_METHOD = 'GET'

    def __init__(self, suffix: dict = None):
        super(WorkflowHistoryActivity, self).__init__()
        self.call_suffix = 'service/history/historic-activity-instances'
        if suffix:
            self.call_suffix += "?"
            temp_list = []
            for key, value in suffix.items():
                temp_list.append(key + "=" + str(value))
            self.call_suffix += "&".join(temp_list)


class WorkflowInstanceDelete(WorkflowBaseCall):
    DEFAULT_METHOD = 'DELETE'

    def __init__(self, instance_id: str):
        super(WorkflowInstanceDelete, self).__init__()
        self.call_suffix = 'service/history/historic-process-instances/{processInstanceId}'.format(
            processInstanceId=instance_id)


class WorkflowDetailService:

    def __init__(self):
        self.ctx = get_context()

    def add_kv_table(self, name, kv_table):
        """
        自动为当前任务节点添加kv_table

        :param name:
        :param kv_table:
        :return:
        """
        try:
            if sdk_config.is_devcloud():
                print("【节点详情】", name, "\n", kv_table)

            if self.ctx.test_flag:
                return
            if not self.ctx.instance_id:
                return
            if type(kv_table) is dict or type(kv_table) is list:
                data = json.dumps(kv_table)
            elif type(kv_table) is str:
                data = kv_table
            else:
                data = str(kv_table)
            json_body = {
                'instance_id': self.ctx.instance_id,
                'task_id': self.ctx.task_id,
                'name': name,
                'type': 'KVTable',
                'data': data,
                'time': datetime.now().strftime(TIME_FORMAT),
                'log_name': 'kvtable',
                'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
                'system_name': 'iBroker_detail'
            }
            u_log_detail(instance_id=self.ctx.instance_id, task_id=self.ctx.task_id, type='KVTable', detail=json_body)
        except Exception:  # pylint: disable=broad-except
            logger.info('add_kv_table error kv_table:%s' % (str(kv_table)))

    def add_mixed_data_list(self, name, mixed_data_list):
        """
        自动为当前任务节点添加混合展示
        :param name:
        :param mixed_data_list: 格式：[{"name":"","type":"","value":""}], type值：Link,CmdLine,Default,Table
        :return:
        """
        try:
            if self.ctx.test_flag:
                return
            if not self.ctx.instance_id:
                return
            if type(mixed_data_list) is dict or type(mixed_data_list) is list:
                data = json.dumps(mixed_data_list)
            elif type(mixed_data_list) is str:
                data = mixed_data_list
            else:
                data = str(mixed_data_list)
            json_body = {
                'instance_id': self.ctx.instance_id,
                'task_id': self.ctx.task_id,
                'name': name,
                'type': 'MixedData',
                'data': data,
                'time': datetime.now().strftime(TIME_FORMAT),
                'log_name': 'MixedData',
                'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
                'system_name': 'iBroker_detail'
            }
            u_log_detail(instance_id=self.ctx.instance_id, task_id=self.ctx.task_id, type='MixedData', detail=json_body)
        except Exception as err:  # pylint: disable=broad-except
            print(str(err))
            logger.info('add_mixed_data_list error MixedData:%s' % (str(mixed_data_list)))

    #
    # def add_mixed_data_list(self, name, mixed_data_list):
    #     """
    #     自动为当前任务节点添加混合展示
    #     :param name:
    #     :param mixed_data_list: 格式：[{"name":"","type":"","value":""}], type值：Link,CmdLine,Default,Table
    #     :return:
    #     """
    #     try:
    #         if self.ctx.test_flag:
    #             return
    #         if not self.ctx.instance_id:
    #             return
    #         if type(mixed_data_list) is dict or type(mixed_data_list) is list:
    #             data = json.dumps(mixed_data_list)
    #         elif type(mixed_data_list) is str:
    #             data = mixed_data_list
    #         else:
    #             data = str(mixed_data_list)
    #         json_body = {
    #             'instance_id': self.ctx.instance_id,
    #             'task_id': self.ctx.task_id,
    #             'name': name,
    #             'type': 'MixedData',
    #             'data': data,
    #             'time': datetime.now().strftime(TIME_FORMAT),
    #             'log_name': 'MixedData',
    #             'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
    #             'system_name': 'iBroker_detail'
    #         }
    #         u_log_detail(instance_id=self.ctx.instance_id, task_id=self.ctx.task_id,
    #                     type='MixedData', detail=json_body)
    #     except Exception as err:  # pylint: disable=broad-except
    #         print(str(err))
    #         logger.info('add_mixed_data_list error MixedData:%s' % (str(mixed_data_list)))

    def add_task_url(self, name, description, url):
        """自动为当前任务节点添加kv_table

        :param name:
        :param kv_table:
        :return:
        """
        # self.var_init()
        # log_time = datetime.now().strftime(TIME_FORMAT)
        # self.task_detail.append(
        #     {'name': name, 'type': 'TaskUrl', 'data': {'任务描述': description, '任务链接': url}, 'time': log_time})
        # WorkflowVarUpdate(self.ctx.instance_id, {self.detail_key: self.task_detail}).call()
        try:
            if self.ctx.test_flag:
                return
            if not self.ctx.instance_id:
                return
            data = {'任务描述': description, '任务链接': url}
            json_body = {
                'instance_id': self.ctx.instance_id,
                'task_id': self.ctx.task_id,
                'name': name,
                'type': 'TaskUrl',
                'data': json.dumps(data),
                'time': datetime.now().strftime(TIME_FORMAT),
                'log_name': 'TaskUrl',
                'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
                'system_name': 'iBroker_detail'
            }
            u_log_detail(instance_id=self.ctx.instance_id, task_id=self.ctx.task_id, type='TaskUrl', detail=json_body)
        except Exception:  # pylint: disable=broad-except
            logger.info('add_TaskUrl error description:%s url:%s' % (str(description), url))

    def add_info_table(self, name, info_table):
        """自动为当前任务节点添加展示数据表

        :param name:
        :param info_table:
        :return:
        """
        try:
            if self.ctx.test_flag:
                return
            if not self.ctx.instance_id:
                return
            json_body = {
                'instance_id': self.ctx.instance_id,
                'task_id': self.ctx.task_id,
                'name': name,
                'type': 'Table',
                'data': json.dumps(info_table),
                'time': datetime.now().strftime(TIME_FORMAT),
                'log_name': 'Table',
                'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
                'system_name': 'iBroker_detail'
            }
            u_log_detail(instance_id=self.ctx.instance_id, task_id=self.ctx.task_id, type='Table', detail=json_body)
        except Exception:  # pylint: disable=broad-except
            logger.info('add_kv_table error name:%s info_table:%s' % (str(name), str(info_table)))

    def add_raw_html(self, name, raw_html):
        """自动为当前任务节点添加原始HTML内容

        :param name:
        :param raw_html:
        :return:
        """
        try:
            if self.ctx.test_flag:
                return
            json_body = {
                'instance_id': self.ctx.instance_id,
                'task_id': self.ctx.task_id,
                'name': name,
                'type': 'InnerHTML',
                'data': raw_html,
                'time': datetime.now().strftime(TIME_FORMAT),
                'log_name': 'InnerHTML',
                'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
                'system_name': 'iBroker_detail'
            }
            u_log_detail(instance_id=self.ctx.instance_id, task_id=self.ctx.task_id, type='InnerHTML', detail=json_body)
        except Exception:  # pylint: disable=broad-except
            logger.info('add_kv_table error name:%s info_table:%s' % (str(name), str(raw_html)))


def _safe_var_check(instance_id, var_dict):
    variables = WorkflowVarQuery(instance_id).call()
    for k, v in var_dict.items():
        now_v = variables.get(k)
        if now_v != v:
            return False
    return True
