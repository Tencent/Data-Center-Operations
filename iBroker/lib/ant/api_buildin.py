import importlib
import inspect
import os

from iBroker.lib import exception

from .. import pathconst, filesystem, dic, common, ddp, validator
from . import util
from ..exception import LogicException


def get_service_list():
    """
    定位API服务所在的包路径
    :return:
    """
    api_pkg_path = pathconst.ROOT_DIR + pathconst.DS + "com" + pathconst.DS + "api"
    files = filesystem.get_files_by_dir(api_pkg_path)
    retval = list()
    if len(files) > 0:
        for file in files:
            if file[0:1].isupper() or file.startswith("open_"):
                # 说明模块名 首字母为大写 或以 open_ 为前缀, 符合对外公开的接口定义条件
                module_name = file.replace(".py", "", -1)

                # 定位模块名中具体的函数名称
                modobj = importlib.import_module("com.api." + module_name)
                for method in dir(modobj):
                    if method[0:1].isupper() or method.startswith("open_"):
                        api_item = util.get_api_all_info(module_name, method)
                        if len(api_item) > 0:
                            retval.append(api_item)
    return retval


def pre_check_request_data(reqdata: dict):
    """
    预检查用户的请求数据
    :param reqdata:
    :return:
    """
    user_real_data = dic.get(reqdata, 'Data', None, 'Data必须提供')
    if isinstance(user_real_data, dict):
        return _pre_check_request_data(user_real_data)
    elif isinstance(user_real_data, list):
        retlist = []
        for itm in user_real_data:
            retlist.append(_pre_check_request_data(itm))
        return retlist
    else:
        raise exception.LogicException("Data字段数据类型不合法，必须是dict/list类型", exception.EC_DATA_INVALID)


def _pre_check_request_data(user_real_data: dict) -> dict:
    """
    预检查用户的请求数据
    :param user_real_data:
    :return:
    """
    result = 0
    errmsg = ''
    try:
        parent_pkg = "com.api"

        # 定位实际的模块名称，不包括包路径
        real_module_name = util.get_real_module_name(parent_pkg, util.get_module(user_real_data))

        module_path = parent_pkg + "." + real_module_name

        # 定位实际的方法名称
        real_method_name = util.get_real_method_name(module_path, util.get_method(user_real_data))

        func = common.get_callable_func(module_path, real_method_name)

        if len(inspect.getfullargspec(func).args) != 3:
            # 请求的目标API逻辑定义, 定义的参数个数不合法
            raise Exception("the api function logic ({}.{}) must define 3 parameters".format(
                real_module_name, real_method_name))

        # 定位 Data 数据定义规则
        rules = ddp.parser(func.__doc__, True)
        validator.data_checker(user_real_data.get("Data", {}), rules)

        # 检查版本号
        util.check_version(user_real_data)

    except LogicException as err:
        errmsg = err.get_message()
        result = err.get_code()

    return {"Result": result, "ErrMsg": errmsg}


def check_net(reqdata: dict):
    """
    //{title:网络可通性测试接口}
    :param reqdata:
    :return:
    """
    data = dic.get(reqdata, "Data", None, "Data必须提供")
    host = dic.get(data, "host", "", "Data.host必须提供")
    port = int(dic.get(data, "port", "", "Data.port必须提供"))
    b, errmsg = common.check_port(host, port)
    if b:
        return "{}:{} ok".format(host, port)
    else:
        return errmsg


def flowbiz_discovery():
    """
    flowbiz服务发现接口
    :return:
    """
    retvals = []

    # 定位com.flowbiz包下的所有模块
    flowbiz_pkg_path = pathconst.ROOT_DIR + pathconst.DS + "com" + pathconst.DS + "flowbiz"
    modulelist = _get_all_modules(flowbiz_pkg_path)
    if not modulelist:
        return retvals

    # 项目下的子包位置，专门用于存放流程任务处理逻辑
    root_pkg = "com.flowbiz"

    # 定位当前系统的system，即设置在com.flowbiz.__init__.py下的system变量值，该值必须存在，否则流程引擎下发的任务无法知道
    # 由那个云函数处理
    modobj = importlib.import_module(root_pkg)
    system_name = ""
    if hasattr(modobj, "FLOWBIZ_SYSTEM"):
        system_name = getattr(modobj, "FLOWBIZ_SYSTEM")

    if not system_name:
        raise exception.LogicException("com.flowbiz.__init__.py下没有设置system值，请完善", exception.EC_INNER_ERR)

    for sub_mod_path in modulelist:
        # 实例化模块对象
        sub_mod_path = str.lstrip(sub_mod_path, ".")
        module_path = root_pkg + "." + sub_mod_path
        module_obj = importlib.import_module(module_path)

        for func_name, func in inspect.getmembers(module_obj):
            if module_path.endswith("module_demo") and func_name == "task_handle_demo":
                # 示例DEMO避免被服务发现
                continue

            # 这里需要注意，所有以 _ 打头的函数实现，都不会进入服务发现，以 _ 打头的函数名，被认为是私有现实
            if not func_name.startswith('_') and inspect.isfunction(func):
                func_signature = inspect.signature(func)
                call_signature = []
                for param in func_signature.parameters:
                    call_signature.append((param, func_signature.parameters[param].annotation.__name__))

                path = inspect.getfile(module_obj)
                if func_signature.return_annotation:
                    return_sig = func_signature.return_annotation.__name__
                else:
                    return_sig = ''

                # 组装服务发现返回数据
                item = {
                    'system': system_name,
                    'service': sub_mod_path,
                    'method': func_name,
                    'call_signature': call_signature,
                    'path': path,
                    'return_signature': return_sig,
                    'doc': func.__doc__
                }
                retvals.append(item)
    return retvals


def _get_all_modules(root_path: str) -> list:
    """
    获取某一个路径下的所有模块列表
    :param root_path:
    :return:
    """
    root_path = root_path.rstrip('\\/')
    if not filesystem.file_exists(root_path):
        return list()

    modulelist = []

    # 遍历文件路径，找出相应的模块文件，并转换为模块导入形式
    for curdir, _, files in os.walk(root_path):
        if curdir.startswith("_"):
            continue
        if files:
            for fname in files:
                if fname.startswith("_") or not fname.endswith(".py"):
                    continue
                result = curdir + "." + fname.replace(".py", "", -1)
                result = result.replace(root_path, "", 1).strip('\\/').replace(os.path.sep, ".", -1)
                modulelist.append(result)

    return modulelist
