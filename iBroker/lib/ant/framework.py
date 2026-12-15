"""
Ant框架核心业务逻辑

@created 2020-3-26
"""
import inspect
import time

from .. import logger, context, config, environment
from .. import common, ddp, validator, message
from . import util
from ..exception import LogicException
from ..sdk import ingressudp


def main(event, ctx):
    """
    云函数入口逻辑调用
    :param event:
    :param ctx:
    :return:
    """
    print(event)
    stime = time.time()
    data = None
    code = 0
    errmsg = ""
    stacktrace = ""
    reqdata = ""
    srctype = ""
    module_name = ""
    environment.set_ant_framework(True)
    try:
        # 环境初始化，用于跟踪同一个线程执行下的一系列相关访问操作
        context.build_context()

        # 首先进行一次SDK版本号的上报
        ingressudp.upload_sdk_version("scf")

        # 定位目标逻辑
        reqdata, srctype = util.get_request_data(event)
        raw_module_name = util.get_module(reqdata)
        raw_method_name = util.get_method(reqdata)
        ext_info = util.get_ext_info(reqdata)
        context.set_context_extend_data({
            "ExtInfo": ext_info
        })

        # 认为触发源是HTTP调用请求
        parent_pkg = "com.api"
        if srctype == "cron":
            # 认为源为定时任务类型
            parent_pkg = "com.cron"

        # 针对Module字段进行兼容性转换
        # 这主要是为了针对之前模块名称需要首字母大写的命名规范（在python中模块和函数名称首字母大写不合规范）
        # 比如，传入 ModuleName，可以兼容对应找到 open_module_name的模块定义(即open_module_name.py文件)
        real_module_name = util.get_real_module_name(parent_pkg, raw_module_name)
        module_path = parent_pkg + "." + real_module_name

        # 同样，针对Method字段进行兼容性转换
        real_method_name = util.get_real_method_name(module_path, raw_method_name)

        func = common.get_callable_func(module_path, real_method_name)

        # if func.__code__.co_argcount != 3:
        if len(inspect.getfullargspec(func).args) != 3:
            # 请求的目标API逻辑定义, 定义的参数个数不合法
            raise Exception(
                "the api function logic ({}.{}) must define 3 parameters".format(real_module_name, real_method_name))

        # 定位 Data 数据定义规则
        rules = ddp.parser(func.__doc__, True)

        # 根据规则对用户请求的数据进行预校验
        # 减轻在具体的业务逻辑中对数据校验的工作量
        validator.data_checker(reqdata.get("Data", {}), rules)

        # 如果请求数据中指定了版本号，则校验版本号是否匹配
        util.check_version(reqdata)

        # 执行目标逻辑
        # data = Test.Demo(reqdata, event, ctx)
        data = func(reqdata, event, ctx)
    except LogicException as err:
        # 业务逻辑异常处理
        code = err.get_code()
        errmsg = err.get_message()
        stacktrace = common.get_trace_stack()

    except Exception as err:  # pylint: disable=broad-except
        # 其它所有非具体业务逻辑抛出的异常处理
        code = 500
        errmsg = str(err)
        stacktrace = common.get_trace_stack()
        # 记录错误日志并发送异常告警
        # (如果configs/com-config.conf配置文件中的配置项EnableInnerExceptionAlarm设置为1时发送告警)
        inner_error_alarm(errmsg + "\nTrace Stack:\n" + stacktrace, code)

    # 最终返回的数据
    response = {
        # "isBase64Encoded": False,  # form serverlesss framework
        # "status_code": 200,  # for serverless framework
        # "headers": {"Content-Type": "text/json"},
        "Return": code,
        "Details": errmsg,
        "Data": data,
        "ProcInfo": {
            "RecTime": common.timestamp_to_date(stime),
            "RespTime": common.timestamp_to_date(time.time()),
            "DurationSec": common.diff_now_before_time(stime),  # 响应时间
        }

    }
    if stacktrace and code == 500:
        response["StackTrace"] = stacktrace

    request_id = ctx.get("request_id", "")
    # 记录访问流水日志
    logger.u_log_api_access(reqdata, response, common.diff_now_before_time(stime),
                            {"logic_path": module_name, "src_type": srctype}, request_id, trace_stack=stacktrace)

    # 将结果记录到redis中
    util.set_result_to_redis(request_id, response)

    # 删除上下文环境数据
    context.remove_context()
    return response


def inner_error_alarm(errmsg: str, code: int):
    """
    系统异常告警(即所有的通过Exception捕获的异常)
    :param errmsg:
    :param code:
    :return:
    """
    try:
        # 考虑记录错误日志以及发送告警信息
        logger.u_log_system_error(errmsg, "SCFInnerException", True)

        enableInnerExceptionAlarm = config.get_local_config_string("EnableInnerExceptionAlarm", "0", False)
        if int(enableInnerExceptionAlarm) == 0:
            return

        # 发送告警
        message.send_system_alarm("SCF业务逻辑异常告警({})".format(code), errmsg)
    except Exception as err:  # pylint: disable=broad-except
        logger.u_log_system_error(str(err))
