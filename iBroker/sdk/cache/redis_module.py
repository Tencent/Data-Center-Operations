#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/6/24 10:32

# @Site    :
# @File    : redis_moudel.py


# 说明：模块级可变缓存状态沿用原有名称，避免影响 SDK 调用方。
# pylint: disable=invalid-name

import json
import os

import redis
from iBroker.sdk.conf_center import apollo_helper  # pylint: disable=unused-import
from iBroker.lib import config

APOLLO_KEY = 'nbroker.cache.RedisConf'
redis_client = None


def get_redis_conf():
    body = json.loads(config.get_config_string(APOLLO_KEY))
    # body = json.loads(apollo_helper.get_value(APOLLO_KEY))
    env_flag = os.environ.get('BRANCH', 'dev')
    conf = body.get(env_flag)
    if not conf:
        conf = body.get('master')

    host = conf.get('host')
    port = conf.get('port')
    password = conf.get('password')
    # print("get_redis_conf host:%s, port:%s password:%s" % (host, port, password))
    return host, port, password


# 一个 redis client 单例
def get_redis_client():
    global redis_client
    if not redis_client:
        host, port, password = get_redis_conf()
        redis_client = redis.Redis(host=host, port=port, db=0, password=password, socket_timeout=10,
                                   retry_on_timeout=True, socket_connect_timeout=1, decode_responses=True)

    return redis_client


# 自定义填充redis配置信息，获取一个redis.client
def get_personal_redis(conf: str):
    redis_conf_info = config.get_config_map(conf)

    personal_client = redis.Redis(host=redis_conf_info.get("host"), port=redis_conf_info.get("port"), db=0,
                                  password=redis_conf_info.get("password"), socket_timeout=10, retry_on_timeout=True,
                                  socket_connect_timeout=1, decode_responses=True)
    return personal_client


if __name__ == '__main__':
    client = get_redis_client()
    res = client.set('aaaa', 'aaaa')
    print(res)
    client.delete()
    res = client.get('aaaa')
    print(res)
