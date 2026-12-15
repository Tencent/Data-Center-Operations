"""
    MySQL操作类封装
    Note: 云函数环境中不适合连接池应用

    @created 2019-11-1
"""

import time
import threading
import queue

import pymysql
from . import config, logger
from .exception import DBException
from . import common
from . import dic
from . import cache
from . import exception
from . import dbutils

# 定义连接池队列
CONNQUEUE = {}

# 定义读写锁，保证线程安全
rwlock = threading.Lock()

# 允许最大连接数
MAXCONN = 999

# 允许最大空闲连接数
IDLECONN = 5

# 当前活动连接数
ACTIVECONN = 0

# 0 连接关闭， pymysql内部状态
# 2003 Can't connect to MySQL server
# 2013 Lost connection to MySQL server during query
# 2006 MySql has gone away
RETRY_CODE_LIST = [2003, 2006, 2013, 0]


def _get_persistent_conn(schema: str, conntype: str) -> pymysql.Connect:
    """
    尝试从连接池中获取一条DB连接，如果不存在连接池，创建一个连接池
    :param schema:
    :return:
    """
    qkey = schema + conntype
    rwlock.acquire()
    global ACTIVECONN
    if qkey not in CONNQUEUE:
        # 创建此存储方案的连接池
        CONNQUEUE[qkey] = queue.Queue()

    if CONNQUEUE[qkey].qsize() > 0:
        # 存在空闲连接，出队直接使用
        conn = CONNQUEUE[qkey].get()
        conn.ping(reconnect=True)
        ACTIVECONN += 1

        # 释放锁
        rwlock.release()
    else:
        # 不存在空闲连接，创建一条新连接
        if ACTIVECONN < MAXCONN:
            # 允许的活动连接未到上限，创建一条新连接
            try:
                conn = _getconn(schema, conntype)
            except exception.DBException as err:
                if rwlock.locked():
                    rwlock.release()
                raise

                # 活动连接 +1
            ACTIVECONN += 1

            # 释放锁
            rwlock.release()
        else:
            # 活动连接已到上限，等待连接池连接释放
            common.log("WARN",
                       "Waiting for connection pool release new connection, current active connections is {}".format(
                           ACTIVECONN))

            # 这里释放锁，因为其它线程放入连接时，也需要获取锁，否则将会死锁
            rwlock.release()

            stime = time.time()
            conn = CONNQUEUE[qkey].get()
            print("wait finished, get connection from pool is ok, consume time:", common.diff_now_before_time(stime))

            # 多线程更新，再次加锁
            rwlock.acquire()
            ACTIVECONN += 1
            rwlock.release()
    return conn


def _getconn(schema: str, conntype: str) -> pymysql.Connect:
    """
    建立一条数据库连接
    :param schema: 数据库连接方案
    :return:
    """
    dbconf = _get_db_config(schema, conntype)

    err_code = 5000
    max_retry = 2
    retry = 0
    sleep_sec = 3
    while True:
        stime = time.time()
        try:
            conn = pymysql.connect(host=dbconf["host"],
                                   port=dbconf["port"],
                                   user=dbconf["user"],
                                   password=dbconf["password"],
                                   database=dbconf["database"],
                                   charset=dbconf["charset"],
                                   connect_timeout=dbconf["connect_timeout"],
                                   max_allowed_packet=dbconf["max_allowed_packet"],
                                   autocommit=dbconf["autocommit"],
                                   read_timeout=dbconf["read_timeout"],
                                   write_timeout=dbconf["write_timeout"])
            return conn
        except Exception as err:  # pylint: disable=broad-except
            # 连接阶段，抛出异常考虑进行必要的重试，并且记录错误日志
            if len(err.args) > 1:
                err_code = err.args[0]
                err_message = err.args[1]
            else:
                err_message = str(err)

            # 记录异常日志
            retry_memo = ", force_retry({}/{})".format(retry, max_retry)

            is_need_conn_retry = _need_conn_retry(err_code, err_message)
            if not is_need_conn_retry:
                retry_memo = ""

            logger.u_log_db_connect_error(err_code, err_message, dbconf["host"], dbconf["port"], dbconf["database"],
                                          retry_memo, common.diff_now_before_time(stime))

            logger.log("ERR", "{}, code={}".format(err_message, err_code))

            if retry < max_retry and is_need_conn_retry:
                retry += 1
                time.sleep(sleep_sec)
                continue

            # 最终失败，抛出异常
            raise exception.DBException(err_message, err_code)


