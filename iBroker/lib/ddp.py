"""
数据定义协议相关处理逻辑

@created 2020-3-17
"""

import re
from . import exception, common

DATA_TYPE_LIST = ['string', 'int', 'float', 'list', 'json', 'any']
REQUIRE_SET_LIST = ['require', 'optional']


def parser(doc: str, is_in_data: bool = True) -> list:
    """
    解析DDP数据定义协议

    # struct in_data {
    #     require string SystemKey;   //系统KEY
    #     require string DevId;       //设备ID
    #     require json LinkInfo;      //连接信息 (即连接交换机的所有信息)  ##[{"devid":"222","port":"T1/2"}, ...]##
    #     optional string Host;       //主机
    #     optional int Port;          //端口
    #     optional float Lasting;     //持续时间
    # }
    :return:
    """
    retlist = list()
    if common.empty(doc):
        return retlist

    datalist = _fetch_ddp_proto(doc, is_in_data)
    if len(datalist) == 0:
        return retlist

    # 处理将出现换行的注释，收敛到同一行上
    tmp_datalist = []
    pointer = -1  # 注释附加的目标点，使用前先加1
    idx = 0
    datalist_len = len(datalist)
    while idx < datalist_len:
        line = str(datalist[idx]).strip()
        if line.startswith("//"):
            # 说明此行是属注释
            tmp_datalist[pointer] = tmp_datalist[pointer] + " " + line[2:]
        else:
            # 说明此行是正常的数据定义行
            pointer = pointer + 1
            tmp_datalist.append(line)
        idx = idx + 1

    datalist = tmp_datalist

    for line in datalist:
        line = str(line)
        arr = line.split(";", 1)
        if len(arr) != 2:
            raise exception.LogicException("[DDP] definition error: {}".format(line), exception.EC_INNER_ERR)
        arr = [x.strip() for x in arr]

        # 数据定义部分
        def_node = _fetch_datadef_part(arr[0], line)

        # 注释部分
        memo_part = _fetch_memo_part(arr[1])

        # 检查memoPart中DataSample字段的数据是否为合法的JSON
        data_sample = memo_part.get("DataSample", "")
        if len(data_sample) > 0:
            if not common.is_json(data_sample):
                # 不是合法的JSON
                raise exception.LogicException(
                    "[DDP] definition error: {}, data sample information"
                    " must be valid JSON data".format(line),
                    exception.EC_INNER_ERR)

        def_node.update(memo_part)
        retlist.append(def_node)

    return retlist


def _fetch_memo_part(memo: str) -> map:
    """
    分离数据注释部分
    :param memo:
    :return:
    """
    name_part = ''
    memo_part = ''
    sample_part = ''
    memo = memo.lstrip("//")
    name_and_memo = memo
    if memo.endswith("##"):
        arr = memo.split("##", 1)
        arr = [x.strip() for x in arr]

        # 示例信息
        arr[1] = arr[1].strip("##")
        if len(arr[1]) > 0:
            sample_part = arr[1]

        if len(arr[0]) > 0:
            name_and_memo = arr[0]

    name_and_memo = name_and_memo.strip()
    if len(name_and_memo) > 0:
        # nameAndMemo 包括的信息格式为 Name (Memo)
        obj = re.match(r'(.*?)\((.*?)\)', name_and_memo, re.S)
        if obj is not None:
            name_part = obj.group(1).strip()
            memo_part = obj.group(2).strip()
        else:
            # nameAndMemo 包括的信息格式为 Name
            name_part = name_and_memo
            memo_part = ''

    return {"Name": name_part, "Memo": memo_part, "DataSample": sample_part}


def _fetch_datadef_part(datadef: str, line: str) -> map:
    """
    分离数据定义部分
    :param line:
    :return:
    """
    def_arr = datadef.split(" ", 3)
    is_require = 0
    ftype = ''
    field = ''
    validator = ''
    validator_param = ''
    if len(def_arr) < 3 or len(def_arr) > 4:
        raise exception.LogicException(
            "[DDP]definition error, data definition part must be 3 or 4 parts: {}".format(line),
            exception.EC_INNER_ERR)

    # 第1段 require / optional
    if def_arr[0] in REQUIRE_SET_LIST:
        req = def_arr[0]
        if req == "require":
            is_require = 1
        else:
            is_require = 0
    else:
        raise exception.LogicException(
            "[DDP] definition error, the first part must be require / optional: {}".format(line),
            exception.EC_INNER_ERR)

    # 第2段 string / int / float / json
    if def_arr[1] in DATA_TYPE_LIST:
        ftype = def_arr[1]
    else:
        raise exception.LogicException(
            "[DDP] definition error, the second part must be {} : {}".format(" / ".join(DATA_TYPE_LIST), line),
            exception.EC_INNER_ERR)

    # 第3段, 字段名称
    if len(def_arr[2]) == 0:
        raise exception.LogicException("[DDP] definition error, the third part is not allowed empty: {}".format(line),
                                       exception.EC_INNER_ERR)
    field = def_arr[2]

    # 第4段, 数据合法性校验, 比如 [range:0,1,2,3], 中括号[]内的冒号 : 前为校验器逻辑， 后为传给校验器的参数
    if len(def_arr) == 4:
        arr = def_arr[3].strip('[]').strip().split(':', 1)
        if len(arr) > 0:
            arr = [x.strip() for x in arr if len(x.strip()) > 0]
            if len(arr) > 0:
                validator = arr[0]
            if len(arr) > 1:
                validator_param = arr[1]

    return {"Field": field, "Type": ftype, "NotEmpty": is_require,
            "Validator": {"Handler": validator, "Param": validator_param}}


def _fetch_ddp_proto(doc: str, is_in_data: bool = True) -> list:
    """
    将DDP协议分离出来
    :param doc: 原始的doc函数DOC说明
    :param is_in_data: 解析类型是否为入参, 默认为 True
    :return:
    """
    data_flag = "struct in_data {"
    if not is_in_data:
        data_flag = "struct out_data {"

    datalist = list()
    arr = doc.split("\n")
    started = False  # 是否已经进入ddp协议体
    for line in arr:
        line = line.strip()
        if len(line) > 0:
            # 清理两个单词之间的空格间隙, 多个空格统一替换为一个空格
            line = re.sub(r'\s+', " ", line)
            if not started:
                # 尚未进入协议体
                if line == data_flag:
                    # 正式进入协议体
                    started = True
                continue

            # 判断是否结果
            if line == "}":
                # 协议体遍历结束
                break

            datalist.append(line)
    return datalist
