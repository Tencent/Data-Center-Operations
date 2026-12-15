import time

from iBroker.lib import mysql, common
from iBroker.lib.sdk import redis, gnetops, flow


def dial_service() -> dict:
    """
    执行一次服务拨测，考虑并发执行
    :return:
    """
    rets = {}

    # 1. database
    key = "nbroker_db"
    stime = time.time()
    dbobj = mysql.new_mysql_nbroker()
    if len(dbobj.get_list("flow_tasks", ["Id", "InstanceId", "TaskId"], limit="1")) > 0:
        rets[key] = _build_result(True, stime)
    else:
        rets[key] = _build_result(False, stime)

    # 2. redis
    # default redis
    rets["redis.default"] = _redis_check("default")
    # qlog redis
    rets["redis.qlog"] = _redis_check("qlog")

    key = "nob.gnetops"
    stime = time.time()
    inst_info = gnetops.common_query("ticket_base", ["TicketId", "InstanceId"], search_condtions={
        "ProcessDefinitionKey": "ApiAccessApply",
    }, sorts=[{"Column": "TicketId", "SortType": "desc"}], size=1)
    instance_id = ""
    if len(inst_info) > 0:
        instance_id = dict(inst_info[0]).get("InstanceId")
        rets[key] = _build_result(True, stime)
    else:
        rets[key] = _build_result(False, stime)

    # 4. flowable
    key = "flowable"
    stime = time.time()
    if instance_id:
        if flow.get_instance_info(instance_id):
            rets[key] = _build_result(True, stime)
        else:
            rets[key] = _build_result(False, stime)

    return rets


def _redis_check(schema: str) -> str:
    """
    redis check
    :param schema:
    :return:
    """
    stime = time.time()
    rds_key = "framework_dial_test_key_00012"
    rds = redis.OpRedis(schema)
    rds.set(rds_key, "123")
    if rds.get(rds_key) == "123":
        return _build_result(True, stime)
    else:
        return _build_result(True, stime)


def _build_result(has_data: bool, stime: float) -> str:
    """
    构建结果
    :param has_data:
    :param stime:
    :return:
    """
    if has_data:
        return "ok, {}s".format(common.diff_now_before_time(stime))
    else:
        return "no data returned, {}s".format(common.diff_now_before_time(stime))
