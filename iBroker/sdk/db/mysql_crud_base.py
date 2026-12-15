# -*- coding: utf-8 -*-
"""nbroker MySQL 访问类的公共连接与 CRUD 实现。

NbrokerMysql 与 NbrokerMysqlTest 仅连接配置来源不同，原先查询/写入逻辑
在两个文件里完整复制了一份，此处收敛为基类，消除重复代码。
"""
from pymysql.connections import Connection


class MysqlCrudBase:
    """通用 MySQL 连接与 CRUD 操作；子类设置连接属性后调用 _connect。"""

    def _connect(self, retry=3):
        retry_count = 0
        while retry_count < retry:
            try:
                self.db = Connection(host=self.host, port=self.port, user=self.usr, password=self.password,
                                     db=self.mysql_db_table, charset='utf8', connect_timeout=1)
                break
            except Exception as exp:  # pylint: disable=broad-except
                retry_count += 1
                if retry_count >= 3:
                    raise exp
        self.cursor = self.db.cursor()

    def __del__(self):
        self.cursor.close()
        self.db.close()

    def _commit(self, sql, args=None):
        if args is None:
            self.cursor.execute(sql)
        else:
            self.cursor.execute(sql, args)
        self.db.commit()

    def fetchall(self, query: str):
        """获取全部数据

        :param query:查询条件
        :return: tuple of tuple
        """
        self.cursor.execute(query)
        return self.cursor.fetchall()

    def fetchone(self, query: str, limit: int = 9999999):
        """获取单条数据

        :param query:查询条件
        :param limit: 数据数量
        :return:注意：此函数返回的是一个迭代器，可以使用next()函数对结果进行迭代不断获取数据
        """
        self.cursor.execute(query)
        for _ in range(limit):
            one = self.cursor.fetchone()
            if one:
                yield one

    def insert(self, data: dict, table_name: str):
        """插入一行数据

        :param data:数据字典,要求key对应数据库中的字段，否则会报错
        :param table_name:表名
        :return:成功无返回，异常会raise Exception
        """
        ls = [(k, v) for k, v in data.items() if v is not None]
        sql = 'INSERT %s (' % table_name + ','.join(i[0] for i in ls) + \
              ') VALUES (' + ','.join('%r' % i[1] for i in ls) + ');'
        self._commit(sql)

    def update(self, data_update: dict, data_condition: dict, table_name: str):
        """更新数据

        :param data_update: 更新后的数据
        :param data_condition: 更新条件
        :param table_name: 表名
        :return:成功无返回，异常会raise Exception
        """
        sql = 'UPDATE %s SET ' % table_name + ','.join('%s=%r' % (k, v) for k, v in data_update.items()) \
              + ' WHERE ' + ' AND '.join('%s=%r' % (k, v) for k, v in data_condition.items()) + ';'
        self._commit(sql)

    def truncate(self, table_name: str):
        """清空某张表的数据

        :param table_name: 表名
        :return:成功无返回，异常会raise Exception
        """
        sql = 'truncate table %s;' % table_name
        self._commit(sql)

    def execute(self, sql_statement: str, data_tuple: tuple = None):
        """自定义SQL执行语句，可以用于创建表或者进行复杂SQL DML和DDL

        :param data_tuple: 可选参数，数据元组，用于多组数据插入
        :param sql_statement: SQL语句
        :return:成功无返回，异常会raise Exception
        """
        if data_tuple:
            self.cursor.executemany(sql_statement, data_tuple)
        self.cursor.execute(sql_statement)
        self.db.commit()