def _need_conn_retry(err_code: int, err_message: str) -> bool:
    # 不需要进行连接重试的情况
    if int(err_code) == 1045:
        return False
    return True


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


def new_mysql():
    """
    实例化默认的数据库操作类，对应配置中心的配置项为 mysql.default.master
    :return:
    """
    return MySql()


def new_mysql_nbroker():
    """
    实例化nbroker数据库
    :return:
    """
    return new_mysql_instance("nbroker")


def new_mysql_ticket():
    """
    实例化ticket数据库
    :return:
    """
    return new_mysql_instance("ticket")


def new_mysql_instance(schema: str, threads: int = None, maxconnections: int = 600,
                       mincached: int = 120, maxcached: int = 200, maxshared: int = 200, maxusage: int = 10):
    """
    通过某一个schema实例化一个mysql操作类，schema的值为配置中心的配置项 mysql.{schema}.master 中的 {schema} 部分
    比如使用 dbobj = mysql.new_mysql_instance("nbroker")，对应的配置项为  mysql.nbroker.master
    :param schema:
    :param threads: 是否未多线程模式，如果为1，则标识为多线程模式，就使用dbutils
    :return:
    """
    if threads is not None:
        return dbutils.DbutilsMySql(schema=schema, maxconnections=maxconnections, mincached=mincached,
                                    maxcached=maxcached, maxshared=maxshared, maxusage=maxusage)
    else:
        return MySql(schema)


def new_my_sql():
    return MySql()


def new_query():
    """
    实例化默认的数据库查询类，应对配置中心的配置项为 mysql.default.slave
    :return:
    :rtype MySql
    """
    return MySql("default", "slave")


def new_query_nbroker():
    """
    实例化nbroker slave查询实例
    :return:
    """
    return new_query_instance("nbroker")


def new_query_instance(schema: str):
    """
    通过某一个schema实例化一个mysql查询类，schema的值为配置中心的配置项 mysql.{schema}.slave
    比如使用 dbobj = mysql.new_query_instance("nbroker")，对应的配置项为  mysql.nbroker.slave
    :param schema:
    :return:
    """
    return MySql(schema, "slave")


