"""
    基础公共逻辑封装

    @date 2019-10-30
"""
import hashlib
import importlib
import inspect
import pprint
import random
import socket
import sys
import threading
import time
import json
import re

# 私有环境配置文件名，必须存在于项目的根目录下
import traceback
import uuid
from datetime import datetime

import pytz

from . import logger, exception, pathconst
from . import filesystem
from .pathconst import *
from .exception import FuncArgsException

has_eventlet = True
try:
    # 尝试导入eventlet.corolocal，以便获取协程ID
    # 如果不存在，则忽略导入
    from threading import get_ident
except ModuleNotFoundError as err:
    has_eventlet = False
    pass


def get_root_dir() -> str:
    """获取项目的根目录绝对路径"""
    return ROOT_DIR


def string_to_list(strv: str) -> list:
    """
    根据分隔符(;,|\n)，将字符串转为一个字符串list
    """
    strv = str(strv)
    if len(strv) == 0:
        return []

    for delimiter in [",", "|", "\n"]:
        strv = strv.replace(delimiter, ";")

    listv = strv.split(";")

    # 将分隔后的列表项去掉前后空格以及空项
    listv = [v.strip() for v in listv if len(v.strip()) > 0]
    return listv


def string_to_kv(strv: str) -> dict:
    """将字符串(如：kk:vv;kkk:vvv)转换为K-V字典数组"""
    retval = {}
    itemlist = strv.split(";")
    if len(itemlist) > 0:
        for itm in itemlist:
            arr = itm.split(":")
            if len(arr) == 2:
                retval[arr[0]] = arr[1]
            else:
                raise Exception("stringToKV function parameter is invalid.")
    return retval


def kv_to_string(keyval: dict) -> str:
    """将key-value的map数据类型，转换为类似 kk:vv;kkk:vvv的字符串格式"""
    if len(keyval) == 0:
        return ""
    listv = []
    for key, val in keyval.items():
        listv.append(key + ":" + val)
    return ";".join(listv)


def empty(data) -> bool:
    """
    判断某单个数据是否为空，如果为空则返回true，否则返回false,
    可判断的数据类型范围为int, float, string, tuple, list, dictionary, set
    """
    if isinstance(data, int) or isinstance(data, float):
        return False
    if data is None or len(data) == 0:
        return True
    return False


def get_map_list_by_key(vlist: list, key: str) -> dict:
    """针对list[dict]的数据结构, 通过dict项中的某一个key值为键, 将数据转换为dict[dict]的数据结构"""
    retval = dict()
    if len(vlist) == 0:
        return retval
    for itm in vlist:
        if key in itm:
            retval[itm[key]] = itm
    return retval


def get_callable_func(module_path_name: str, method: str, argcount: int = -1):
    """
    通过模块路径以及模块中的方法名称, 获取可调用的函数
    :param module_path_name: 具体的模块路径
    :param method:
    :param argcount:
    :return:
    """
    try:
        modobj = importlib.import_module(module_path_name)

        if not hasattr(modobj, method):
            # 指定的Method不是一个可调用的方法
            raise exception.LogicException('the function({}) is not defined in {}'.format(method, module_path_name),
                                           exception.EC_INNER_ERR)

        func = getattr(modobj, method)
        # if not hasattr(func, '__call__'):
        if not inspect.isfunction(func):
            # 指定的Method不是一个可调用的方法
            raise exception.LogicException(
                'the function ({}) is not callable logic in {}'.format(method, module_path_name),
                exception.EC_INNER_ERR)
        if argcount > -1:
            # func_arg_count = func.__code__.co_argcount
            func_arg_count = len(inspect.getfullargspec(func).args)
            if func_arg_count != argcount:
                # 所定义的函数与要求的参数个数不一致
                raise exception.LogicException(
                    'the number of function({}) parameters is invalid in {}, {} '
                    'parameters is required, but definition {}'.format(
                        method,
                        module_path_name,
                        argcount, func_arg_count), exception.EC_INNER_ERR)
        return func
    except ModuleNotFoundError as err:
        # 说明对应的模块不存在
        # raise exception.LogicException("module ({}) not found".format(modulePathName), exception.EC_INNER_ERR)
        raise exception.LogicException(str(err), exception.EC_INNER_ERR)


