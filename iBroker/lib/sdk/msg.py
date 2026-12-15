"""
消息发送接口封装

@created 2020-5-27
"""

import json

from .. import curl, config
from ..exception import LogicException, EC_OUTER_API_ERR
from . import base


def send_by_feature_id(feature_id: int, title: str, content: str):
    """
    通用消息特性ID来发送消息
    :param feature_id:
    :param title:
    :param content:
    :return:
    """
    send(title, content, feature_id)


def send(title: str, content: str, feature_id: int = 0, sender: str = "", receivers: str = "", cc_users: str = "",
         notice_type: str = "", astringe_minute: int = 5):
    """
    调用消息发送接口出口
    :param title:
    :param content:
    :param feature_id:
    :param sender:
    :param receivers:
    :param cc_users:
    :param notice_type:
    :param astringe_minute:
    :return:
    """

    # 定位相关的请求信息
    cinfo = config.get_config_map("MessageApiInfo")
    url = cinfo.get("Url", "")
    system_id = cinfo.get("SystemId", 0)
    system_key = cinfo.get("SystemKey", "")
    secret_key = cinfo.get("SecretKey", "")
    reqdata = {
        "Action": "SendAlarmNotice",
        "SystemKey": system_key,
        "Data": {
            "AlarmFeatureId": feature_id,
            "Sender": sender,
            "Receivers": receivers,
            "CC": cc_users,
            "NoticeType": notice_type,
            "AstringeMinute": astringe_minute,
            "Title": title,
            "Content": content
        }
    }
    postdata = json.dumps(reqdata)
    auth_header = base.make_authorization_for_seine(system_id, secret_key, postdata)

    def _callback(retdata: dict) -> (int, str):
        if isinstance(retdata, dict):
            return retdata.get("Return", -1), retdata.get("Message", "")

    resp = curl.post("SendMessage", "iyunwei.unify", url, postdata, auth_header, ret_code_callback=_callback,
                     is_alarm=False)
    result = dict(resp.json())
    if result.get("Return", 1) != 0:
        LogicException(result.get("Message", ""), EC_OUTER_API_ERR)
