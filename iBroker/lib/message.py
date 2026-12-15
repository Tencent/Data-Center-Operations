"""
发送告警消息基类定义，具体的实现需要从外部注入
这样处理是为了让lib包下的所有逻辑保持独立性

@created 2020-5-27
"""
from . import config, logger
from .sdk import msg


def send_system_alarm(title: str, content: str):
    """
    发送系统告警消息
    :param title:
    :param content:
    :return:
    """
    # 考虑开发环境屏蔽告警
    if config.get_env_flag() == "dev" and config.get_local_config_string('DevEnvSkipSendAlarm', '0', False) == '1':
        return

    # 通过消息特性ID来发送消息
    try:
        # 考虑为标题和内容添加环境标识
        ident = "[{}:{}]".format(config.system_en_name(), config.get_env_flag())
        if not title.startswith(ident):
            title = ident + title
        if not content.startswith(ident):
            content = ident + content

        # 考虑FeatureId从配置中获取
        cinfo = config.get_config_map("MessageApiInfo")
        feature_id = int(config.get_config_string("SystemAlarmFeatureId", "0", False))
        if not feature_id:
            feature_id = int(cinfo.get("SystemAlarmFeatureId", 0))

        if feature_id > 0:
            msg.send_by_feature_id(feature_id, title, content)
        else:
            logger.log("ERR", "告警发送失败，原因：在配置中心无法找到MessageApiInfo.SystemAlarmFeatureId配置项")
    except Exception as err:  # pylint: disable=broad-except
        # 告警本身异常，以文本日志的形式输出
        logger.log("ERR", str(err))
