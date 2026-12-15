# -*- coding: UTF-8 -*-

SDK_STANDALONE = False
STANDALONE_NOT_SUPPORT = 'nBroker does not support this method at Standalone SDK Mode'


def load_standalone_sdk():
    """将SDK启动为独立模式

    :return:
    """
    global SDK_STANDALONE
    SDK_STANDALONE = True
