"""
规则引擎相关逻辑封装

@created 2021/6/17
"""
from . import flow


def rule_match(rule: str, datalist: list) -> dict:
    """
    基于aviator实现的规则引擎，调用示例
    ruleengine.rule_match("x > y", [
        {"x": 1, "y": 2},
        {"x": 2, "y": 1}
    ])
    结果返回
    {
        'data': [
            {'x': 1.0, 'y': 2.0, 'rule_result': False}, //对应的传入数据，
                                                //rule_result代表对应数据的匹配结构，True表示匹配，False表示不匹配
            {'x': 2.0, 'y': 1.0, 'rule_result': True}
        ],
        'fail_count': 0,  //执行失败数
        'reason': ''  //执行失败原因
    }

    :param rule: 规则模板
    :param datalist: datalist为list数据类型，list中的每一项为dict数据，key对应模块模板的变量，
                list中的每一项都是一次完整的匹配，即一次调用可以完成多次规则匹配
    :return:
    """
    uri = "/aviator/dmn/rulematch"
    reqdata = {
        "data": datalist,
        "rule": rule,
    }
    return flow.request("rulematch", "POST", uri, reqdata)
