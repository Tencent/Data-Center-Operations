"""
日志模块，接口定义
此处只定义日志基类，具体实现在system.impl.logger_impl.py模块中，这样处理是为了使lib包中的代码与具体的日志逻辑解耦
目标：lib库放在任何一个项目中都可以正常运行

@created 2019-11-9
"""
import json
import os
import re
import threading
import time
import traceback
from . import filesystem, curl, exception, message, config, pathconst, common, context, udp, environment
from .sdk import base, redis
import logging.handlers


def log(log_type: str, msg: str, is_trace_stack: bool = False):
    """
    控制台日志
    :param log_type:
    :param msg:
    :param is_trace_stack:
    :return:
    """
    msg = common.nowtime() + " [PID={}][{}][{}]: {}".format(os.getpid(), threading.current_thread().getName(),
                                                            log_type, msg)
    print(msg)
    if is_trace_stack:
        stackmsg = traceback.format_exc()
        if not stackmsg.startswith("NoneType"):
            print(stackmsg)


def u_log_sql_query(sql: str, err_msg: str, lasting: float):
    """
    数据库操作日志
    :param sql:
    :param err_msg:
    :param lasting: 耗时，单位 s
    :return:
    """
    query_type = ""
    trace_stack = ""
    status = "SUCCESS"
    matchlist = re.findall(r'^[a-zA-Z]+\s+', sql)
    if len(matchlist) > 0:
        query_type = str(matchlist[0]).strip().upper()
    if err_msg:
        # 说明调用数据库失败
        trace_stack = common.get_trace_stack()
        status = "ERROR"
        # 发送异常告警
        title = "[{}:{}]DB服务告警".format(config.system_en_name(), config.get_env_flag())
        send_msg = "{}. SQL: {}".format(err_msg, sql)
        message.send_system_alarm(title, send_msg)
    else:
        # 说明调用数据据成功，有选择性的记录日志
        if query_type in ["SELECT", "SHOW", "DESC"] and lasting < 2:
            # 执行时间小于2秒，并且成功执行的查询类语句，不记录日志
            return
    data = {
        "LogTime": common.nowtime(),
        "QueryType": query_type,
        "QueryStatus": status,
        "ErrorMessage": err_msg,
        "TraceStack": trace_stack,
        "SqlStatement": sql,
        "Lasting": lasting,
        "LogId": context.get_context_id(),
    }
    _write_log("db", data)


def u_log_db_connect_error(err_code: int, err_msg: str, host: str, port: int, database: str,
                           retry_memo: str, lasting: float):
    """
    连接连接错误日志
    :param err_code:
    :param err_msg:
    :param host:
    :param port:
    :param database:
    :param retry_memo:
    :param lasting:
    :return:
    """
    query_type = "connect"
    trace_stack = common.get_trace_stack()
    status = "ERROR"
    # 发送异常告警
    title = "[{}:{}]DB服务告警".format(config.system_en_name(), config.get_env_flag())
    err_msg = "{}, code {}, target {}:{}/{}{}".format(err_msg, err_code, host, port, database, retry_memo)
    message.send_system_alarm(title, err_msg)
    data = {
        "LogTime": common.nowtime(),
        "QueryType": query_type,
        "QueryStatus": status,
        "ErrorMessage": err_msg,
        "TraceStack": trace_stack,
        "SqlStatement": "",
        "Lasting": lasting,
        "LogId": context.get_context_id(),
    }
    _write_log("db", data)


def u_log_system(log_type: str, title: str, content: str, is_add_trace_stack: bool = False):
    """
    系统日志，包括运行时错误日志、业务打印日志、DEBUG日志等
    :param log_type:
    :param title:
    :param content:
    :param is_add_trace_stack:
    :return:
    """
    data = {
        "LogTime": common.nowtime(),
        "LogType": log_type,
        "Title": title,
        "Message": common.get_max_substr(content, 16 * 1024, "..."),
        "LogId": context.get_context_id(),
    }
    if is_add_trace_stack or log_type == "ERR" or log_type == "ERROR":
        data["TraceStack"] = common.get_trace_stack()
    _write_log("system", data)


def u_log_detail(instance_id: str, task_id: str, type: str, detail: dict):
    """
    记录查看详情
    :param detail:
    :return:
    """
    data = {
        "LogTime": common.nowtime(),
        "LogType": "detail",
        "Title": type,
        "instance_id": instance_id,
        "task_id": task_id,
        "Message": json.dumps(detail),
        "LogId": context.get_context_id(),
    }
    _write_log("DETAIL", data)