def get_module_variable(module_path_name: str, var_name: str):
    """
    动态获取某个模块下某个指定变量的值
    :param module_path_name:
    :param var_name:
    :return:
    """

    try:
        modobj = importlib.import_module(module_path_name)

        if not hasattr(modobj, var_name):
            # 指定的变量不存在
            raise exception.LogicException('the variable ({}) is not defined in {}'.format(var_name, module_path_name),
                                           exception.EC_INNER_ERR)

        return getattr(modobj, var_name)

    except ModuleNotFoundError:
        # 说明对应的模块不存在
        raise exception.LogicException("module ({}) not found".format(module_path_name), exception.EC_INNER_ERR)


def is_json(jsonstr: str) -> bool:
    """
    判断某个字符串是否为JSON格式
    :param jsonstr:
    :return:
    """
    try:
        json.loads(jsonstr)
        return True
    except json.JSONDecodeError:
        return False


def is_complex_type(data) -> bool:
    """
    判断数据是否为复杂类型，比如dict, list, tuple
    :param data:
    :return:
    """
    return type(data) in (dict, list, tuple)


def debug(obj, isexit: bool = False):
    """
    格式化输出数据对象
    :param obj:
    :param isexit: 如果指定为True, 则退出当前程序,否则继续执行
    :return:
    """
    if isinstance(obj, (dict, list, tuple, set)):
        # 格式化打印输出
        ppobj = pprint.PrettyPrinter(indent=4)
        ppobj.pprint(obj)
    else:
        # 普通打印输出
        print(obj)
    if isexit:
        sys.exit(0)


def diff_now_before_time(startsec: float) -> float:
    """计算从上一次时间(time.time()获取)到当前时间的时间差，单位s，保留小数点后5位"""
    return round(time.time() - startsec, 4)


def file_exists(filename: str) -> bool:
    """判断一个文件或目录是否存在, 存在返回true, 否则返回false"""
    return filesystem.file_exists(filename)


def file_base_name(filename: str) -> str:
    """获取某个文件路径的具体文件名称"""
    return filesystem.file_base_name(filename)


def file_get_content(filename: str, encoding='UTF-8'):
    """
    读出一个文件中的所有内容
    :param filename:
    :param encoding:
    :return:
    """
    with open(filename, "r", encoding=encoding) as fobj:
        result = fobj.read()
    return result


def read_lines(filename: str, encoding="UTF-8") -> list:
    """
    将一个文件中的内容读取到list中，过滤掉空行，以及每行的前后空格，并返回
    :param filename:
    :param encoding:
    :return:
    """
    return filesystem.read_lines(filename, encoding)


def file_append_content(filename: str, data: str, encoding: str = "UTF-8"):
    """
    将数据写入到一个指定的文件中，并附加到文件内容的最后，如果文件不存在，则创建一个新文件
    :param filename:
    :param data:
    :param encoding:
    :return:
    """
    filesystem.file_append_content(filename, data, encoding)


def file_put_content(filename: str, data: str, encoding: str = "UTF-8"):
    """
    将数据写入到一个文件中，如果文件已经存在，则覆盖已存在的文件
    :param filename:
    :param data:
    :param encoding:
    :return:
    """
    filesystem.file_put_content(filename, data, encoding)


def stripos(haystack: str, needle: str) -> int:
    """返回某个子字符串第一次出现的位置，忽略大小写，如果不存在，返回 -1"""
    return haystack.lower().find(needle.lower())


def strpos(haystack: str, needle: str) -> int:
    """返回某个子字符串第一次出现的位置，如果不存在，返回 -1"""
    return haystack.find(needle)


def date(fmt: str = "%Y-%m-%d %H:%M:%S", offset: int = 0) -> str:
    """
    获取时间,格式如 2019-11-05 14:16:50
    :param fmt:
    :param offset: 偏移时间, 如指定 3600为当前时间加一个小时, -3600 为当前时间减一个小时
    :return:
    """
    return time.strftime(fmt, time.localtime(time.time() + offset))


def nowtime(fmt: str = "%Y-%m-%d %H:%M:%S"):
    """
    获取Asia/Shanghai时区的当前时间
    :param fmt:
    :return:
    """
    return str((datetime.now(pytz.timezone('Asia/Shanghai')).strftime(fmt)))


