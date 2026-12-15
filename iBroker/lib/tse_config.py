import requests
import json
import time
import os

class Cache:
    def __init__(self):
        self.store = {}

    def set(self, key: str, value: str, ttl: int):
        self.store[key] = {
            "value": value,
            "expire": time.time() + ttl
        }

    def get(self, key: str):
        item = self.store.get(key)
        if not item:
            return None

        if time.time() > item["expire"]:
            del self.store[key]
            return None

        return item["value"]


cache = Cache()

class TseConfig:
    @staticmethod
    def get_nacos_access_token():
        """获取 Nacos AccessToken，带缓存"""
        token = cache.get("nacos_access_token")
        if token:
            return token, None

        nacos_url = os.getenv("nacos_url", "")
        username = os.getenv("nacos_username", "")
        password = os.getenv("nacos_password", "")

        try:
            resp = requests.post(
                f"{nacos_url}/nacos/v1/auth/login",
                data={
                    "username": username,
                    "password": password
                },
                headers={
                    "Content-Type": "application/x-www-form-urlencoded"
                }
            )

            if resp.status_code != 200:
                return None, f"login failed, status: {resp.status_code}, body: {resp.text}"

            data = resp.json()
            token = data.get("accessToken")
            ttl = data.get("tokenTtl", 1800)

            if not token:
                return None, f"login failed: {data}"

            cache.set("nacos_access_token", token, ttl)
            return token, None

        except Exception as e:
            return None, str(e)

    @staticmethod
    def get_nacos_configs_by_groups(group):
        """
        根据分组从 Nacos 获取配置，返回格式与 get_configs_by_groups 一致: (dict, error)
        """
        # 1. 获取 token
        token, err = TseConfig.get_nacos_access_token()

        if err is not None:
            return None, err

        nacos_url = os.getenv("nacos_url", "")
        env = os.getenv("GODEPLOYFLAG", "")

        # 2. 请求配置
        config_url = f"{nacos_url}/nacos/v3/client/cs/config?dataId={env}&groupName={group}"
        print(config_url)
        try:
            resp = requests.get(
                config_url,
                headers={
                    "Authorization": f"Bearer {token}"
                },
                timeout=30
            )

            if resp.status_code != 200:
                return None, f"get config failed, status: {resp.status_code}, body: {resp.text}"

            resp_data = resp.json()

            # 3. 解析外层，取 data.content
            data = resp_data.get("data")
            if not data:
                return None, f"no data field in response: {resp_data}"

            content_str = data.get("content", "")
            if not content_str:
                return None, "empty content"

            # 4. 解析 content JSON 为 dict
            config_data = json.loads(content_str)
            if not isinstance(config_data, dict):
                return None, f"content is not a dict: {content_str}"

            return config_data, None

        except Exception as e:
            return None, str(e)

    @staticmethod
    def get_nacos_configs():
        """
        从 Nacos 获取合并配置，逻辑与 get_tse_configs 一致
        """
        nacos_group = "nbroker"

        config_noblib_data, config_noblib_data_err = TseConfig.get_nacos_configs_by_groups("noblib")
        if config_noblib_data_err is not None:
            return None, config_noblib_data_err

        config_data, config_data_err = TseConfig.get_nacos_configs_by_groups(nacos_group)
        if config_data_err is not None:
            return None, config_data_err

        # 合并：config_data 优先，noblib 补充
        merged_map = {}

        for key, value in config_data.items():
            merged_map[key] = value
        for key, value in config_noblib_data.items():
            if key in merged_map:
                continue
            merged_map[key] = value

        config_string_map = TseConfig.convert_to_string_map(merged_map)
        return config_string_map, None

    @staticmethod
    def get_configs_by_groups(group):
        config_data = {}
        # tse_url = os.environ.get('TES_URL', 'Test')
        tse_url = os.environ.get('TES_URL', 'TEST')
        tse_config_file = os.environ.get('TSE_CONFIG_FILE', 'test')
        tse_namespace = "default"

        # tse_config_file = str(os.environ.get('PythonDeployFlag', 'test'))
        # tse_config_file = "test"
        url = tse_url + f"by-group?namespace={tse_namespace}&group={group}&offset=&limit=100"
        response = requests.get(url, timeout=30)
        if response.status_code != 200:
            return None, response.text

        response_data = response.json()
        config_files = response_data.get("configFiles", [])
        configFileRight = []
        for config_file in config_files:
            if tse_config_file in config_file["name"]:
                configFileRight.append(config_file["content"])

        for config_str in configFileRight:
            data = json.loads(config_str)
            if isinstance(data, dict):
                config_data.update(data)

        return config_data, None

    @staticmethod
    def get_tse_configs():
        tse_group = "nbroker"
        config_noblib_data, config_noblib_data_err = TseConfig.get_configs_by_groups("noblib")
        if config_noblib_data_err is not None:
            return None, config_noblib_data_err

        config_data, config_data_err = TseConfig.get_configs_by_groups(tse_group)
        if config_data_err is not None:
            return None, config_data_err

        # 用于存储合并结果
        merged_map = {}

        for key, value in config_data.items():
            merged_map[key] = value
        for key, value in config_noblib_data.items():
            if key in merged_map:
                continue
            merged_map[key] = value

        config_string_map = TseConfig.convert_to_string_map(merged_map)
        return config_string_map, None

    @staticmethod
    def convert_to_string_map(config_map):
        config_string_map = {}
        for key, value in config_map.items():
            config_string_map[key] = str(value)
        return config_string_map

    @staticmethod
    def get_cloud_info():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return None, error

        cloud_info = json.loads(config_data["cloud_info"])
        return cloud_info, None

    @staticmethod
    def get_cloud_index():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return None, error

        cloud_index = json.loads(config_data["cloud_index"])
        return cloud_index, None

    @staticmethod
    def get_cls_config():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return None

        cls_config = json.loads(config_data["cls_config"])
        return cls_config

    @staticmethod
    def get_env_config():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return "test"
        env_str = config_data.get("env")
        if env_str is None:
            return "test"
        env_json = json.loads(env_str)
        env = env_json.get("env", "test")
        return env

    @staticmethod
    def get_max_request_size():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return error
        max_request_size = int(config_data["max_request_size"]) * 1024 * 1024
        return max_request_size

    @staticmethod
    def get_corp_id_list():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return error
        corp_id = config_data["corp_id_list"]
        corp_id_list = corp_id.split(";") if corp_id else []
        return corp_id_list

    @staticmethod
    def get_invoke_timeout():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return error
        invoke_timeout = int(config_data["invoke_timeout"])
        return invoke_timeout

    @staticmethod
    def get_invoke_endpoint():
        config_data, error = TseConfig.get_tse_configs()
        if error is not None:
            return error
        invoke_endpoint = str(config_data["invoke_endpoint"])
        return invoke_endpoint


if __name__ == '__main__':
    config_data, error = TseConfig.get_tse_configs()
    if error is None:
        print(json.loads(config_data["cloud_index"]))
    # data = TseConfig.get_cloud_info()
    # print(data)
    # data = TseConfig.get_cls_config()
    # print(data)
    # data = TseConfig.get_env_config()
    # print(data)
    # data = TseConfig.get_max_request_size()
    # print(data)
    # data = TseConfig.get_corp_id_list()
    # print(data)
    # data = TseConfig.get_invoke_timeout()
    # print(type(data))
    # print(data)
    # data = TseConfig.get_invoke_endpoint()
    # print(type(data))
    # print(data)
