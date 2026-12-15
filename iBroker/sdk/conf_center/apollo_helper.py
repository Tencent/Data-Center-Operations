from iBroker.lib.config import get_config_string


def get_value(key, ns='application') -> str:
    return get_config_string(key)


if __name__ == '__main__':
    res = get_value('nbroker.protocol.NextStepChoice')
    print(res)