class MySql:
    def __init__(self, schema: str = "default", conntype: str = "master"):
        """
        构造器，实现化DB请求类，获取访问连接
        :param schema:
        :param conntype: 连接类型, 如 master / slave
        """

        dbconf = _get_db_config(schema, conntype)

        # 设置是否禁用长连接，云函数模块下不适合长连接，存在中断问题
        is_disable_persistent = int(dbconf.get("is_disable_persistent", 0))
        self.is_disable_persistent = is_disable_persistent

        self.conn = None

        if is_disable_persistent == 1:
            # 禁用连接池
            self.conn = _getconn(schema, conntype)
        else:
            # 使用连接池
            self.conn = _get_persistent_conn(schema, conntype)

        # 事务标识
        self.trans = False

        # 数据库连接方案
        self.schema = schema

        # 数据库连接类型
        self.conntype = conntype

        # 执行过程中是否出现异常
        self.isfault = False

    def __del__(self):
        if not self.conn:
            return

        if self.is_disable_persistent == 1:
            # 不使用连接池的情况，直接关闭连接
            try:
                self.conn.close()
            except Exception as err:
                logger.log("ERR", "mysql close connection error, detail: {}".format(str(err)))
        else:
            # 使用连接池的情况，对已使用过连接的处理
            rwlock.acquire()
            global ACTIVECONN
            # 活动连接数减一个
            ACTIVECONN -= 1
            qkey = self.schema + self.conntype
            if CONNQUEUE[qkey].qsize() > IDLECONN:
                # 线程池中已存在足够多空闲连接数，该连接直接释放
                try:
                    self.conn.close()
                except Exception as err:
                    logger.log("ERR", "mysql close connection error, detail: {}".format(str(err)))
            else:
                # 仅将正常的连接放入空闲连接池中
                if self.conn.open and not self.isfault:
                    CONNQUEUE[qkey].put(self.conn)
            rwlock.release()

    def get_list(self, table: str, fields: list = None, conditions: dict = None, orderby: str = "",
                 limit: str = "", link_type: str = "AND") -> list:
        """
        从DB中获取数据列表，仅限于单表操作
        :param table:
        :param fields:
        :param conditions:
        :param orderby:
        :param limit:
        :return:
        """

        # 字段
        fieldstr = "*"
        if fields:
            fieldstr = ", ".join(list(fields))

        # 条件
        wherestr, args = _get_where(conditions, link_type)

        # 排序
        orderbystr = ""
        if orderby:
            if common.stripos(orderby, "order by") == -1:
                # 认为是不带 order by 的指令
                orderbystr = " ORDER BY {0}".format(orderby)
            else:
                # 认为是带order by 的指令
                orderbystr = " " + orderby

        # 条目限制
        limitstr = ""
        if limit:
            if common.stripos(limit, "limit") == -1:
                # 认为格式为limit的数字部分，如 0, 1
                limitstr = " LIMIT {0}".format(limit)
            else:
                # 认为格式为 limit 0, 1
                limitstr = " " + limit

        query = "SELECT {0} FROM {1}{2}{3}{4}".format(fieldstr, table, wherestr, orderbystr, limitstr)

        return self.query(query, args, True)

    def get_dictionary(self, table: str, fields: list = None, conditions: dict = None) -> dict:
        """
        从DB中获取一条数据，以字典的形式返回
        :param table:
        :param fields:
        :param conditions:
        :return:
        """
        datalist = self.get_list(table, fields, conditions, limit="limit 0, 1")
        if common.empty(datalist):
            return {}
        return datalist[0]

    def get_row(self, query: str, args=None) -> dict:
        """查询查询，获取一条数据记录"""
        if common.stripos(query, "limit") == -1:
            query = query + " LIMIT 1"
        result = self.query(query, args)
        if len(result) > 0:
            return result[0]

    def get_all(self, query: str, args=None) -> list:
        """
            数据查询，获取数据列表
            :param query 查询语句
            :param args 查询参数，多个参数使用tuple类型
        """
        return self.query(query, args, True)

    @cache.ExpCache(600)
    def get_table_info_list(self, table: str) -> list:
        """
        获取某个数据表相关的字段信息,单项数据格式为
        {
            'Collation': 'utf8_general_ci',
            'Comment': '备注',
            'Default': None,
            'Extra': '',
            'Field': 'SourceMemo',
            'Key': '',
            'Null': 'YES',
            'Privileges': 'select,insert,update,references',
            'Type': 'text'
        }
        """
        vlist = self.get_all("SHOW FULL COLUMNS FROM " + table)
        return vlist

    def get_table_fields(self, table: str) -> list:
        """
        获取某数据表的字段列表
        :param table:
        :return:
        """
        result = self.get_table_info_list(table)
        retval = []
        if len(result) == 0:
            return retval
        for itm in result:
            retval.append(dic.get(itm, "Field"))
        return retval

    def get_table_primary_key(self, table: str) -> str:
        """
        获取数据表的主键字段
        :param table:
        :return:
        """
        result = self.get_table_info_list(table)
        if len(result) == 0:
            return ""
        for itm in result:
            if dic.get(itm, "Key") == "PRI":
                return dic.get(itm, "Field")
        return ""

    def insert(self, table: str, insertdata: dict) -> int:
        """
        向DB中写入一条记录
        """
        return self.__insert(table, insertdata, "INSERT INTO")

    def insert_ignore(self, table: str, insertdata: dict) -> int:
        """
        使用INSERT IGNORE INTO的方式，向DB中写入一条记录
        """
        return self.__insert(table, insertdata, "INSERT IGNORE INTO")

    def replace(self, table: str, insertdata: dict) -> int:
        """
        使用REPLACE的方式，向DB中写入一条记录
        """
        return self.__insert(table, insertdata, "REPLACE INTO")

    def insert_on_duplicate_key_update(self, table: str, insertdata: dict, conditions: dict = None) -> int:
        """
        通过insert into ... on duplicate key update ...写入或更新一条数据
        :param table:
        :param insertdata:
        :param conditions:
        :return:
        """
        if len(dict(insertdata)) == 0:
            raise exception.DBException("Call insertOnDuplicateKeyUpdate method failed, insertdata is empty.",
                                        exception.EC_DATA_LOST)

        tablefields = self.get_table_fields(table)

        # 写入字段具体值
        args = []
        placeholder = ""
        fields = ""
        updates = []
        updateargs = []
        if insertdata:
            fieldlist = []
            holderlist = []
            for key, itm in insertdata.items():
                if key not in tablefields:
                    # 过滤掉不存在的字段
                    continue
                fieldlist.append(key)
                holderlist.append("%s")
                args.append(itm)
                updates.append("{0}=%s".format(key))
                updateargs.append(itm)
            # 待写入字段列表
            fields = ", ".join(fieldlist)
            # 待写入字段占位列表
            placeholder = ", ".join(holderlist)
        if conditions:
            updates_bak = []
            updateargs_bak = []
            for key, itm in conditions.items():
                updates_bak.append("{0}=%s".format(key))
                updateargs_bak.append(itm)
            updates = updates_bak
            updateargs = updateargs_bak

        # 拼装SQL语句
        query = "INSERT INTO {0}({1}) VALUES({2}) ON DUPLICATE KEY UPDATE {3}".format(table, fields, placeholder,
                                                                                      ", ".join(updates))
        return self.execute(query, tuple(args + updateargs))

    def __insert(self, table: str, insertdata: dict = None, inserttype: str = "INSERT INTO") -> int:
        """
        向DB中写入一条记录
        :param table:
        :param insertdata:
        :return:
        """

        # 与数据表相关的字段
        tablefields = self.get_table_fields(table)

        # 写入字段具体值
        args = []
        placeholder = ""
        fields = ""
        if insertdata:
            fieldlist = []
            holderlist = []
            for k, itm in insertdata.items():
                if k not in tablefields:
                    continue
                fieldlist.append(k)
                holderlist.append("%s")
                args.append(itm)
            # 待写入字段列表
            fields = ", ".join(fieldlist)
            # 待写入字段占位列表
            placeholder = ", ".join(holderlist)

        query = "{0} {1}({2}) VALUES({3})".format(inserttype, table, fields, placeholder)
        return self.execute(query, tuple(args))

    def insert_batch(self, table: str, insertdatas: list) -> int:
        """批量写入数据"""
        return self._insert_batch(table, insertdatas, "INSERT INTO")

    def insert_ignore_batch(self, table: str, insertdatas: list) -> int:
        """通过INSERT IGNORE INTO批量写入数据"""
        return self._insert_batch(table, insertdatas, "INSERT IGNORE INTO")

    def _insert_batch(self, table: str, insertdatas: list, inserttype: str = "INSERT INTO") -> int:
        """批量写入数据"""
        # 写入字段具体值
        if not isinstance(insertdatas, list):
            raise exception.DBException("Batch insert data invalid, data need list type")
        insertdatas = list(insertdatas)
        if len(insertdatas) == 0:
            raise exception.DBException("Batch insert data invalid, data is empty.")

        tablefields = self.get_table_fields(table)

        fieldlist = []
        holderlist = []
        datalist = []
        i = 0
        for line in insertdatas:
            if not isinstance(line, dict):
                raise exception.DBException("Batch insert data invalid, list node need dict type.")
            line = dict(line)
            item = []
            if i == 0:
                for k, itm in line.items():
                    # 表中不存在的字段过滤掉
                    if k not in tablefields:
                        continue
                    # 字段的写入顺序以首行字典为基准
                    fieldlist.append(k)
                    holderlist.append("%s")
                    item.append(itm)
            else:
                for fieldval in fieldlist:
                    if fieldval in line:
                        item.append(line[fieldval])
                    else:
                        raise exception.DBException("Batch insert data invalid, list node field is mismatch totally.")

            datalist.append(item)
            i = i + 1
        # 待写入字段列表
        fields = ", ".join(fieldlist)
        # 待写入字段占位列表
        placeholder = ", ".join(holderlist)

        query = "{0} {1}({2}) VALUES({3})".format(inserttype, table, fields, placeholder)
        return self.execute(query, tuple(datalist))

    def update(self, table: str, data: dict, conditions: dict) -> int:
        """更新DB记录，当存在主键时，考虑使用主键更新，以尽量避免死锁的发生"""
        if len(data) == 0:
            raise DBException("更新数据表必须指定具体的更新字段和值")
        if len(conditions) == 0:
            raise DBException("更新数据表必须指定具体条件")

        # 拼装更新内容
        vargs = []
        updatelist = []

        for k, itm in data.items():
            updatelist.append("{}=%s".format(k))
            vargs.append(itm)

        wheresql, args = _get_where(conditions)
        if len(args) == 0:
            raise DBException("更新条件不能为空")
        sql = "UPDATE {} SET {}{}".format(table, ", ".join(updatelist), wheresql)
        return self.execute(sql, vargs + list(args))

    def update_by_id(self, table: str, data: dict, vid: int) -> int:
        """
        通过主键ID更新DB记录
        :param table:
        :param data:
        :param vid:  主键ID
        :return:
        """
        if len(data) == 0:
            raise DBException("更新数据表必须指定具体的更新字段和值")

        # 拼装更新内容
        updatelist = []
        vargs = []

        for k, itm in data.items():
            updatelist.append("{}=%s".format(k))
            vargs.append(itm)

        # 附加上条件参数
        vargs.append(vid)

        idfield = self.get_table_primary_key(table)
        sql = "UPDATE {} SET {} WHERE {}=%s".format(table, ", ".join(updatelist), idfield)
        return self.execute(sql, vargs)

    def delete(self, table: str, conditions: dict) -> int:
        """删除DB记录，当存在主键时，考虑使用主键删除，以尽量避免死锁的发生"""
        if len(conditions) == 0:
            raise DBException("删除数据必须指定具体条件")

        wheresql, args = _get_where(conditions)
        if len(args) == 0:
            raise DBException("删除条件不能为空")
        sql = "DELETE FROM {}{}".format(table, wheresql)
        return self.execute(sql, args)

    def delete_by_id(self, table: str, vid: int) -> int:
        """
        通过主键ID删除一条记录
        :param table:
        :param vid: 主键ID值
        :return:
        """
        idfield = self.get_table_primary_key(table)
        sql = "DELETE FROM {} WHERE {}=%s".format(table, idfield)
        return self.execute(sql, (vid,))

    def query(self, query: str, args=None, isdict: bool = True):
        """
        底层数据查询统一出口, 考虑异常与重试
        :param query:
        :param args:
        :param isdict:
        :return:
        """
        retry = 2
        for i in range(retry):
            try:
                result = self.__query(query, args, isdict)
                return result
            except Exception as err:
                if i == retry - 1:
                    # 已达到重试次数
                    self.isfault = True
                    raise exception.DBException(str(err), exception.EC_DB_ERR)
                if len(err.args) > 1 and err.args[0] in RETRY_CODE_LIST:
                    # 满足重试
                    time.sleep(2)
                    # 考虑DB重连后再重试
                    self.conn = _getconn(self.schema, self.conntype)
                    continue

                self.isfault = True
                raise exception.DBException(str(err), exception.EC_DB_ERR)

    def __query(self, query: str, args=None, isdict: bool = True):
        """底层数据查询统一出口"""
        stime = time.time()
        rawsql = ""
        errmsg = ""
        try:
            if isdict:
                # 数据以字典的形式返回
                with self.conn.cursor(pymysql.cursors.DictCursor) as cursor:
                    rawsql = cursor.mogrify(query, args)
                    cursor.execute(query, args)
                    return cursor.fetchall()
            else:
                # 数据以元组的形式返回
                with self.conn.cursor() as cursor:
                    rawsql = cursor.mogrify(query, args)
                    cursor.execute(query, args)
                    return cursor.fetchall()
        except Exception as err:
            # is_raise_errmsg = "[{}]{}".format(err.args[0], err.args[1])
            errmsg = str(err)
            raise
        finally:
            if self.schema != "log":
                # 跳过写入日志的情况记录日志
                logger.u_log_sql_query(rawsql, errmsg, common.diff_now_before_time(stime))

    def execute(self, query: str, args=None) -> int:
        """执行原始的数据库操作SQL"""
        retry = 2
        for i in range(retry):
            try:
                result = self.__execute(query, args)
                return result
            except Exception as err:
                if i == retry - 1:
                    self.isfault = True
                    raise exception.DBException(str(err), exception.EC_DB_ERR)

                if not self.trans and len(err.args) > 1 and err.args[0] in RETRY_CODE_LIST:
                    # 满足重试条件
                    time.sleep(2)

                    # 考虑DB重连后再重试
                    self.conn = _getconn(self.schema, self.conntype)
                    continue

                self.isfault = True
                raise exception.DBException(str(err), exception.EC_DB_ERR)

    def __execute(self, query: str, args=None) -> int:
        """
        执行操作类SQL语句，如insert / update / delete类语句
        :param query:
        :param args: 参数列表 tuple, list or dict
        :return: 如果是insert操作，则返回上次写入的主键ID，如果是update/delete操作，则返回影响的操作行数
        """
        stime = time.time()
        rawsql = ""
        errmsg = ""
        try:
            lastrowid = 0
            with self.conn.cursor() as cursor:
                if args and isinstance(args, (list, tuple)) and isinstance(args[0], (list, tuple)):
                    # 说明是多行写入的情况
                    rawsql = query + str(args)
                    affected = cursor.executemany(query, args)
                else:
                    # 说明是单行操作的情况
                    rawsql = cursor.mogrify(query, args)
                    affected = cursor.execute(query, args)
                    lastrowid = cursor.lastrowid

            if not self.trans:
                # 没有显式的开始一个事务，提交本次操作
                self.conn.commit()

            if lastrowid > 0:
                # 说明是新增操作，返回上次写入的主键ID
                return lastrowid
            else:
                # 说明是非新增操作
                return affected

        except Exception as err:
            # handle db exception
            errmsg = str(err)
            raise
        finally:
            if self.schema != "log":
                # 跳过写入日志的情况记录日志
                logger.u_log_sql_query(rawsql, errmsg, common.diff_now_before_time(stime))

    def begin(self):
        """开始一个数据库事务"""
        self.conn.begin()
        self.trans = True

    def commit(self):
        """提交一个数据库事务"""
        self.conn.commit()
        self.trans = False

    def rollback(self):
        """回滚一个数据库事务"""
        self.conn.rollback()
        self.trans = False


