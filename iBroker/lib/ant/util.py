import importlib
import json
import re

from .. import common, exception
from .. import dic, ddp, logger
from ..sdk import redis
from ..exception import LogicException, EC_INNER_ERR


def get_request_data(event: dict):
    """
    从event中获取用户的请求数据
    :param event:
    :return:
    """
    if "Module" in event and "Method" in event:
        # 认为是SDK的方式直接请求
        return event, 'api'
    elif "Type" in event and "TriggerName" in event and "Message" in event:
        # 认为是定时任务的触发方式
        message = dic.get(event, "Message", None, "crontab Message info is required.")
        if isinstance(message, dict):
            return message, 'cron'
        else:
            return json.loads(message), 'cron'
    else:
        # 认为是HTTP网关的方式请求
        body = dic.get(event, "body", None, "request data is required.")
        return json.loads(body), 'api'


def get_module(reqdata: dict) -> str:
    """
    获取模块
    :param reqdata:
    :return:
    """
    return dic.get(reqdata, "Module", "", "field Module is required")


def get_method(reqdata: dict) -> str:
    """
    获取方法名称
    :param reqdata:
    :return:
    """
    return dic.get(reqdata, "Method", "", "field Method is required")


def get_version(reqdata: dict) -> str:
    """
    获取版本号
    :param reqdata:
    :return:
    """
    return dic.get(reqdata, "Version", "")


def get_ext_info(reqdata: dict) -> dict:
    """
    获取API传入的扩展信息，要求必须为一个字典类型
    :return:
    """
    key = "ExtInfo"
    ext_info = reqdata.get(key, None)
    if not ext_info:
        # 不存在或为空
        return dict()
    if not isinstance(ext_info, dict):
        # 如果传入了ExtInfo信息，则必须是一个字典类型
        raise exception.LogicException("传入的ExtInfo必须为map类型的数据结构", 403)
    return ext_info


def get_api_all_info(module_name: str, method: str) -> dict:
    """
    获取某个API逻辑的所有相关信息, 包括
    1. 请求参数/返回数据定义
    2. API标题
    3. API说明描述
    4. 版本号
    5. 作者
    :param module_name:
    :param method:
    :return:
    """
    # 定位模块名中具体的函数名称
    modobj = importlib.import_module("com.api." + module_name)

    func = getattr(modobj, method)
    if not hasattr(func, '__call__') or not hasattr(func, '__code__'):
        return {}
    if func.__code__.co_argcount != 3:
        # 接收的参数个数不为3, 不符合接口定义条件
        return {}

    # 从注释中定义API标题, 即 //{title:xxx} 中的xxx内容
    title = ""
    desc = ""
    desc_started = False
    version = ""
    author = ""
    tag = ""
    comment = str(func.__doc__)
    arr = comment.split("\n", -1)
    if len(arr) > 0:
        for line in arr:
            rawline = line
            line = line.strip()
            if len(line) > 0:
                # 尝试分离出标题
                if line.startswith("//{title"):
                    obj = re.search(r'^//{title:\s*(.*?)\s*\}', line, re.I)
                    if obj is not None:
                        title = obj.group(1)

                # 尝试分离出版本号
                if line.startswith("//{version"):
                    obj = re.search(r'^//{version:\s*(.*?)\s*\}', line, re.I)
                    if obj is not None:
                        version = obj.group(1)

                # 尝试分离出作者
                if line.startswith("//{author"):
                    obj = re.search(r'^//{author:\s*(.*?)\s*\}', line, re.I)
                    if obj is not None:
                        author = obj.group(1)

                # 分离API的tag信息
                if line.startswith("//{tag"):
                    obj = re.search(r'^//{tag:\s*(.*?)\s*\}', line, re.I)
                    if obj is not None:
                        tag = obj.group(1)

                # 尝试分离出API DESC
                if line.startswith("//{API_DESC}"):
                    desc_started = True
                else:
                    if desc_started:
                        if line.startswith("//{END}"):
                            desc_started = False
                        else:
                            desc = desc + rawline + "\n"

    api_item = {"Title": title,
                "Module": common.trim_prefix(module_name, "open_"),
                "Method": common.trim_prefix(method, "open_"),
                "Version": version,
                "Author": author,
                "Tag": tag,
                "Description": desc,
                "ErrMsg": ""}

    # 解析出API的具体协议定义
    try:
        if len(version) == 0:
            raise LogicException("function api logic does not specify a version number", EC_INNER_ERR)

        api_item['RequestDataRules'] = ddp.parser(comment, True)
        api_item['ResponseDataRules'] = ddp.parser(comment, False)
    except LogicException as err:
        # doc解析出错
        api_item['ErrMsg'] = "[{}]{}".format(err.get_code(), err.get_message())

    return api_item


