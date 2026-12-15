# 说明：保留既有装饰器行为，避免改变 SDK 调用方语义；仅抑制未使用告警。
# pylint: disable=unused-variable
from functools import wraps

from iBroker.sdk.task.context import get_context


def serialization(reflect_func):
    @wraps(reflect_func)
    def wrapper(*args, **kwargs):
        task_raw_ctx = get_context().metadata
        reflect_func(*args, **kwargs)
