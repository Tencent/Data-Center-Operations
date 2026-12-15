# -*- coding: utf-8 -*-
"""
@datetime： 2021/11/16 10:50
@ide： PyCharm
@file: isolate_info.py
@comment:
"""
import time
from datetime import datetime
from functools import wraps

from common.settings import TIME_FORMAT
from lib import ulog
from sdk.third_process.gnetops import general_operate_data


def isolate_timer(update_key='Isolate', isolate_record_id=None):
    """隔离时间 装饰器.
    :param update_key:
    :param isolate_record_id:
    :return:
    """

    def timer_decorator(func):
        @wraps(func)
        def wrapped_function(*args, **kwargs):
            start_time = time.time()
            result = func(*args, **kwargs)
            end_time = time.time()
            if isolate_record_id:
                start_time_str = datetime.fromtimestamp(start_time, TIME_FORMAT)
                end_time_str = datetime.fromtimestamp(end_time, TIME_FORMAT)
                cost_time = int(end_time - start_time)
                try:
                    general_operate_data(
                        schema_id="isolate_record_extend",
                        op_type="Update",
                        data_dict={
                            update_key + "StartTime": start_time_str,
                            update_key + "EndTime": end_time_str,
                            update_key + "CostTime": cost_time
                        },
                        condition_dict={
                            "IsolateRecordId": isolate_record_id
                        }
                    )
                except Exception:  # pylint: disable=broad-except
                    ulog.debug(
                        content='更新隔离记录异常',
                        title='隔离计时',
                        is_add_trace_stack=True
                    )
            return result

        return wrapped_function

    return timer_decorator
