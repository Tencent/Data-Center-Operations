#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2020/1/2 16:29

# @Site    :
# @Update  : 将url写入配置中心，修改"更新群聊"url的后缀为updateChat
# @File    : chatops.py

# 说明：模块名 / 类常量 / 关键字参数沿用既有 SDK 公开约定，重命名会破坏调用方。
# pylint: disable=invalid-name

import requests
from iBroker.lib import config
from iBroker.sdk.base.remoteCall import RemoteCall

URL_COMMON = config.get_config_string('chatops_robot_common_url')


class ChatOpsSend(RemoteCall):
    """
    chatops推送消息

    调用示例：ChatOpsSend('chat id', 'message content', msg_type='text', des_type='group').call()
    """

    URL_PREFIX = URL_COMMON + 'send_Message'
    DEFAULT_METHOD = 'POST'

    def __init__(self, user_name: str, msg_content: str, msg_type: str, des_type: str):
        """

        :param user_name: 推送对象的企业微信ID或群聊ID
        :param msg_content: 推送文本内容
        :param msg_type: 消息类型
        :param des_type: 推送对象类型;  1.group 群聊；2.single 个人
        """
        super(ChatOpsSend, self).__init__()
        self.payload = {
            "user_name": user_name,
            "msg_content": msg_content,
            "msg_type": msg_type,
            "des_type": des_type
        }


class ChatOpsRichText(RemoteCall):
    """
    chatops推送消息
    """
    URL_PREFIX = URL_COMMON + 'send_Message'
    DEFAULT_METHOD = 'POST'

    def __init__(self, user_name: str, msg_content, des_type: str, mentioned: [], msg_type='rich_text'):
        """
        :param user_name:
        :param msg_content: 支持传入 list 封装好全部发送的数据，也支持传入字符串，内部帮助封装
        :param msg_type:
        :param des_type:
        {
            "user_name":"REDACTED",
            "msg_type":"rich_text",
            "des_type":"group",
            "msg_content":[
                {
                    "type":"text",
                    "text":{
                        "content":"Holiday Request For User(http://xxxxx)"
                    }
                },
                {
                    "type":"mentioned",
                    "mentioned":{
                        "userlist":[
                            ""
                        ]
                    }
                }
            ]
        }
        """
        super(ChatOpsRichText, self).__init__()
        self.payload = {
            "user_name": user_name,
            "msg_type": msg_type,
            "des_type": des_type
        }
        # 传入封装好的格式，参考参数说明中的示例
        if isinstance(msg_content, list):
            self.payload['msg_content'] = msg_content
        # 传入字符串，帮助封装格式
        elif isinstance(msg_content, str):
            msg = [
                {
                    "type": "text",
                    "text": {
                        "content": msg_content
                    }
                },
                {
                    "type": "mentioned",
                    "mentioned": {
                        "userlist": mentioned
                    }
                }
            ]
            self.payload['msg_content'] = msg


class ChatOpsCreateChat(RemoteCall):
    """
    chatops推送消息
    """
    URL_PREFIX = URL_COMMON + 'createChat'
    DEFAULT_METHOD = 'POST'

    def __init__(self, chat_name: str, user_list: list):
        """
        chatops拉群
        :param chat_name:群聊名称
        :param user_list:用户列表
        :return返回群聊id，后续消息推送通过该id进行
        """
        super(ChatOpsCreateChat, self).__init__()
        self.payload = {
            "chatName": chat_name,
            "userList": user_list,
        }


class ChatOpsUpdateChat(RemoteCall):
    """
    chatops更新群
    """
    URL_PREFIX = URL_COMMON + 'updateChat'
    DEFAULT_METHOD = 'POST'

    def __init__(self, chat_name: str, chat_id: str, add_user_list: list, del_user_list: list):
        """
        chatops更新群
        :param chat_name:群聊名称
        :param user_list:用户列表
        :return返回群聊id，后续消息推送通过该id进行
        """
        super(ChatOpsUpdateChat, self).__init__()
        self.payload = {
            "chat_id": chat_id,
            "chat_name": chat_name,
            "add_user_list": add_user_list,
            "del_user_list": del_user_list,
        }


class ChatOpsSendMarkdown(RemoteCall):
    """chatops推送订阅消息
    """
    URL_PREFIX = URL_COMMON + 'send_markdown_message'
    DEFAULT_METHOD = 'POST'

    def __init__(self, service_name, msg_content):
        super(ChatOpsSendMarkdown, self).__init__()
        self.payload = {
            'service_name': service_name,
            'msg_content': msg_content
        }


class ChatOpsGetChat(RemoteCall):
    """
    获取群聊信息，包括群名群成员
    """

    URL_PREFIX = URL_COMMON + 'getChat'
    DEFAULT_METHOD = 'POST'

    def __init__(self, chat_id: str):
        super(ChatOpsGetChat, self).__init__()
        self.payload = {
            'chat_id': chat_id,
        }


def ChatopsSendFile(file_path: str, chat_id: str, send_type: str = "group"):
    """
    通过机器人向企业微信发送文件
    """

    files = {'file': open(file_path, "rb")}
    upload_file_url = config.get_config_string("upload_file_url")
    upload_response = requests.post(upload_file_url, files=files)

    media_id = upload_response.json().get("media_id")

    chatops_obj = ChatOpsSend(chat_id, str(media_id), "file", send_type)
    chatops_obj.URL_PREFIX = config.get_config_string("chatops.url_prefix")
    chatops_obj.call()


if __name__ == '__main__':
    send_result = ChatOpsSend(
        # user_name为微信群聊id
        user_name="ww3012283061",
        msg_content="测试sdk",
        msg_type="text",
        des_type="group"
    ).call()
