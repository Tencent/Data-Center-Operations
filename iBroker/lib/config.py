"""
配置获取基础逻辑

@created 2020-5-25
"""
import base64
import hashlib
import hmac
import json
import time

import os

from . import cache, pathconst, curl, exception, filesystem, logger
from . import common
from .exception import LogicException, EC_INNER_ERR
from . import tse_config


def get_config_string_old(key: str, defval: str = "", is_raise_errmsg: bool = True, is_use_cache: bool = True) -> str:
    """
    获取一个配置项
    :param key:
    :param defval:
    :param is_raise_errmsg:
    :param is_use_cache: 是否使用缓存，如果True，则存在60秒的配置缓存
    :return:
    """
    data = _get_configs(is_use_cache)
    if data and key in data:
        return data[key]

    if is_raise_errmsg:
        raise LogicException("configuration item {} is not defined".format(key), EC_INNER_ERR)
    return defval


def get_config_string(key: str, defval: str = "", is_raise_errmsg: bool = True, is_use_cache: bool = True) -> str:
    """
    获取一个配置项
    :param key:
    :param defval:
    :param is_raise_errmsg:
    :param is_use_cache: 是否使用缓存，如果True，则存在60秒的配置缓存
    :return:
    """
    # data = _get_configs(is_use_cache)
    # if data and key in data:
    #     return data[key]
    #
    config_data, error = tse_config.TseConfig.get_nacos_configs()
    if error is None and key in config_data:
        cinfo_str = config_data[key]
        # 去除转义符号
        cleaned_str = cinfo_str.replace('\\"', '"').replace('\\\\', '\\')
        # if "{" in cleaned_str and "}" in cleaned_str:
        #     cinfo = json.loads(cleaned_str)
        # else:
        #     cinfo = cleaned_str
        return cleaned_str
    else:
        raise LogicException("configuration item {} is not defined".format(key), EC_INNER_ERR)

    # if is_raise_errmsg:
    #     raise LogicException("configuration item {} is not defined".format(key), EC_INNER_ERR)
    # return defval


def get_config_table(sub_group: str, is_raise_errmsg: bool = True) -> list:
    """
    获取一个表格配置数据
    :param sub_group: 配置子分组，即二级分组，不包含一级分组名称，
                        一级分组名称在本地(configs/com-config.conf)配置项BizGroup中统一配置
    :param is_raise_errmsg:
    :return:
    """
    # 从业务特定的配置组中获取配置
    group = sub_group
    biz_group = get_local_config_string("BizGroup", "", False)
    if biz_group:
        group = biz_group + "." + sub_group
    result = rainbow_config_center(group)
    if result:
        return list(result.values())
    if is_raise_errmsg:
        raise LogicException("table configuration item not found in group {}".format(group), EC_INNER_ERR)
    return []


def get_config_map(key: str, defval: dict = None, is_raise_errmsg: bool = True, is_use_cache: bool = True) -> dict:
    """
    获取一个字典形式的配置项内容
    :param key:
    :param defval:
    :param is_raise_errmsg:
    :param is_use_cache:
    :return:
    :rtype dict
    """
    result = get_config_string(key, is_use_cache=is_use_cache)
    retval = common.decode_json(result)
    if retval:
        return retval
    if is_raise_errmsg:
        raise LogicException("configuration item {} is not a json data".format(key), EC_INNER_ERR)
    return defval


def system_en_name(is_raise_errmsg: bool = True) -> str:
    """
    获取当前系统英文名称
    :return:
    """
    return get_local_config_string("SystemEnName", is_raise_errmsg=is_raise_errmsg)


def get_safe_system_en_name():
    """
    获取上报系统名称，兼容nbroker系统的获取
    :return:
    """
    return get_safe_system_cn_name()


def get_safe_system_cn_name():
    """
    获取上报系统名称，兼容nbroker系统的获取
    :return:
    """
    sysname = system_en_name(False)
    if not sysname:
        # 尝试从PROJECTFLAG环境变量中定位
        sysname = get_config_private_env("PROJECTFLAG", is_raise_errmsg=False)
    if not sysname:
        sysname = "unknown"
    return sysname


def get_safe_env_flag():
    """
    获取上报系统的当前环境，兼容nbroker系统的获取
    :return:
    """
    envflag = get_env_flag(False)
    if not envflag:
        # 尝试从环境变量BRANCH中获取标识
        envflag = get_config_private_env("BRANCH", is_raise_errmsg=False)
    if not envflag:
        envflag = "unknown"
    return envflag


def system_cn_name(is_raise_errmsg: bool = True) -> str:
    """
    获取当前系统中文名称
    :return:
    """
    return get_local_config_string("SystemCnName", is_raise_errmsg=is_raise_errmsg)


def get_config_private_env(key: str, defval: str = "", is_raise_errmsg: bool = True) -> str:
    """
    获取私有配置项，首先从环境变量中获取，如果不存在，则从私有配置文件private.env中获取
    :param key:
    :param defval:
    :param is_raise_errmsg:
    :return:
    """
    result = os.getenv(key, "")
    if result:
        return result

    return get_config_private(key, defval, is_raise_errmsg)


