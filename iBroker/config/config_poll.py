#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2021/11/2 15:23

# @Site    :
# @File    : config_poll.py
# @Software: PyCharm
import time
from iBroker.lib.cache import set_cache
from iBroker.lib.config import get_remote_config_with_no_cache
from iBroker.logone import logger


class ConfigPoll(object):

    def __init__(self):
        pass

    def start(self):
        while (True):
            try:
                time.sleep(60)
            except Exception as exp:  # pylint: disable=broad-except
                logger.error(msg="拉取配置中心异常", exc_info=str(exp))



def loop_config():
    while (True):
        try:
            all_config = get_remote_config_with_no_cache()
            set_cache("nbroker_config_cache", all_config, expiration=24 * 60 * 60)
            time.sleep(60)
        except Exception as exp:  # pylint: disable=broad-except
            logger.error(msg="拉取配置中心异常", exc_info=str(exp))