def date_to_timestamp(str_date: str) -> float:
    """
    将某个时间,如 2019-11-05 14:33:50 转为对应的unix timestamp
    :param str_date:
    :return:
    """

    # 格式与模式匹配映射关系
    pattern_map = {
        "%Y-%m-%d %H:%M:%S": r"^\d{4}-\d{1,2}-\d{1,2}\s\d{1,2}:\d{1,2}:\d{1,2}$",
        "%Y-%m-%d": r"^\d{4}-\d{1,2}-\d{1,2}$",
        "%Y-%m-%d %H:%M": r"^\d{4}-\d{1,2}-\d{1,2}\s\d{1,2}:\d{1,2}$",
        "%Y-%m-%d %H": r"^\d{4}-\d{1,2}-\d{1,2}\s\d{1,2}$",
        "%Y-%m": r"^\d{4}-\d{1,2}$",
        "%Y": r"^\d{4}$",
    }

    for fmt, pattern in pattern_map.items():
        if re.match(pattern, str_date):
            # 生成Unix时间戳
            strt_time = time.strptime(str_date, fmt)
            return time.mktime(strt_time)
    raise FuncArgsException("str_date", str_date)


def timestamp_to_date(timestamp: float, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """
    根据Timestamp获取具体的时间格式,如 2019-11-05 15:57
    :param fmt:
    :param timestamp:
    :return:
    """
    return time.strftime(fmt, time.localtime(timestamp))


def utc_to_localtime(str_date: str, fmt: str = '%Y-%m-%d %H:%M:%S') -> str:
    """
    将utc时间转换为本地时间
    :param str_date:
    :param fmt:
    :return: 返回的数据格式 如 %Y-%m-%d %H:%M:%S
    """
    if not str_date:
        return str_date
    try:
        strcut_time = time.strptime(str_date, fmt)
        timestamp = int(time.mktime(strcut_time)) + 3600 * 8
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(timestamp))
    except ValueError as err:
        raise exception.LogicException("source datetime {} format {}, can not be converted to local time: {}".format(
            str_date, fmt, str(err)), exception.EC_INNER_ERR)


def encode_json(obj) -> str:
    """将数据结构转成JSON"""
    return json.dumps(obj)


def decode_json(jsonstr):
    """
    将JSON转成数据结构
    :param jsonstr:
    :return: 如果JSON解析失败，则返回False
    """
    try:
        return json.loads(jsonstr)
    except json.JSONDecodeError:
        return False


def md5(strval: str) -> str:
    """将string转成MD5值"""
    return hashlib.md5(strval.encode("utf-8")).hexdigest()


def log(logtype: str, msg: str):
    """
    记录日志，记录到文件，并进行标准控制台输出，如果配置文件中的配置项OpenDebug指定为 1, 则ERR类型的日志将会打印Traceback信息
    :param logtype: 日志类型，比如 ERR, WARN, INFO, DEBUG
    :param msg:
    :return:
    """
    logger.log(logtype, msg)


def get_trace_stack() -> str:
    """
    获取程序调用跟踪栈
    :return:
    """
    # 记录Traceback信息
    # inspect.stack() 返回FrameInfo对应，FrameInfo为一个元组，由以下部分组件
    # (frame, filename, lineno, function, code_context, index)
    # stacks = []
    # for i, v in enumerate(inspect.stack(1)):
    #     if i == 0:
    #         # 第1条栈信息为getTraceStack本身的信息，忽略
    #         continue
    #     filename = v[1]
    #     lineno = v[2]
    #     function = v[3]
    #     code_context = ""
    #     if len(v[4]) > 0:
    #         code_context = str(v[4][0]).strip()
    #
    #     stacks.append(
    #         "    File {}, line {}, in {}\n        {}".format(filename, lineno, function, code_context))
    # return "\n".join(stacks)
    trace_str = traceback.format_exc().strip()
    if trace_str == "NoneType: None":
        return ""
    return trace_str


def get_unique_id() -> str:
    """
    获取uuid唯一值
    :return:
    """
    return uuid.uuid1().hex


def get_current_thread_id() -> int:
    """
    获取当前线程或eventlet协程的标识ID
    :return:
    """
    # if is_third_module_exists("eventlet.corolocal"):
    #     # 说明存在协程环境
    #     from eventlet.corolocal import get_ident
    #     return get_ident()
    # else:
    #     return threading.currentThread().ident
    if has_eventlet:
        # 说明存在协程环境
        return get_ident()
    else:
        return threading.currentThread().ident


def get_config_from_file(filename: str) -> dict:
    """
    获取文件中特殊格式的配置项列表
    :param filename:
    :return:
    """
    if not filesystem.file_exists(filename):
        return {}

    vlist = filesystem.read_lines(filename)
    if len(vlist) == 0:
        return {}

    retval = {}
    for itm in vlist:
        itm = str(itm)
        if itm.startswith("#") or itm.startswith("//") or itm.startswith(";"):
            # 跳过注释
            continue
        result = itm.split("=", 1)  # 注意：这里的 1 表示切一次，即两部分
        result = [i.strip() for i in result]
        if len(result) == 2:
            # 成功定位配置项，以配置文件中的行 = 左边为key，右边为value
            retval[result[0]] = result[1]

    return retval


