"""
针对某个业务服务发现的相关业务逻辑

@created 2020/8/11
"""
import importlib
import inspect

from . import filesystem
from . import pathconst

ALL_DISCOVERY = {}
CLASS_TO_MODULE_NAME = {}


def service_discover(root_package: str) -> (list, dict):
    """
    对某个包下的所有类定义进行发现
    返回的第一个参数为类定义的相关信息，第二个参数为类以及所对应的模块路径
    :param root_package:
    :return:
    """
    global ALL_DISCOVERY
    global CLASS_TO_MODULE_NAME

    if root_package in ALL_DISCOVERY and root_package in CLASS_TO_MODULE_NAME:
        return ALL_DISCOVERY[root_package], CLASS_TO_MODULE_NAME[root_package]

    all_discover = []
    class_to_module_name = {}

    rootpath = pathconst.ROOT_DIR + pathconst.DS
    modpath = rootpath + root_package + pathconst.DS
    filelist = filesystem.get_all_files_by_dirs(modpath)
    # 过滤并转换为有效的模块名称
    if not filelist:
        return all_discover, {}

    for fname in filelist:
        fname = str(fname)
        if "__pycache__" in fname or "__init__.py" in fname:
            # 过滤掉
            continue
        if fname[-3:] != ".py":
            # 非python源码文件，过滤掉
            continue

        # 移除.py后缀，并且去掉项目根路径以及路径分隔符替换为 .
        modname = fname[0:-3].replace(rootpath, "", -1).replace(pathconst.DS, ".", -1)

        modobj = importlib.import_module(modname)
        for elem_name in dir(modobj):
            obj = getattr(modobj, elem_name)
            if not inspect.isclass(obj):
                continue

            for member_name, member in inspect.getmembers(obj, predicate=inspect.isfunction):
                # 过滤出类里面的函数信息
                if member_name.startswith("_"):
                    continue

                func_signature = inspect.signature(member)
                call_signature = []
                for param in func_signature.parameters:
                    if param == 'self':
                        continue
                    call_signature.append((param, func_signature.parameters[param].annotation.__name__))
                all_discover.append({
                    'service': elem_name,
                    'method': member_name,
                    'call_signature': call_signature,
                    'return_signature': func_signature.return_annotation.__name__,
                    'doc': member.__doc__
                })

            class_to_module_name[elem_name] = modname

    ALL_DISCOVERY[root_package] = all_discover
    CLASS_TO_MODULE_NAME[root_package] = class_to_module_name

    return all_discover, class_to_module_name
