# -*- coding: utf-8 -*-
"""SDK / lib 模块发现脚本的公共实现。

sdk_discover.py 与 lib_dis.py 原先各自复制了一份目录遍历与模块导入逻辑，
此处统一收敛；两者只在「如何处理导入后的模块」上有差异，通过回调注入。
"""
import importlib
import os


def get_modules(path, package="."):
    """获取包名下所有非 __init__ 的模块名。"""
    modules = []
    files = os.listdir(path)
    ext_back = ['.txt', '.log']
    name_back = ['.DS_Store']
    for file in files:
        name, ext = os.path.splitext(file)
        if ext in ext_back or name in name_back:
            continue
        if not file.startswith("__"):
            modules.append(package + '.' + name)
        file_path = path + '/' + file
        if os.path.isdir(file_path) and not file.startswith('__'):
            modules.extend(get_modules(file_path, package + '.' + file))
    return modules


def iter_discover_modules(sdk_path, package, on_module, on_error=None):
    """遍历并导入模块，把成功导入的模块交给 on_module 回调处理。"""
    for module_path in get_modules(sdk_path, package):
        try:
            module = importlib.import_module(module_path)
        except Exception as err:  # pylint: disable=broad-except
            if on_error:
                on_error(module_path, err)
            continue
        on_module(module, module_path)
