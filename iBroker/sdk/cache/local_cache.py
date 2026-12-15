# -*- coding: utf-8 -*-

# 说明：模块级可变缓存状态沿用原有名称，避免影响 SDK 调用方。
# pylint: disable=invalid-name

import pickle

from iBroker.sdk.cache import redis_module
from iBroker.sdk.task.context import get_context

_args = ()
_kw = {}


def set_local_cache(kwargs):
    redis_client = redis_module.get_redis_client()
    ctx = get_context()

    key = 'local_cache_%s_dump' % ctx.instance_id
    body = pickle.dumps(kwargs)
    redis_client.set(key, body.hex())
    print('set_local_cache key:%s kw:%s body.hex:%s' % (key, str(kwargs), body.hex()), flush=True)
    return True


def get_local_cache():
    redis_client = redis_module.get_redis_client()
    ctx = get_context()

    key = 'local_cache_%s_dump' % ctx.instance_id
    res = redis_client.get(key)
    res = res.decode()
    kw = pickle.loads(bytes.fromhex(res))
    print('key:%s from hex:%s' % (key, bytes.fromhex(res)))
    return kw


def set_local_output(*args, **kwargs):
    global _args
    global _kw
    _args = args
    _kw = kwargs
    return True


def get_local_input():
    global _args
    global _kw

    return _args, _kw


def clear_local_cache():
    global _args
    global _kw

    _args = ()
    _kw = {}

    return True


def set_local_args(*args):
    set_local_output(*args)


def get_local_args():
    global _args
    return _args


def set_local_kwargs(**kwargs):
    set_local_output(**kwargs)


def get_local_kwargs():
    global _kw
    return _kw


if __name__ == '__main__':
    pass