def get_config_private(key: str, defval: str = "", is_raise_errmsg: bool = True) -> str:
    """
    获取私有配置项，仅从私有配置文件private.env中获取
    :param key:
    :param defval:
    :param is_raise_errmsg:
    :return:
    """
    private_file = pathconst.ROOT_DIR + pathconst.DS + "private.env"
    if not filesystem.file_exists(private_file):
        if is_raise_errmsg:
            _err_private_key_not_found(key)
        else:
            return defval

    confdata = common.get_config_from_file(private_file)
    if len(confdata) > 0 and key in confdata:
        return confdata[key]

    # 定位配置项失败
    if is_raise_errmsg:
        _err_private_key_not_found(key)
    return defval


def get_remote_config_center_with_group(group_name, key) -> dict:
    """
    从远程配置中心中，获取配置所有相关的配置项
    :return:
    """

    # 从配置中心中获取默认的配置集数据
    all_config = rainbow_config_center(group_name)

    if all_config and key in all_config:
        return all_config[key]
    else:
        raise LogicException("{}在配置中心{}中不存在".format(key, group_name))


def get_local_config_string(key: str, defval: str = "", is_raise_errmsg: bool = True) -> str:
    """
    获取一个本地配置项，目录配置文件为 configs/com-config.conf
    :param key:
    :param defval: 如果配置不存在，则返回默认值
    :param is_raise_errmsg: 指定为True时，如果配置不存在，则抛出错误异常
    :return:
    """
    confdata = _get_local_config_items()
    if confdata and key in confdata:
        return confdata[key]

    # 考虑从环境变量或私有配置中获取
    retval = get_config_private_env(key, defval, is_raise_errmsg=False)
    if retval:
        return retval

    if is_raise_errmsg:
        raise LogicException("configuration item {} is not defined in local configuration file".format(key),
                             EC_INNER_ERR)
    return defval


def get_env_flag(is_raise_errmsg: bool = True) -> str:
    """
    获取当前环境标识，如test/dev/product之类，设置在PythonDeployFlag环境变量中
    :param is_raise_errmsg:
    :return:
    """
    return get_config_private_env("PythonDeployFlag", is_raise_errmsg=is_raise_errmsg)


def _get_configs(is_use_cache: bool = True) -> dict:
    """
    获取所有的业务配置项k-v, 包括本地配置和远程配置中心的配置
    :param is_use_cache: 是否使用缓存
    :return:
    """
    if is_use_cache:
        confdata = _get_local_config_items()
        # # remote_data = _get_remote_config_center()
        # if not common.empty(remote_data):
        #     confdata.update(remote_data)
        return confdata
    else:
        confdata = _get_local_config_items_no_cache()
        # remote_data = _get_remote_config_center_no_cache()
        # if not common.empty(remote_data):
        #     confdata.update(remote_data)
        return confdata


def _err_private_key_not_found(key: str):
    raise exception.LogicException(
        "configuation item {} not found in private.env or environment variables.".format(key),
        exception.EC_INNER_ERR)


@cache.ExpCache(120)
def _get_local_config_items() -> dict:
    """
    获取本地配置文件中的配置项
    :return:
    """
    return _get_local_config_items_no_cache()


def _get_local_config_items_no_cache() -> dict:
    """
    获取本地配置文件中的配置项，不使用缓存
    :return:
    """
    cfile = pathconst.CONFIG_DIR + pathconst.DS + "com-config.conf"
    if not common.file_exists(cfile):
        return {}
    return common.get_config_from_file(cfile)


@cache.ExpCache(60, identity="nbroker_config_cache")
def _get_remote_config_center() -> dict:
    """
    获取远程配置中心数据，考虑缓存
    :return:
    """
    return _get_remote_config_center_no_cache()


def get_remote_config_with_no_cache() -> dict:
    return _get_remote_config_center_no_cache()


def _get_remote_config_center_no_cache() -> dict:
    """
    从远程配置中心中，获取配置所有相关的配置项
    :return:
    """
    logger.log("INFO", "get config from remote")
    # 当前环境标识，比如 product / test / dev
    envflag = get_env_flag()

    # 从配置中心中获取默认的配置集数据
    data = rainbow_config_center("basesdk.default")

    # 从配置中心中获取当前环境的配置集数据
    data_env = rainbow_config_center("basesdk." + envflag)
    if data_env:
        # 配置项合并
        data.update(data_env)

    # 从业务特定的配置组中获取配置
    biz_group = get_local_config_string("BizGroup", "", False)
    if not biz_group:
        return data

    # 业务配置组默认组
    data_biz_default = rainbow_config_center(biz_group + ".default")
    if data_biz_default:
        data.update(data_biz_default)

    # 业务配置组当前环境组
    data_biz_env = rainbow_config_center(biz_group + "." + envflag)
    if data_biz_env:
        data.update(data_biz_env)

    return data