def rand_str(length: int) -> str:
    """
    生成一个指定长度的随机字符串
    :param length:
    :return:
    """
    vlist = [chr(i) for i in range(ord("a"), ord("z"))]
    vlist += [chr(i) for i in range(ord("0"), ord("9"))]
    vlist += [chr(i) for i in range(ord("A"), ord("Z"))]
    retlist = []
    listlen = len(vlist)
    for _ in range(length):
        retlist.append(vlist[random.randrange(0, listlen)])
    return "".join(retlist)


def randint(start: int, end: int) -> int:
    """
    生成一个指向范围内的随机数
    :param start:
    :param end:
    :return:
    """
    return random.randrange(start, end)


def trim_prefix(strval: str, trimstr: str) -> str:
    """
    将一个字符串指定的前缀切掉，并返回新值， 如果前缀与指定的值不匹配，则原样返回
    :param strval:
    :param trimstr:
    :return:
    """
    if strval.startswith(trimstr):
        return strval.replace(trimstr, "", 1)
    return strval


def camel_to_underscore(strval: str) -> str:
    """
    将驼峰命名方式，转换为下画线的命名方式
    :param strval:
    :return:
    """

    def _handle(matched):
        """
        定义一个替换处理器
        :param matched:
        :return:
        """
        return "_" + str(matched.group()).lower()

    result = re.sub(r'[A-Z]', _handle, strval)
    if strval[0:1].isupper():
        result = result.lstrip('_')

    # 如果存在连续多个下画线，则收敛成一个
    result = re.sub(r'_{2,}', "_", result)
    return result


def is_modulepath_exists(modulepath: str) -> bool:
    """
    检查某一个包或模块路径是否存在，适用于项目内的模块检查
    :param modulepath:
    :return:
    """
    filename = pathconst.ROOT_DIR + pathconst.DS + modulepath.replace(".", pathconst.DS, -1) + ".py"
    return filesystem.file_exists(filename)
    # try:
    #     importlib.import_module(modulepath)
    # except ModuleNotFoundError as err:
    #     # 说明对应的模块不存在
    #     return False
    #
    # return True


def is_third_module_exists(modulename: str) -> bool:
    """
    检查某个外部引入模块是否存在，适用于外部模块的检查
    :param modulename:
    :return:
    """
    try:
        importlib.import_module(modulename)
    except ModuleNotFoundError:
        return False
    else:
        return True


def is_callable(modobj, funcname: str) -> bool:
    """
    判断某一个模块下的某一个元素是否为一个可调用的对象
    :return:
    """
    if hasattr(modobj, funcname):
        func = getattr(modobj, funcname)
        return hasattr(func, "__call__")
    return False


def clean_users(users: str) -> str:
    """
    清洗用户信息，只留下英文ID，去掉中文信息以及不必要的换行和格式，支持多个用户清洗，多个使用分号(;)隔开
    :param users:
    :return:
    """
    arr = string_to_list(users)
    if not arr:
        return ""
    retlist = []
    for itm in arr:
        obj = re.match(r'^([a-zA-Z0-9_]+)', itm, re.I)
        if obj:
            retlist.append(obj.group(1))

    if retlist:
        return ";".join(retlist)
    return ""


def get_max_substr(content: str, maxlen: int, truncate_append: str = "") -> str:
    """
    获取最大子串，如果传入的字符串长度超出maxlen，则截取maxlen长度，否则原样返回content
    :param content:
    :param maxlen:
    :param truncate_append: 如果出现截断的情况，子串后附加信息，比如 ...
    :return:
    """
    if not isinstance(content, str):
        content = str(content)
    if len(content) <= maxlen:
        return content
    return content[0:maxlen] + truncate_append


def check_port(host: str, port: int) -> (bool, str):
    """
    测试某个服务端口的可达性
    :param host: 服务地址
    :param port: 服务端口
    :return: (bool, str) True表过可达，False表示不可达, 如果不可达str返回不可达原因
    """
    sck = None
    try:
        sck = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sck.settimeout(2)
        sck.connect((host, port))
        return True, ""
    except Exception as serr:
        result = str(serr)
    finally:
        if sck is not None:
            sck.close()

    return False, result