def _get_where(conditions: dict, link_type: str = "AND") -> (str, tuple):
    if not conditions:
        return "", ()
    args = []
    wlist = []
    for k, itm in conditions.items():
        if isinstance(itm, (str, int)):
            # 精确查询
            wlist.append("{0}=%s".format(k))
            args.append(itm)
        elif isinstance(itm, list):
            # IN查询
            length = len(itm)
            if length > 0:
                # 处理占位符
                placeholder = ", ".join(["%s"] * length)
                wlist.append("{0} IN ({1})".format(k, placeholder))
                # 连接对应的参数列表
                args = args + itm
        elif isinstance(itm, dict):
            # lte/lt/gt/gte/like之类的查询
            condi_kv = dict(itm)
            for cmd, val in condi_kv.items():
                cmd = str(cmd).lower()
                if cmd == "gt":
                    # >
                    args.append(val)
                    wlist.append("{0}>%s".format(k))
                elif cmd == "gte" or cmd == "ge":
                    # >=
                    args.append(val)
                    wlist.append("{0}>=%s".format(k))
                elif cmd == "lt":
                    # <
                    args.append(val)
                    wlist.append("{0}<%s".format(k))
                elif cmd == "lte" or cmd == "le":
                    # <=
                    args.append(val)
                    wlist.append("{0}<=%s".format(k))
                elif cmd == "like":
                    # like 查询
                    args.append("%" + val + "%")
                    wlist.append("{0} LIKE %s".format(k))
                else:
                    # 说明查询条件中指定的指令不合法
                    raise exception.DBException("查询条件中的指令({})不合法".format(cmd), exception.EC_INNER_ERR)

    if len(wlist) > 0:
        return " WHERE " + (" " + link_type + " ").join(wlist), tuple(args)
    else:
        return "", tuple(args)
