#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2022/1/17 15:24

# @Site    :
# @File    : flowgw.py
# @Software: PyCharm


import json

from iBroker.sdk.task.context import get_context

from .. import config, curl, dic, environment, context
from . import base


def request(action: str, method: str, data: dict = None, ext_data: dict = None, timeout: int = 60) -> dict:
    """
    请求gnetops接口统一出口逻辑
    :param action:
    :param method:
    :param data:
    :param ext_data:
    :param timeout:
    :return:
    """

    cinfo = config.get_config_map("FlowGWApiInfo")
    url = cinfo.get("Url")
    if environment.is_tke_nbroker():
        url_tke = cinfo.get("UrlTke", "")
        if url_tke:
            url = url_tke

    system_id = cinfo.get("SystemId")
    secret_key = cinfo.get("SecretKey")

    reqdata = {
        "Action": action,
        "Method": method,
        "SystemId": system_id,
        "Data": data,
    }
    if ext_data:
        reqdata.update(ext_data)
    postdata = json.dumps(reqdata)
    headers = base.make_authorization_for_seine(secret_key=secret_key, system_id=system_id, request_body_data=postdata)

    headers["Content-Type"] = "application/json"

    def _callback(respdata) -> (int, str):
        """
        解析请求结果数据的状态码以及相关的错误消息
        :param respdata:
        :return:
        """
        code = int(dic.get(respdata, "Return", '0', "netops返回数据不合法"))
        errmsg = dic.get(respdata, "Details", "")
        return code, errmsg

    # 开始发起请求
    resp = curl.post("{}-{}".format(action, method), "flowgw", url, postdata, append_header=headers, timeout=timeout,
                     ret_code_callback=_callback)
    result = resp.json()
    return dict(result).get("Data", None)


def get_flow_svckey() -> str:
    """
    获取流程引擎标识
    :return:
    """
    svckey = get_context().svckey
    if svckey:
        return svckey

    cxt_data = context.get_context()
    task_info = cxt_data.get("TaskInfo", {})
    if task_info:
        return task_info.get("SvcKey")