def check_version(reqdata: dict):
    """
    检查请求数据的版本号
    :param reqdata:
    :return:
    """
    # bug
    # TODO
    version = get_version(reqdata)
    if len(version) > 0:
        module = get_real_module_name("com.api", get_module(reqdata))
        method = get_real_method_name("com.api.{}".format(module), get_method(reqdata))
        info = get_api_all_info(module, method)
        if len(info) == 0:
            raise LogicException("fetch api info failed, logic({}.{}) is not api".format(module, method),
                                 EC_INNER_ERR)
        if len(info['ErrMsg']) > 0:
            raise LogicException("fetch api info failed, logic({}.{}): {}".format(module, method, info['ErrMsg']),
                                 EC_INNER_ERR)
            # 版本比对
        if info['Version'] != version:
            raise LogicException(
                "the api function logic({}.{}) Version is not matched({} != {})".format(module, method, version,
                                                                                        info['Version']),
                EC_INNER_ERR)


def get_real_module_name(pkg: str, raw_name: str) -> str:
    """
    :open
    :classify 模块管理
    :desc 通过请求协议中传入原始的Module字段值，尝试定位实际的模块名称，规则如下:
    1. 完全匹配者合法
    2. value -> open_value 合法
    3. Value -> open_value 合法

    如果定位失败，则原样返回
    :param pkg:
    :param raw_name:
    :return:
    """
    name = raw_name

    if common.is_modulepath_exists(pkg + "." + raw_name):
        # 精确匹配成功
        return raw_name

    if re.search(r'[A-Z]', raw_name):
        name = common.camel_to_underscore(raw_name)
        if common.is_modulepath_exists(pkg + "." + name):
            # 转为下划线再次匹配，成功
            return name

    name = "open_" + name
    if common.is_modulepath_exists(pkg + "." + name):
        # 加上open_前缀，匹配成功
        return name

    # 匹配失败，直接异常
    msg = "Module ({}) does not exist in system".format(raw_name)
    raise exception.LogicException(msg, exception.EC_INNER_ERR)


def get_real_method_name(modulename: str, raw_funcname: str) -> str:
    """
    :open
    :classify 模块管理
    :desc 通过请求协议中传入的原始Method字段值，尝试定位相应模块内实现的函数名称，规则如下
    1. 完全匹配者合法
    2. value -> open_value 合法
    3. Value -> open_value 合法

    如果定位失败，则原样返回
    :param modulename: 为实现的模块完路径，比如com.api.open_test
    :param raw_funcname:
    :return:
    """
    funcname = raw_funcname
    if not common.is_modulepath_exists(modulename):
        # 说明模块不存在，直接返回函数名
        return raw_funcname

    obj = importlib.import_module(modulename)
    if common.is_callable(obj, funcname):
        # 匹配成功
        return funcname

    if re.search(r'[A-Z]', raw_funcname):
        funcname = common.camel_to_underscore(raw_funcname)
        if common.is_callable(obj, funcname):
            # 转为下划线再次匹配，成功
            return funcname

    funcname = "open_" + funcname
    if common.is_callable(obj, funcname):
        return funcname

    # 匹配失败，直接异常
    msg = "Module({}) - Method ({}) does not exist in system".format(modulename, raw_funcname)
    raise exception.LogicException(msg, exception.EC_INNER_ERR)


def set_result_to_redis(request_id: str, respdata: dict):
    """
    设置云函数执行结果到redis中，其中key为request_id
    :param request_id:
    :param respdata:
    :return:
    """
    if not request_id:
        return
    if isinstance(respdata, dict):
        logtitle = "RedisSetResult"
        try:
            ckey = "AntScfResultSet" + request_id
            rds = redis.OpRedis()
            rds.setex(ckey, json.dumps(respdata), 600)
        except exception.LogicException as err:
            logger.u_log_system_error("[redis]{}[{}]".format(err.get_message(), err.get_code()), logtitle)
        except Exception as err:  # pylint: disable=broad-except
            logger.u_log_system_error("[redis]{}".format(str(err)), logtitle)