def u_log_model_data(instance_id: str, task_id: str, title: str, detail: dict, check_type: str, device_number: str,
                     light: str, task_key: str, is_err: bool = False):
    """
    输出物模型数据日志
    :param detail:
    :return:
    """
    data = {
        "LogTime": common.nowtime(),
        "LogType": "model_data",
        "Title": title,
        "instance_id": instance_id,
        "task_id": task_id,
        "Message": json.dumps(detail),
        "LogId": context.get_context_id(),
        "check_type": check_type,
        "device_number": device_number,
        "light": light,
        "task_key": task_key,
        "isErr": str(is_err)
    }
    write_change_log_zy("MODEL-DATA", data)


def u_log_ndb(instance_id: str, task_id: str, scheme: str, search_condition, result_column):
    """
    记录查看详情
    :param detail:
    :return:
    """
    if type(search_condition) is dict:
        message = json.dumps(search_condition)
    else:
        message = str(search_condition)
    data = {
        "LogTime": common.nowtime(),
        "LogType": "ndb",
        "Title": scheme,
        "instance_id": json.dumps(result_column),
        "task_id": task_id,
        "Message": message,
        "LogId": context.get_context_id(),
    }
    _write_log("NDB", data)


def u_log_customize(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    用户自定义log
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    if is_add_trace_stack:
        content = content + "\n\n" + traceback.format_exc()
    data = {
        "LogTime": common.nowtime(),
        "LogType": 'user',
        "Title": title,
        "Message": common.get_max_substr(content, 16 * 1024, "..."),
        "LogId": context.get_context_id(),
    }
    _write_log("USER", data)


def u_log_system_info(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统信息日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    u_log_system("INFO", title, content, is_add_trace_stack)


def u_log_system_error(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统错误日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    u_log_system("ERR", title, content, is_add_trace_stack)


def u_log_system_warn(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统警告日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    u_log_system("WARN", title, content, is_add_trace_stack)


def u_log_system_debug(content: str, title: str = "syslog", is_add_trace_stack: bool = False):
    """
    系统debug日志
    :param content:
    :param title:
    :param is_add_trace_stack:
    :return:
    """
    u_log_system("DEBUG", title, content, is_add_trace_stack)


def u_log_api_access(receive: dict, response: dict, lasting: float, rec_header_info: dict = None,
                     req_id: str = "", trace_stack: str = ""):
    """
    开放API服务日志
    :param receive:
    :param response:
    :param lasting: 单位 s
    :param rec_header_info:
    :param trace_stack: 调用栈
    :param req_id: 请求ID，比如云函数的 context.get("request_id", "")
    :return:
    """
    if not receive:
        # 空请求数据，不考虑记录日志
        return
    reture_code = -1
    err_message = "(no data return)"
    if not response:
        response = {}
    else:
        if 'code' in response:
            reture_code = response.get("code", -1)
            err_message = response.get("exc_info", "")
        elif 'Return' in response:
            # 云函数接口情况
            reture_code = response.get("Return", -1)
            err_message = response.get("Details", "")
    header_str = ""
    if rec_header_info:
        header_str = json.dumps(rec_header_info)
    # 定位标题
    service_name = ''
    method_name = ''
    if 'context' in receive:
        ctx = receive.get("context", {})
        service_name = ctx.get("service_name", "")
        method_name = ctx.get("method_name", "")
    elif 'Module' in receive:
        # 云函数情况
        service_name = receive.get('Module', '')
        method_name = receive.get('Method', '')
    if not service_name or not method_name:
        # 未指定module或method的非法请求数据，不考虑记录日志
        return
    title = "{}-{}".format(service_name, method_name)
    data = {
        "LogTime": common.nowtime(),
        "Title": title,
        "RecHeaderInfo": header_str,
        "Receive": common.get_max_substr(json.dumps(receive), 8 * 1024, "..."),
        "Response": common.get_max_substr(json.dumps(response), 16 * 1024, "..."),
        "ReturnCode": reture_code,
        "ErrMessage": err_message,
        "Lasting": lasting,
        "TraceStack": trace_stack,
        "LogId": context.get_context_id(),
        "RequestId": req_id,
    }
    _write_log("openapi", data)


def u_log_api_requests(title: str, request_data: str, response_data: str, rec_header: str, is_fault: int,
                       ret_code: int, status_code: int, lasting: float, url: str, system_name: str,
                       req_header=None, status_message: str = "", method: str = "",
                       append_fields: dict = None, is_conf_req: bool = False, errmsg: str = "", **kwargs):
    """
    API请求日志
    :param is_conf_req:
    :param title:
    :param request_data:
    :param response_data:
    :param rec_header:
    :param is_fault: 请求是否出错
    :param ret_code: 业务处理状态码
    :param status_code: http 状态码
    :param lasting: 耗时，单位s
    :param url: 请求url
    :param system_name: 系统名称
    :param req_header: 请求头部
    :param status_message: http 响应消息
    :param method:
    :param append_fields:
    :param errmsg: 错误异常信息
    :return:
    """
    rec_header_str = str(rec_header)
    req_header_str = ""
    if not common.empty(req_header):
        if isinstance(req_header, (dict, list)):
            # 认为是复杂类型
            req_header_str = json.dumps(req_header)
        else:
            # 认为是普通类型
            req_header_str = req_header
    data = {
        "LogTime": common.nowtime(),
        "SystemName": system_name,
        "Title": title,
        "Method": method,
        "Url": url,
        "Request": common.get_max_substr(str(request_data), 4 * 1024, "..."),
        "Receive": common.get_max_substr(str(response_data), 16 * 1024, "..."),
        "Lasting": lasting,
        "IsFault": is_fault,
        "RetCode": ret_code,
        "HttpStatus": status_code,
        "HttpMessage": status_message,
        "ErrMessage": errmsg,
        "LogId": context.get_context_id(),
        "RecHeaderInfo": rec_header_str,
        "ReqHeaderInfo": req_header_str,
    }
    if errmsg:
        data["TraceStack"] = common.get_trace_stack()
    if append_fields:
        data.update(append_fields)
    _write_log("extapi", data, is_conf_req=is_conf_req)


def _get_report_system():
    """
    获取上报系统名称
    :return:
    """
    return config.get_safe_system_cn_name()


def _get_env():
    """
    获取上报系统的当前环境
    :return:
    """
    return config.get_safe_env_flag()


def u_log_write_log(table: str, log_data: dict):
    """
    以一种自由的方式写入统一日志系统，请慎用此函数，因为写入的日志如果为非特殊定的范围形式，有可能无法正常查询
    :param table:
    :param log_data:
    :return:
    """
    _write_log(table, log_data)


def _write_log(table: str, log_data: dict, is_conf_req: bool = False):
    """
    基础日志写入逻辑
    :param table:
    :param log_data:
    :param is_conf_req
    :return:
    """
    if not isinstance(log_data, dict):
        return
    if 'LogTime' not in log_data:
        log_data['LogTime'] = common.nowtime()
    if 'LogId' not in log_data:
        log_data["LogId"] = context.get_context_id()
    # TraceId
    log_data["TraceId"] = context.get_trace_id()
    # FollowFrom
    log_data["FollowFrom"] = context.get_follow_from()
    # 日志分类
    log_data["LogCategory"] = table
    # 上报系统名称，这里可以区分日志是来自那个系统上报的
    report_system = _get_report_system()
    log_data["ReportSystem"] = report_system
    # 环境标识
    env_flag = _get_env()
    log_data["EnvFlag"] = env_flag
    # 云端环境，日志写入磁盘日志，由filebeat自动转存
    try:
        logdir = pathconst.VAR_DIR + pathconst.DS + "filebeat" + pathconst.DS
        if not os.path.exists(logdir):
            os.makedirs(logdir, 0o777, True)
        timeflag = common.date("%Y%m%d%H%M")
        # 4秒生成一个日志文件，提升转存的实时性
        scope = 4
        astringe_secs = int(int(common.date("%S")) / scope)
        filename = logdir + "log_filebeat_{}_{}{}{}.log".format(
            table, timeflag, str(scope).zfill(2), str(astringe_secs).zfill(2))
        if filename.startswith("/tmp") or environment.is_ant_framework():
            # 说明是云函数环境
            if is_conf_req:
                # 云函数不记录配置中心访问日志
                return
            log_content = json.dumps(log_data)
            # 日志写入到redis队列
            queuekey = "AntScfCommonLogQueue"
            rds = redis.OpRedis("qlog")
            rds.skip_key_prefix()
            rds.rpush(queuekey, log_content)
            # 首先考虑通过UDP的方式上报日志数据
            # 1500-20-8-120(签名) - 120(协议框架) = 1232
            # if len(log_content) <= 1232:
            #     _write_udp_log(log_data, report_system, table, env_flag)
            #     return
            #
            # # 如果存在/mnt/filebeat目录，考虑写入CFS
            # filebeat_path = "/mnt/filebeat"
            # if filesystem.file_exists(filebeat_path):
            #     # 说明配置了CFS远程目录
            #     cfs_filename = filebeat_path + pathconst.DS + "log_filebeat_{}_{}_{}{}{}.log".format(
            #         report_system, table, timeflag, str(scope).zfill(2), str(astringe_secs).zfill(2))
            #
            #     # 监控cfs写入的耗时
            #     stime = time.time()
            #     filesystem.file_append_content(cfs_filename, log_content)
            #     exptime = common.diff_now_before_time(stime)
            #     if exptime > 0.2:
            #         log("WARN", "cfs remote write time is too long, consume time {} s".format(exptime))
            # else:
            #     # 没有配置远程目录，直接接口上报
            #     _write_log_zy(log_data)
        else:
            log_data["timestamp"] = log_data.get("LogTime", "")
            log_data["system_name"] = "log_nbroker_" + table
            filesystem.file_append_content(filename, json.dumps(log_data))
            if _get_env() == "dev" and not is_conf_req:
                _write_log_zy(log_data)
    except Exception as err:  # pylint: disable=broad-except
        log("ERR", "[disk] write log error: {}".format(str(err)))


def _write_udp_log(log_data: dict, report_system: str, table: str, env: str):
    """
    :param log_data:
    :return:
    """
    conf_data = config.get_config_map("IngressUploadLog")
    host = conf_data.get("Host", "")
    port = conf_data.get("Port", 0)
    system_id = conf_data.get("SystemId", "0")
    secret_key = conf_data.get("SecretKey", "")

    reqdata = {
        "Action": "Log",
        "Method": "Run",
        "SystemId": system_id,
        "ReportSystem": report_system,
        "LogCategory": table,
        "Env": env,
        "LogData": log_data,
    }
    reqdata_str = json.dumps(reqdata)
    header = base.make_authorization_for_seine(system_id, secret_key, reqdata_str, False)
    authorization = header.get("Authorization")
    reqdata_str = "#" + authorization + "#" + reqdata_str
    if config.get_config_string("IsIngressUDPSync", "0") == "1":
        # 同步方式
        stime = time.time()
        result = udp.send(host, port, reqdata_str, True)
        exptime = common.diff_now_before_time(stime)
        if exptime > 0.2:
            log("WARN", "udp log result upload log: {}, consume time {}s".format(result, exptime))
    else:
        # 异步方式
        udp.send(host, port, reqdata_str, False)


def _write_log_zy(log_data: dict):
    try:
        url = config.get_config_string("DevLogUploadUrl", "", is_raise_errmsg=False)
    except exception.LogicException as err:
        # 说明环境变量不足，直接放弃日志上报
        log("ERR", "update zhiyan log failed: {}".format(err.get_message()))
        return
    if not url:
        return
    resp = curl.raw_request("POST", url, json.dumps(log_data), timeout=2)
    if resp.text != "ok":
        raise exception.LogicException(resp.text, exception.EC_INNER_ERR)


def write_change_log_zy(table: str, log_data: dict):
    try:
        url = config.get_config_string("ZYUploadURL", "", is_raise_errmsg=False)
        topic = config.get_config_string("ChangeTopic", "", is_raise_errmsg=False)
        dcops_topic = config.get_config_string("DcopsTopic", "", is_raise_errmsg=False)
    except exception.LogicException as err:
        # 说明环境变量不足，直接放弃日志上报
        print("ERR", "update zhiyan log failed: {}".format(err.get_message()))
        return
    if not url:
        return
    if not isinstance(log_data, dict):
        return
    if 'LogTime' not in log_data:
        log_data['LogTime'] = common.nowtime()
    if 'LogId' not in log_data:
        log_data["LogId"] = context.get_context_id()

    # TraceId
    log_data["TraceId"] = context.get_trace_id()

    # FollowFrom
    log_data["FollowFrom"] = context.get_follow_from()

    # 日志分类
    log_data["LogCategory"] = table

    # 上报系统名称，这里可以区分日志是来自那个系统上报的
    report_system = _get_report_system()
    log_data["ReportSystem"] = report_system

    # 环境标识
    env_flag = _get_env()
    log_data["EnvFlag"] = env_flag

    # 推送到变更topic
    upload_data = {"topic": topic,
                   "data": [{
                       "timestamp": int(round(time.time() * 1000)),
                       "message": log_data
                   }]
                   }
    for i in range(3):
        try:
            resp = curl.raw_request("POST", url, json.dumps(upload_data), timeout=20)
            if resp.json()["msg"] != "OK":
                continue
            break
        except requests.exceptions.ReadTimeout:
            pass

    # 推送到dcopstopic
    upload_data = {"topic": dcops_topic,
                   "data": [{
                       "timestamp": int(round(time.time() * 1000)),
                       "message": log_data
                   }]
                   }

    for i in range(3):
        try:
            resp = curl.raw_request("POST", url, json.dumps(upload_data), timeout=20)
            if resp.json()["msg"] != "OK":
                continue
            break
        except requests.exceptions.ReadTimeout:
            pass
