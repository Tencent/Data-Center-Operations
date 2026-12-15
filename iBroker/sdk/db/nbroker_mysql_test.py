#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/5/19 16:04

# @Site    :
# @File    : nbroker_mysql.py

import os

from iBroker.sdk.conf_center.apollo_helper import get_value  # pylint: disable=unused-import
from pymysql.connections import Connection  # pylint: disable=unused-import
from ...lib import cache
from ...lib import common
from ...lib import config
from .mysql_crud_base import MysqlCrudBase


class NbrokerMysqlTest(MysqlCrudBase):
    """nbroker中mysql集中数据存储，若需要用其他实例可以自行编写相关SDK
    """

    def __init__(self, schema: str = "default", conntype: str = "master", local_flag=False, retry: int = 3):
        if local_flag:
            self.host = os.environ.get('nbroker_analysis_host', '')
            self.port = 3306
            self.usr = os.environ.get("nbroker_analysis_usr", '')
            self.password = os.environ.get("nbroker_analysis_passwd", '')
            self.mysql_db_table = schema
        else:
            dbconf = _get_db_config(schema, conntype)
            self.host = dbconf["host"]
            self.port = dbconf["port"]
            self.usr = dbconf["user"]
            self.password = dbconf["password"]
            self.mysql_db_table = dbconf["database"]
        self._connect(retry)

    def __commit(self, sql, args=None):
        """兼容原有私有提交方法名，委托基类实现。"""
        return self._commit(sql, args)


def new_mysql_instance(schema: str):
    """
    通过某一个schema实例化一个mysql操作类，schema的值为配置中心的配置项 mysql.{schema}.master 中的 {schema} 部分
    比如使用 dbobj = mysql.new_mysql_instance("nbroker")，对应的配置项为  mysql.nbroker.master
    :param schema:
    :return:
    """
    return NbrokerMysqlTest(schema)


@cache.ExpCache(10)
def _get_db_config(schema: str, conntype: str) -> dict:
    """
    获取DB连接配置
    :param schema:
    :param conntype:
    :return:
    """
    ckey = "mysql.{}.{}".format(schema, conntype)
    conf_info = config.get_config_private(ckey, "", False)
    if conf_info:
        return common.decode_json(conf_info)
    return common.decode_json(config.get_config_string(ckey))
