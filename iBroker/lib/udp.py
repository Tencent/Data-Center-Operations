"""
UDP应用协议相关封装

@created 2021/7/5
"""

import socket

from . import exception


def send(udp_server_ip: str, udp_server_port: int, message: str, is_wait_resp: bool = False) -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.sendto(message.encode("utf-8"), (udp_server_ip, udp_server_port))
        if is_wait_resp:
            sock.settimeout(4)
            data, addr = sock.recvfrom(2048)
            if data:
                return data.decode("utf-8")
        sock.close()
        return ""
    except socket.timeout as err:
        raise exception.LogicException("UDP请求({}:{})响应超时，详情：{}".format(
            udp_server_ip, udp_server_port, str(err)),
            exception.EC_INNER_ERR)
    except Exception as err:  # pylint: disable=broad-except
        raise exception.LogicException("UDP请求({}:{})失败，详情：{}".format(
            udp_server_ip, udp_server_port, str(err)), exception.EC_INNER_ERR)
