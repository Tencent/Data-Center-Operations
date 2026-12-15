"""
redis访问封装
参考文档 https://pypi.org/project/redis/

@created 2020-6-4
"""
import threading

import redis
from .. import config, exception, logger, message

_redis_pools = {}
_rw_redis_pools = threading.Lock()


def _get_instance(schema: str = "default", use_conn_pool: int = 0) -> redis.Redis:
    """
    获取redis操作实例，单例
    实例化过程并不会立即产生连接
    :param schema:
    :return:
    """
    ckey = "redis." + schema
    _rw_redis_pools.acquire(timeout=1)
    if use_conn_pool:
        if ckey in _redis_pools:
            _rw_redis_pools.release()
            return _redis_pools[ckey]

    try:
        rdconf = config.get_config_map(ckey)
        kwargs = {
            "password": rdconf.get("password")
        }
        username = rdconf.get("username")
        if username:
            kwargs["username"] = username

        pool = redis.ConnectionPool(host=rdconf.get("host"),
                                    port=rdconf.get("port"),
                                    db=rdconf.get("db"),
                                    max_connections=rdconf.get("max_connections"),
                                    # username=rdconf.get("username"),
                                    # password=rdconf.get("password"),
                                    socket_timeout=rdconf.get("socket_timeout"),
                                    socket_connect_timeout=rdconf.get("socket_connect_timeout"),
                                    # health_check_interval=rdconf.get("health_check_interval"),
                                    decode_responses=True, **kwargs)
        _redis_pools[ckey] = redis.Redis(connection_pool=pool)
        return _redis_pools[ckey]
    except Exception:
        raise
    finally:
        _rw_redis_pools.release()


class OpRedis:
    """
    实例化一个redis操作对象，使用OpRedis对象进行redis操作，集成失败日志与告警
    也使用通过GetInstance()返回的对象来对redis进行更广泛的原生操作(异常自行处理)
    use_conn_pool:是否使用连接池 0不使用
    """

    def __init__(self, schema: str = "default", use_conn_pool: int = 0):
        self.schema = schema
        self.redis = _get_instance(schema, use_conn_pool)
        self.prefix = config.system_en_name()

    def get_instance(self) -> redis.Redis:
        """
        获取redis的原生操作实例
        :return:
        """
        return self.redis

    def skip_key_prefix(self):
        """
        跳过key前缀，默认以当前系统名称为key的前缀，以避免不同系统之间产生冲突
        :return:
        """
        self.prefix = ""

    def setex(self, name: str, value: str, exptime: int = 300) -> bool:
        """
        设置一个存在有效期的kv
        :param name:
        :param value:
        :param exptime: 秒
        :return:
        """
        name = self._add_prefix(name)
        return self._funcexc("setex", name, exptime, value)

    def setnx(self, name: str, value: str) -> bool:
        """
        设置一个kv，如果key不存在的情况下，成功返回True, 失败返回False，如果key已存在，则认为失败
        :param name:
        :param value:
        :return:
        """
        name = self._add_prefix(name)
        return self._funcexc("setnx", name, value)

    def set(self, name: str, value: str) -> bool:
        """
        设置一个key-value
        :param name:
        :param value:
        :return:
        """
        # self.redis.set()
        name = self._add_prefix(name)
        return self._funcexc("set", name, value)

    def get(self, name: str) -> str:
        """
        获取一个key所对应的值
        :param name:
        :return:
        """
        # self.redis.get(name)
        name = self._add_prefix(name)
        return self._funcexc("get", name)

    def delete(self, name: str):
        """
        删除一个key值
        :param name:
        :return:
        """
        name = self._add_prefix(name)
        return self._funcexc("delete", name)

    def rpush(self, name: str, value: str) -> int:
        """
        数据入队
        :param name:
        :param value:
        :return: 返回当前队列长度
        """
        # self.redis.rpush(name, value)
        name = self._add_prefix(name)
        return self._funcexc("rpush", name, value)

    def lpop(self, name: str) -> str:
        """
        数据出队
        :param name:
        :return: 如果队列为空或不存在，则返回 None
        """
        # self.redis.lpop(name)
        name = self._add_prefix(name)
        return self._funcexc("lpop", name)

    def llen(self, name: str) -> int:
        """
        返回指定队列长度
        :param name:
        :return:
        """
        # self.redis.llen(name)
        name = self._add_prefix(name)
        return self._funcexc("llen", name)

    def incrby(self, name: str, amount: int = 1):
        """
        针对某一个key值自增，如果该值不存在，则设置为amount的值大小
        :param name:
        :param amount:
        :return:
        """
        # self.redis.incrby(name, amount)
        name = self._add_prefix(name)
        return self._funcexc("incrby", name, amount)

    def decrby(self, name: str, amount: int = 1):
        """
        针对某一个key值自减，如果该值不存在，则设置为amount的值大小
        :param name:
        :param amount:
        :return:
        """
        # self.redis.decrby(name, amount)
        name = self._add_prefix(name)
        return self._funcexc("decrby", name, amount)

    def keys(self, name: str) -> list:
        """
        获取redis中的key列表，支持 * 模糊匹配
        :param name:
        :return:
        """
        name = self._add_prefix(name)
        return self._funcexc("keys", name)

    def _add_prefix(self, name: str) -> str:
        """
        针对写入redis中的key，统一添加当前系统前缀，以避免不同的系统使用同一个redis实例导致冲突
        :param name:
        :return:
        """
        if self.prefix:
            return self.prefix + "_" + name
        else:
            return name

    def _funcexc(self, funcname: str, *args, **kwargs):
        """
        redis.Redis对象中的函数统一执行入口
        通过动态调用的方式执行，统一处理抛出的访问异常
        :param func:
        :param args
        :param kwargs:
        :return:
        """
        if not hasattr(self.redis, funcname):
            raise exception.LogicException(
                "[OpRedis._funcexc]function {} not exist in redis.Redis object".format(funcname),
                exception.EC_INNER_ERR)
        try:
            func = getattr(self.redis, funcname)
            return func(*args, **kwargs)
        except Exception as err:
            title = "OpRedisFailed"
            errmsg = "[Redis Error]{}".format(str(err))
            logger.u_log_system("ERR", title, errmsg, False)
            logger.log("ERR", "[{}]{}".format(title, errmsg))

            # 发送异常告警
            message.send_system_alarm(title, errmsg)
            raise
