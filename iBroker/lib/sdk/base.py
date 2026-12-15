"""
对外访问相关逻辑基础封装

@created 2020-6-15
"""
import hashlib
import hmac
import time
import base64
import random
import string


def make_authorization_for_seine(system_id: str, secret_key: str, request_body_data: str,
                                 is_hmac_sha512: bool = True) -> dict:
    """
    生成一个Seine风格的签名头部, 支持HMAC-SHA-256 / HMAC-SHA-512 两种签名算法
    :param system_id:
    :param secret_key: 签名密钥
    :param request_body_data: 向API接口所发送的请求数据的body部分
    :param is_hmac_sha512: 指定为 true 使用 HMAC-SHA-512算法签名, 否则使用HMAC-SHA-256算法签名
    :return: 返回完成签名的头部数据
    """
    timestamp = int(time.time())

    # 拼装需要参与签名的数据
    str_to_sig = "{}{}".format(timestamp, request_body_data)

    # 确定签名算法
    algo = hashlib.sha512
    algo_name = "HMAC-SHA-512"
    if not is_hmac_sha512:
        algo = hashlib.sha256
        algo_name = "HMAC-SHA-256"

    # 开始签名
    hmacobj = hmac.new(bytes.fromhex(secret_key), bytes(str_to_sig, "utf-8"), digestmod=algo)

    # 签名结果转换为16进制的形式
    signature = hmacobj.hexdigest()

    return {
        "Authorization": "{} Timestamp={},Signature={},SystemId={}".format(algo_name, timestamp, signature, system_id),
    }


def make_authorization_for_kong(username: str, secret: str, body: str) -> dict:
    """
    生成Kong的Hmac鉴权头部, 仅适配了hmac-sha256加密方式
    :param username:
    :param secret: 签名密钥
    :param body: 向API接口所发送的请求数据的body部分
    :return: 返回完成签名的头部数据
    """

    return get_auth_header(username, secret, body)


def __sha256_digest_base64(content):
    """ sha256计算内容摘要
    """
    content_bytes = bytes(content, "utf-8")
    # content_bytes = content
    content_sha256_digest = hashlib.sha256(content_bytes).digest()
    content_sha256_digest_base64_decode = base64.b64encode(content_sha256_digest).decode()
    content_digest = 'SHA-256={}'.format(content_sha256_digest_base64_decode)
    return content_digest


def __hmac_sha256_base64(secret, str_to_sign):
    """ 生成sha256加密串
    """
    signature = hmac.new(bytes(secret, "utf-8"), bytes(str_to_sign, "utf-8"),
                         digestmod=hashlib.sha256).digest()
    str_base64 = base64.b64encode(signature).decode()
    return str_base64


def get_auth_header(username, secret, body):
    # 生成body的sha256加密串
    body_digest = __sha256_digest_base64(body)

    # 生成当前GMT时间，注意格式不能改变，必须形如：Wed, 14 Aug 2019 09:09:28 GMT
    gm_time = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime())

    # 拼装待签名的数据
    str_to_sign = "date: {}\ndigest: {}".format(gm_time, body_digest)

    # 生成签名
    signature = __hmac_sha256_base64(secret, str_to_sign)

    # 拼装headers
    headers = {
        'Authorization': 'hmac username=\"{}\", algorithm=\"hmac-sha256\", headers=\"date digest\", '
                         'signature=\"{}\"'.format(username, signature),
        'Digest': body_digest,
        'Date': gm_time}
    return headers


def make_authorization_for_nm(app_key: str, app_code: str) -> dict:
    """
    生成网关微服务平台鉴权头部
    :param app_key:
    :param app_code:
    :return:
    """
    timestamp = str(int(time.time()))
    # 获取一个10位的随机字符串，用来签名
    random_str = "".join(random.sample(string.ascii_letters + string.digits, 10))
    # 签名方式可参考http://example.com/group/568/articles/show/375955
    tmp_list = [app_key, app_code, random_str, timestamp]
    data_list = sorted(tmp_list)
    data_str = "".join(data_list)
    m_str = hashlib.md5()
    m_str.update(data_str.encode("utf-8"))
    sign = m_str.hexdigest().upper()
    header = {
        "Content-type": "application/json",
        "appCode": app_code,
        "random": random_str,
        "sign": sign,
        "time": timestamp
    }
    return header
