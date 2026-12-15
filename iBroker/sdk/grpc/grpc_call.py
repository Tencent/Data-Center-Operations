#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2021/3/12 10:34

# @Site    :
# @File    : test.py.py
# @Software: PyCharm
import sys
import json
import time
import inspect
import grpc
from google.protobuf.json_format import MessageToDict
from google.protobuf.json_format import ParseDict
from google.protobuf import wrappers_pb2 as wrappers
from iBroker.sdk.grpc.protobuf.device_manager import device_member_pb2, device_member_pb2_grpc
from iBroker.sdk.grpc.protobuf.device_manager import ngw_service_pb2, ngw_service_pb2_grpc  # pylint: disable=unused-import
from iBroker.logone import logger

_HOST = ''
_PORT = ''

try:
    from synchronize import make_synchronized
except ImportError:
    def make_synchronized(func):
        import threading
        func.__lock__ = threading.Lock()

        def synced_func(*args, **kws):
            with func.__lock__:
                return func(*args, **kws)

        return synced_func

MAX_GRPC_COST = 0.0


class GrpcHandler(object):
    _instances = {}

    @make_synchronized
    def __new__(cls, *args, **kwargs):
        key = str(args) + str(kwargs)
        if key not in cls._instances:
            cls._instances[key] = object.__new__(cls)
        return cls._instances[key]

    def __init__(self, host="127.0.0.1", port=50051, authkey=None,
                 timeout=3, debug=0):
        self.host = host
        self.port = str(port)
        self.timeout = timeout
        self.debug = debug
        self.channel = None
        self.stub = None
        self.metadata = [("authkey", authkey)]
        # self.connect()

    def __del__(self):
        if self.channel:
            self.channel.close()

    def connect(self):
        self.channel = grpc.insecure_channel(self.host + ":" + self.port)

    def get_method_class(self, method, pb2_grpc):
        """
        Get stub class which include the target function
        :param method: string: method name
        :param pb2_grpc: string: pb2_grpc file name
        """
        cls_members = inspect.getmembers(getattr(sys.modules[__name__], pb2_grpc), inspect.isclass)
        # get all stub class
        method_class_list = []
        for name, obj in cls_members:
            if name.find("Stub") != -1:
                method_class_list.append(obj)

        # no stub
        if len(method_class_list) == 0:
            raise Exception("Stub class is not exist.")

        # find target method and return
        for obj in method_class_list:
            try:
                inspect.getmembers(getattr(obj(self.channel), method), inspect.isfunction)
            except AttributeError:
                continue
            return obj

    # 传递dict类型的参数，利用pb2来转化
    def grpc_call(self, model, method, cls_info, request, common_pb2=False):
        '''
        通过method获取配置yaml文件中的实例化类和信息
        :param method:
        :param request:
        :return:
        '''
        # pyfile = "alarm_policy"
        # cls_info = "AlarmPolicyInfo"

        service_pb2_grpc = "%s_%s" % (model, "pb2_grpc")
        service_pb2 = "%s_%s" % (model, "pb2")
        self.stub = self.get_method_class(method, service_pb2_grpc)(self.channel)
        # self.stub = self.get_grpc_pb2_obj(service_pb2_grpc)(self.channel)
        # self.stub = fcr_ctl_service_pb2_grpc.FcrCtlServiceStub(self.channel)
        if not self.stub:
            print("Fail to create GRPC stub")
            return
        if self.debug:
            print("Connect GRPC server successfully")

        global MAX_GRPC_COST
        start = time.time()
        if common_pb2:
            service_pb2 = "common_pb2"
        request = self.dict2pb(service_pb2, cls_info, request)
        print(request)
        ret = getattr(self.stub, method)(request=request, metadata=self.metadata)
        end = time.time()
        delta = end - start
        if delta > MAX_GRPC_COST:
            MAX_GRPC_COST = delta
        json_body = {
            'model': model,
            'method': method,
            'cls_info': cls_info,
            'request': request,
            'delta': delta,
            'return': MessageToDict(ret),
        }
        logger.info(str(json_body))
        return MessageToDict(ret)

    def dict2pb(self, pb2, input_info, dict_request):
        '''
        通过pb2字符串，传参类型，找出pb2中该传参类型的实例化，然后转化dict为pb2
        :param pb2: string
        :param input_info: string
        :param dict_request: dict
        :return: pb2 object
        '''
        # pb2_obj = self.get_grpc_pb2_obj(pb2, cls_info=input_info, message_type=True)
        # model_module = getattr(sys.modules[__name__], pb2)()
        md = getattr(sys.modules[__name__], pb2)
        return ParseDict(dict_request, getattr(md, input_info)())

    # print sys.modules[__name__]
    def get_grpc_pb2_obj(self, pb2_grpc, cls_info="Stub", message_type=False):
        """
        :param pb2_grpc: string；pb2_grpc字符串找Stub的类实例化，pb2字符串，找传参类型的实例化
        :param cls_info: string； 反射机制找出该pb2_grpc中的类实例化，根据cls_info关键字匹配
        :return: object；该类的实例化对象
        """
        clsmembers = inspect.getmembers(getattr(sys.modules[__name__], pb2_grpc), inspect.isclass)

        for name, obj in clsmembers:
            if message_type:
                if name == cls_info:
                    return obj
            else:
                if name.find(cls_info) != -1:
                    return obj


def run():
    #
    # with create_client_channel(_HOST + ':' + _PORT) as channel:
    #     send_rpc(channel)
    # 连接到 grpc 服务器
    # , options = "authkey:afda43c51cb7ffef7138b887ad725de8e2dd9adb"
    conn = grpc.insecure_channel(_HOST + ':' + _PORT)

    # 连接到相关的服务
    client = device_member_pb2_grpc.DeviceMemberServiceStub(channel=conn)
    data = {
        "deviceId": "9ebdfac7-72b8-498d-b1ca-1e6ce92da7db", "isMaintaining": False
    }

    print(ParseDict(data, device_member_pb2.UpdateDeviceMemberStatusInfo()))
    boo = wrappers.BoolValue(value=False)
    # 请求内容
    metadata = [("authkey", "afda43c51cb7ffef7138b887ad725de8e2dd9adb")]
    res = client.updateDeviceMemberStatusInfo(
        device_member_pb2.UpdateDeviceMemberStatusInfo(deviceId="9ebdfac7-72b8-498d-b1ca-1e6ce92da7db",
                                                       isMaintaining=boo), metadata=metadata)
    # 输出结果
    print('received:', json.dumps(MessageToDict(res)))


if __name__ == '__main__':
    grpc_handler = GrpcHandler(host="", port=8210, authkey="")
    dict_param = {"deviceId": "9ebdfac7-72b8-498d-b1ca-1e6ce92da7db", "isMaintaining": False}
    grpc_handler.connect()
    # print(grpc_handler.grpc_call("device_member", "updateDeviceMemberStatusInfo", "UpdateDeviceMemberStatusInfo",
    #                              dict_param))
    print(grpc_handler.grpc_call("device_member", "queryDeviceMember", "QueryDeviceMemberRequest",
                                 {}))
