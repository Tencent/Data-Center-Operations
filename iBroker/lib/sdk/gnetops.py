#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@created 2020-6-15
"""

import json

from .. import config, curl, dic, environment
from . import base


def request_otob(action: str, method: str, data: dict = None, ext_data: dict = None, timeout: int = 20) -> dict:
    """
    请求otob接口
    :param action:
    :param method:
    :param data:
    :param ext_data:
    :param timeout:
    :return:
    """
    cinfo = config.get_config_map("GnetopsApiInfo")
    url = cinfo.get("Url")
    system_id = cinfo.get("SystemId")
    secret_key = cinfo.get("SecretKey")
    scheme = "otob"

    # 如果自己指定调用哪个系统
    if scheme:
        url_scheme = cinfo.get("Url_{}".format(scheme), "")
        system_id_scheme = cinfo.get("SystemId_".format(scheme), "")
        secret_key_scheme = cinfo.get("SecretKey_".format(scheme), "")
        if url_scheme:
            url = url_scheme
        if system_id_scheme:
            system_id = system_id_scheme
        if secret_key_scheme:
            secret_key = secret_key_scheme

    if environment.is_tke_nbroker():
        url_tke = cinfo.get("UrlTke", "")
        if url_tke:
            url = url_tke
        if scheme:
            url_tke_scheme = cinfo.get("UrlTke_{}".format(scheme), "")
            if url_tke_scheme:
                url = url_tke_scheme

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
        code = int(dic.get(respdata, "Return", '0', "otob返回数据不合法"))
        errmsg = dic.get(respdata, "Details", "")
        return code, errmsg

    # 开始发起请求
    resp = curl.post("{}-{}".format(action, method), "otob", url, postdata, append_header=headers, timeout=timeout,
                     ret_code_callback=_callback)
    result = resp.json()
    return dict(result).get("Data", None)


def request(action: str, method: str, data: dict = None, ext_data: dict = None, timeout: int = 20,
            scheme: str = '', is_extract_data: bool = True) -> dict:
    """
    请求gnetops接口统一出口逻辑
    :param action:
    :param method:
    :param data:
    :param ext_data:
    :param timeout:
    :param scheme:
    :param is_extract_data:
    :return:
    """

    cinfo = config.get_config_map("GnetopsApiInfo")
    url = cinfo.get("Url")
    system_id = cinfo.get("SystemId")
    secret_key = cinfo.get("SecretKey")

    # 如果自己指定调用哪个系统
    if scheme:
        url_scheme = cinfo.get("Url_{}".format(scheme), "")
        system_id_scheme = cinfo.get("SystemId_".format(scheme), "")
        secret_key_scheme = cinfo.get("SecretKey_".format(scheme), "")
        if url_scheme:
            url = url_scheme
        if system_id_scheme:
            system_id = system_id_scheme
        if secret_key_scheme:
            secret_key = secret_key_scheme

    if environment.is_tke_nbroker():
        url_tke = cinfo.get("UrlTke", "")
        if url_tke:
            url = url_tke
        if scheme:
            url_tke_scheme = cinfo.get("UrlTke_{}".format(scheme), "")
            if url_tke_scheme:
                url = url_tke_scheme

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
    resp = curl.post("{}-{}".format(action, method), "gnetops", url, postdata, append_header=headers, timeout=timeout,
                     ret_code_callback=_callback)
    result = resp.json()
    if is_extract_data:
        return dict(result).get("Data", None)
    else:
        return result


def operate_request(action: str, method: str, optype: str, data: dict = None, ext_data: dict = None,
                    timeout: int = 20) -> dict:
    """
    操作类请求gnetops接口统一出口逻辑
    :param action:
    :param method:
    :param data:
    :param ext_data:
    :param timeout:
    :param scheme:
    :return:
    """

    cinfo = config.get_config_map("GnetopsApiInfo")
    url = cinfo.get("Url")
    system_id = cinfo.get("SystemId")
    secret_key = cinfo.get("SecretKey")

    if optype == "Delete":
        reqdata = {
            "Action": action,
            "Method": method,
            "SystemId": system_id,
            "OpType": optype,
            "Conditions": data,
        }
    else:
        reqdata = {
            "Action": action,
            "Method": method,
            "SystemId": system_id,
            "OpType": optype,
            "Columns": data,
        }

    if ext_data:
        reqdata.update(ext_data)
    postdata = json.dumps(reqdata)
    headers = base.make_authorization_for_seine(secret_key=secret_key, system_id=system_id, request_body_data=postdata)

    headers["Content-Type"] = "application/json"

    # 开始发起请求
    resp = curl.post("{}-{}".format(action, method), "gnetops", url, postdata, append_header=headers, timeout=timeout)
    result = resp.json()
    return result


def common_query(schema_id: str, result_columns: list, search_condtions: dict, sorts: list = None,
                 start: int = 0, size: int = 200) -> list:
    """
    获取gnetops通用列表接口相关信息
    :param schema_id:
    :param result_columns: 待获取的列信息
    :param search_condtions: 查询条件
    :param sorts: 排序条件，格式如 [{"Column":"TicketId","SortType":"asc"}]
    :param start: 获取数据的开始位置
    :param size: 获取数据长度
    :return: 两个返回值，第一个为数据列表，第二个值为条件总共
    """
    ext_data = {
        "SchemaId": schema_id,
        "ReturnTotalRows": 0,
    }

    columns = dict()
    data = {
        "Limit": {
            "Size": size,
            "Start": start
        }
    }

    if result_columns:
        for itm in result_columns:
            columns[itm] = ""

    data["ResultColumns"] = columns
    if search_condtions:
        data["SearchCondition"] = search_condtions

    if sorts:
        data["Sorts"] = sorts

    result = request("QueryData", "Run", data=data, ext_data=ext_data)
    return result.get("List", list())


def create_ticket(flow_key: str, description: str, ticket_level: str, title: str, creator: str, concern: str = "",
                  deal: str = "", source: str = "", custom_var: dict = None):
    """

    :param flow_key: 流程key
    :param description: 工单描述
    :param ticket_level: 工单等级1,2,3
    :param title: 标题
    :param creator: 创建者
    :param concern: 关注人 ;号分割
    :param deal: 处理人;号分割
    :param source: 来源
    :param custom_var: 自定义输入变量
    :return:工单号
    """
    data = {
        "ProcessDefinitionKey": flow_key,
        "Source": source,
        "TicketDescription": description,
        "TicketLevel": ticket_level,
        "TicketTitle": title,
        "UserInfo": {
            "Concern": concern,
            "Creator": creator,
            "Deal": deal
        }
    }
    if custom_var:
        data["CustomVariables"] = custom_var
    return request(action="Ticket", method="Create", data=data)


def send_markdown_msg(send_to: list, content: str):
    data = {
        "SendTo": send_to,
        "MsgContent": content
    }
    return request(action="WeWork", method="SendMarkdownMsg", data=data)


def send_barcode_msg(send_to: list, content: str):
    data = {
        "SendTo": send_to,
        "MsgContent": content
    }
    return request(action="WeWork", method="SendBarCodeMsg", data=data)
