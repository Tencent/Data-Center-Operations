import math
import time
import uuid

from redis import WatchError

from iBroker.sdk.cache.redis_module import get_redis_client
from iBroker.logone import logger


def acquire_lock_with_timeout(lock_name, acquire_timeout=900, lock_timeout=300):
    """
    基于 Redis 实现的分布式锁

    :param conn: Redis 连接
    :param lock_name: 锁的名称
    :param acquire_timeout: 获取锁的超时时间，默认 900 秒, 超过900秒仍未获取到锁，则返回False
    :param lock_timeout: 锁的超时时间，默认 300 秒
    :return: 锁的identifier
    """
    conn = get_redis_client()
    identifier = str(uuid.uuid4())
    lock_name = f'lock:{lock_name}'
    lock_timeout = int(math.ceil(lock_timeout))

    end = time.time() + acquire_timeout

    while time.time() < end:
        # 如果不存在这个锁则加锁并设置过期时间，避免死锁
        if conn.set(lock_name, identifier, ex=lock_timeout, nx=True):
            logger.debug('Lock acquired.' + identifier)
            return identifier
        time.sleep(1)
    return False


def release_lock(lock_name, identifier):
    """
    释放锁

    :param conn: Redis 连接
    :param lock_name: 锁的名称
    :param identifier: 锁的标识
    :return: 成功释放返回Ture
    """
    conn = get_redis_client()
    # python中redis事务是通过pipeline的封装实现的
    with conn.pipeline() as pipe:
        lock_name = 'lock:' + lock_name

        while True:
            try:
                # watch 锁, multi 后如果该 key 被其他客户端改变, 事务操作会抛出 WatchError 异常
                pipe.watch(lock_name)
                iden = pipe.get(lock_name)
                if iden and iden.decode('utf-8') == identifier:
                    # 事务开始
                    pipe.multi()
                    pipe.delete(lock_name)
                    pipe.execute()
                    logger.debug('Lock released.')
                    return True

                pipe.unwatch()
                break
            except WatchError:
                pass
        return False
