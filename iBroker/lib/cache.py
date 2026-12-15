"""
    数据缓存实现, 考虑过期时间

    @created 2019-11-5
"""
import functools
import json
import time
import threading
import hashlib

# 缓存数据map
STACK_DATA = {}

# 缓存过期时间map
STACK_EXPIRATION = {}

# 上一次清理过期时间
LAST_CLEAR_TIME = time.time()

# 线程安全锁
rwlock = threading.Lock()


def set_cache(key: str, value, expiration: float = 30):
    """
    设置缓存
    :param key:
    :param value:
    :param expiration: 过期时间, 单位秒(s)
    :return:
    """
    global STACK_DATA
    global STACK_EXPIRATION
    rwlock.acquire()

    # 首先尝试缓存清空
    clear_expiration_data()

    STACK_DATA[key] = value

    STACK_EXPIRATION[key] = time.time() + float(expiration)
    rwlock.release()


def get_cache(key):
    """
    获取缓存
    :param key:
    :return:
    """
    retval = None
    rwlock.acquire()

    # 首先尝试缓存清空
    clear_expiration_data()

    if key in STACK_DATA:
        # key已存在缓存中
        if float(STACK_EXPIRATION[key]) < time.time():
            # 缓存已过期，删除
            del STACK_DATA[key]
            del STACK_EXPIRATION[key]
        else:
            retval = copy_cache_data(STACK_DATA[key])
    rwlock.release()
    return retval


def copy_cache_data(data):
    """
    将缓存中的数据copy返回，避免使用引用返回导致外部程序无意间修改缓存中的数据
    :param data:
    :return:
    """
    if isinstance(data, dict):
        retval = dict()
        for k, v in data.items():
            retval[k] = v
        return retval

    if isinstance(data, list):
        retval = []
        for itm in data:
            retval.append(itm)
        return retval

    # 对于非map/list类型的数据直接返回
    return data


def clear_expiration_data():
    """清理过期缓存数据"""
    global LAST_CLEAR_TIME
    if time.time() - LAST_CLEAR_TIME > 300:
        # 执行缓存过期项清理
        if len(STACK_EXPIRATION) > 0:
            copydata = STACK_EXPIRATION.copy()
            for key, val in copydata.items():
                if float(val) < time.time():
                    # 已过期
                    del STACK_EXPIRATION[key]
                    del STACK_DATA[key]
            LAST_CLEAR_TIME = time.time()


class ExpCache:
    """缓存装饰器"""

    def __init__(self, expiration: float = 30, identity: str = ""):
        """
        函数缓存Decorator
        :param expiration: 缓存过期时间
        :param identity: 缓存key附加标识，key组合为 md5(ExpCache+functionname+identity+函数参数)
        """
        self.expiration = float(expiration)
        self.identity = str(identity)

    def __call__(self, func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # 定位缓存的key值
            args_str = ""
            kwargs_str = ""

            if self.identity:
                nbroker_config_cache = get_cache("nbroker_config_cache")
                if nbroker_config_cache:
                    # 命中全局配置缓存
                    return nbroker_config_cache

            if len(args) > 0:
                # 去掉函数名信息
                args_str = str(args)

            if len(kwargs) > 0:
                kwargs_str = json.dumps(kwargs)
            key = "ExpCache{}{}{}{}".format(func.__name__, self.identity, args_str, kwargs_str)
            key = hashlib.md5(key.encode("utf-8")).hexdigest()

            cachedata = get_cache(key)
            if cachedata is not None:
                # 命中缓存
                return cachedata

            # 执行具体的逻辑
            result = func(*args, **kwargs)

            # 设置缓存
            set_cache(key, result, self.expiration)

            # 这里返回结果的copy，避免因为map/list类型对缓存的引用导致缓存数据误修改
            return copy_cache_data(result)

        return wrapper
