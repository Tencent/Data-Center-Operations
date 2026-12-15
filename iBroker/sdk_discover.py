#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/8/5 10:05

# @Site    :
# @File    : test

import importlib  # pylint: disable=unused-import
import inspect
import json
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from discover_common import get_modules as _common_get_modules
from discover_common import iter_discover_modules


def get_modules(path, package="."):
    """兼容原有模块级接口，委托给公共实现。"""
    return _common_get_modules(path, package)
from iBroker.logone import logger

all_discover = []
cache_discover = {}
sdk_path = os.path.dirname(os.path.abspath(__file__)) + "/sdk"
SDK_PACKAGE = 'sdk'


def get_all_discover():
    if all_discover:
        return all_discover
    run()
    return all_discover


def get_class_func(attr, obj):
    """登记一个类对象中所有公开方法的签名信息。"""
    for member_name, member in inspect.getmembers(obj):
        if member_name.startswith('_'):
            continue
        if inspect.isfunction(member):
            func_signature = inspect.signature(member)
            call_signature = []
            for param in func_signature.parameters:
                if param == 'self':
                    continue
                call_signature.append((param, func_signature.parameters[param].annotation.__name__))
            func_path = inspect.getfile(obj)
            item = {
                'service': attr,
                'method': member_name,
                'call_signature': call_signature,
                'return_signature': func_signature.return_annotation.__name__,
                'doc': member.__doc__,
                'path': func_path.split('nBroker')[-1],
            }
            all_discover.append(item)
            cache_discover[attr] = obj


def run():
    def on_module(module, module_path):
        for attr in dir(module):
            if attr.startswith("_"):
                continue
            obj = getattr(module, attr)
            if not inspect.isclass(obj):
                continue
            if attr.startswith('Ajax'):
                continue
            try:
                file = inspect.getfile(obj)
                if module_path.replace('.', '/') in file:
                    get_class_func(attr, obj)
            except Exception as err:  # pylint: disable=broad-except
                logger.info('attr:%s err:%s' % (attr, err))
                continue

    def on_error(module_path, err):
        logger.error('model:%s error:%s' % (module_path, err))

    iter_discover_modules(sdk_path, SDK_PACKAGE, on_module, on_error)
    return all_discover


if __name__ == '__main__':
    run()
    print(len(all_discover))
    with open('res111.txt', 'w') as f:
        f.write(json.dumps(all_discover))
