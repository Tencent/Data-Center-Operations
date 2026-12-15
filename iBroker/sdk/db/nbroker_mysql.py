#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/5/19 16:04

# @Site    :
# @File    : nbroker_mysql.py

import os

from pymysql.connections import Connection  # pylint: disable=unused-import
from iBroker.sdk.conf_center.apollo_helper import get_value
from .mysql_crud_base import MysqlCrudBase


class NbrokerMysql(MysqlCrudBase):
    """nbroker中mysql集中数据存储，若需要用其他实例可以自行编写相关SDK
    """

    def __init__(self, db_name='noc_analysis', local_flag=False, retry: int = 3):
        if local_flag:
            self.host = os.environ.get('nbroker_analysis_host', '')
            self.port = 3306
            self.usr = os.environ.get("nbroker_analysis_usr", '')
            self.password = os.environ.get("nbroker_analysis_passwd", '')
            self.mysql_db_table = db_name
        else:
            self.host = get_value("nbroker.analysis.host")
            self.port = int(get_value("nbroker.analysis.port"))
            self.usr = get_value("nbroker.analysis.usr")
            self.password = get_value("nbroker.analysis.passwd")
            self.mysql_db_table = get_value("nbroker.analysis.db")
        self._connect(retry)

    def __commit(self, sql, args=None):
        """兼容原有私有提交方法名，委托基类实现。"""
        return self._commit(sql, args)