def rainbow_config_center(groupflag: str) -> dict:
    """
    从rainbow配置中心获取配置项列表
    该函数依赖相关的环境配置
    :param groupflag:
    :return:
    """
    secret_key = get_config_private_env("RainBow_SecretKey")
    app_id = get_config_private_env("RainBow_AppId")
    user_id = get_config_private_env("RainBow_UserId")
    url = get_config_private_env("RainBow_ApiUrl")

    return rainbow_config_center_raw(url, app_id, secret_key, user_id, groupflag)


def rainbow_config_center_raw(url: str, app_id: str, secret_key: str, user_id: str, group: str) -> dict:
    """
    从rainbow配置中心获取配置项列表
    该函数与环境无关，请求接口相关的信息直接传入即可
    :param url:
    :param app_id:
    :param secret_key:
    :param user_id:
    :param group:
    :return:
    """
    sgn_type = "apisign"
    version = "2020"
    sgn_method = "sha256"

    timestamp = str(int(time.time()))
    nonce = str(common.randint(100000, 1000000))

    msg = version + "." + app_id + "." + user_id + "." + timestamp + "." + nonce + "." + sgn_method + "."

    sigbytes = hmac.new(bytes(secret_key, "utf-8"), bytes(msg, "utf-8"), digestmod=hashlib.sha256).digest()

    # 签名结果转换为16进制的形式
    sig = base64.b64encode(sigbytes).decode()

    # 头部设置
    headers = {
        "Content-Type": "application/json;charset=utf-8",
        "rainbow_sgn_type": sgn_type,
        "rainbow_version": version,
        "rainbow_app_id": app_id,
        "rainbow_user_id": user_id,
        "rainbow_timestamp": timestamp,
        "rainbow_nonce": nonce,
        "rainbow_sgn_method": sgn_method,
        "rainbow_signature": sig,
        "rainbow_sgn_body": "",
    }

    # 尝试从URL中解出Host头部，如果有解出，则强制指定该头部
    host = ""
    if "|Host:" in url:
        arr = url.split("|Host:")
        if len(arr) == 2:
            url = arr[0]
            host = arr[1]

    if len(host) > 0:
        headers["Host"] = host

    reqdata = {
        "pull_item": {
            "app_id": app_id,
            "group": group
        }
    }

    try:
        # 发起POST请求
        stime = time.time()
        resp = curl.request("Query", "rainbow", "POST", url, json.dumps(reqdata), headers,
                            timeout=3, is_conf_req=True, retry_num=3)
        exptime = common.diff_now_before_time(stime)
        if exptime > 0.5:
            logger.log("WARN", "cfs remote write time is too long, consume time {} s".format(exptime))

        # 检查返回异常
        resp.raise_for_status()

        if len(resp.text) == 0:
            _config_center_err("rainbow({})返回数据为空".format(url))
        result = common.decode_json(resp.text)
        if not result:
            _config_center_err("rainbow返回的数据无法进行正常的JSON解析，详情：{}".format(resp.text))

        result = dict(result)
        code = int(result.get("ret_code", -1))
        if code != 0:
            # ret_code: 707,
            # ret_msg: ErrVersionNotFound: there is not any version, please check
            # appid(REDACTED) or group(REDACTED) is exist and
            # make sure that you had release version

            # ret_code: 702
            # ret_msg: configs is not changed in this request.: version() it is lastest
            if int(code) == 707 or int(code) == 702:
                # 配置组未找到可用的数据
                return {}
            _config_center_err("{}, code={}".format(result.get("ret_msg", ""), code))

        config_node = result.get("config")
        if not isinstance(config_node, dict):
            return {}

        items = config_node.get("items")
        if not isinstance(items, list):
            return {}

        retval = {}
        for itm in items:
            key_values = itm.get("key_values", [])
            if key_values:
                # 说明是k-v类型
                if not isinstance(key_values, list):
                    continue

                for val in key_values:
                    retval[val["key"]] = val["value"]
            else:
                rows = itm.get("rows", [])
                if rows:
                    # 说明是table类型
                    rows = list(rows)
                    for idx, val in enumerate(rows):
                        if not val:
                            continue
                        retval[idx] = common.decode_json(val)

        return retval

    # except HTTPError as e:
    #     # 外部接口系统级别请求失败
    #     _configCenterErr(str(e))
    # except ConnectTimeout as e:
    #     _configCenterErr(str(e))
    except Exception as err:  # pylint: disable=broad-except
        # 外部接口系统级别请求失败
        _config_center_err(str(err))


def _config_center_err(errmsg):
    """
    远程配置中心访问异常
    :param errmsg:
    :return:
    """
    raise LogicException("[rainbow]{}".format(errmsg), EC_INNER_ERR)


def is_devcloud() -> bool:
    """
    判断是否为开发环境
    """

    if get_env_flag() == "devcloud":
        return True
    return False


def is_tke_nbroker() -> bool:
    """
    当前环境是否为nbroker的tke环境
    :return:
    """
    if os.getenv("PROJECTFLAG", ""):
        return True
    else:
        return False
