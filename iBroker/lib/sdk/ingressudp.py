"""
Ingress UDP服务访问封装

@created 2020-12-20
"""
import socket
import time
from . import gnetops
from .. import config
from iBroker import __version__

_local_ip = None


def get_host_ip():
    """
    这个方法是目前见过最优雅获取本机服务器的IP方法了。没有任何的依赖，也没有去猜测机器上的网络设备信息。
    而且是利用 UDP 协议来实现的，生成一个UDP包，把自己的 IP 放如到 UDP 协议头中，然后从UDP包中获取本机的IP。
    这个方法并不会真实的向外部发包，所以用抓包工具是看不到的。但是会申请一个 UDP 的端口，所以如果经常调用也会比较耗时的，这里如果需要可以将查询到的IP给缓存起来，性能可以获得很大提升。
    :return:
    """
    global _local_ip
    s = None
    try:
        if not _local_ip:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            _local_ip = s.getsockname()[0]
        return _local_ip
    finally:
        if s:
            s.close()


# def request(action: str, method: str, data=None, extdata=None, is_sync: bool = False):
#     """
#     通过UDP的方式请求Ingress服务
#     :param action:
#     :param method:
#     :param data:
#     :param extdata:
#     :param is_sync:
#     :return:
#     """
#     conf_data = config.get_config_map("IngressUploadLog")
#     host = conf_data.get("Host", "")
#     port = conf_data.get("Port", 0)
#     system_id = conf_data.get("SystemId", "0")
#     secret_key = conf_data.get("SecretKey", "")
#
#     reqdata = {
#         "Action": action,
#         "Method": method,
#         "SystemId": system_id,
#         "Data": data,
#     }
#     if extdata:
#         reqdata.update(extdata)
#     reqdata_str = json.dumps(reqdata)
#
#     header = base.make_authorization_for_seine(system_id, secret_key, reqdata_str, False)
#     authorization = header.get("Authorization")
#
#     reqdata_str = "#" + authorization + "#" + reqdata_str
#
#     if is_sync:
#         # 同步方式
#         udp.send(host, port, reqdata_str, True)
#         return None
#     else:
#         # 异步方式
#         return udp.send(host, port, reqdata_str, False)


def upload_sdk_version(project_type: str):
    """
    通过UDP的方式，上报基础SDK版本号到Ingress系统上
    :param project_type:
    :return:
    """
    data = {
        "ProjectName": config.get_safe_system_cn_name(),
        "ProjectType": project_type,
        "RunEnv": config.get_safe_env_flag(),
        "SdkVersion": __version__,
        "IpAddress": get_host_ip(),
        "ReportTime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    }
    return gnetops.operate_request(action="OperateData", method="run", data=data, optype="Add")
