#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/10/19 11:05

# @Site    :
# @File    : lib_dis

import importlib  # pylint: disable=unused-import
import inspect
import json
import os
import re
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from discover_common import get_modules as _common_get_modules
from discover_common import iter_discover_modules


def get_modules(path, package="."):
    """兼容原有模块级接口，委托给公共实现。"""
    return _common_get_modules(path, package)

all_discover = []
cache_discover = {}
sdk_path = os.path.dirname(os.path.abspath(__file__)) + "/lib"
SDK_PACKAGE = 'lib'


def get_all_discover():
    if all_discover:
        return all_discover
    run()
    return all_discover


def parse_doc_info(doc):
    """解析 SDK 的 doc 内容。"""
    if not doc:
        return {}
    classify = '\n'.join(re.findall(':classify(.*)', doc))
    param = '\n'.join(re.findall(':param(.*)', doc))
    ret = '\n'.join(re.findall(':return(.*)', doc))
    desc = '\n'.join(re.findall(':desc(.*)', doc))
    author = '\n'.join(re.findall(':author(.*)', doc))
    return {
        'open': '1' if 'open' in doc else '',
        'classify': classify,
        'param': param,
        'ret': ret,
        'desc': desc,
        'author': author,
    }


def run():
    test_cache = {}

    def on_module(module, _module_path):
        for attr in dir(module):
            if attr.startswith("_"):
                continue
            obj = getattr(module, attr)
            if not inspect.isfunction(obj):
                continue
            obj_name = str(obj.__name__)
            if obj_name.startswith('test'):
                source, _ = inspect.getsourcelines(obj)
                test_cache[obj_name] = ''.join(source)
                continue
            doc = obj.__doc__
            doc_map = parse_doc_info(doc)
            if not doc_map.get('open', ''):
                continue
            doc_map['method'] = obj_name
            doc_map['doc'] = doc
            func_path = inspect.getfile(obj)
            doc_map['path'] = func_path.split('nBroker')[-1]
            all_discover.append(doc_map)

    iter_discover_modules(sdk_path, SDK_PACKAGE, on_module)
    for dis in all_discover:
        test_func = 'test_' + dis.get('method')
        if test_func in test_cache:
            dis['test_func'] = test_cache.get(test_func)
    return all_discover


if __name__ == '__main__':
    run()
    print(len(all_discover))
    with open('res111.txt', 'w') as f:
        f.write(json.dumps(all_discover))
