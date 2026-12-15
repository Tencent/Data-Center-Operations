import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor

import eventlet  # pylint: disable=unused-import
from flask import Flask
from flask import jsonify
from flask import request
from flask_cors import CORS

from iBroker.lib import context  # pylint: disable=unused-import
from iBroker.lib import exception
from iBroker.lib.sdk import ingressudp  # pylint: disable=unused-import
from iBroker.logone import logger
from iBroker.sdk.task.context_data import _CONTEXT_  # pylint: disable=unused-import
from iBroker.worker import run_task_woker
from ..config.config_poll import ConfigPoll
from ..worker.container import pool  # pylint: disable=unused-import

# 首先进行一次基础SDK当前版本号的上报
# ingressudp.upload_sdk_version("ibroker")


t = threading.Thread(target=getattr(ConfigPoll, "start"),
                     args=(ConfigPoll(),))
t.setDaemon(False)
t.start()

app = Flask(__name__)
CORS(app, supports_credentials=True)
V1_API = '/api/v1'
V2_API = '/nBroker/api/v1'


@app.route('%s/proxy' % V1_API, methods=['POST', 'GET'])
@app.route('%s/proxy' % V2_API, methods=['POST', 'GET'])
def get_proxy():
    """
    获取某个proxy节点下绑定的proxy的信息
    :return:
    """
    logger.info(request.json)
    return jsonify(request.json)


@app.route('%s/callback' % V1_API, methods=['POST'])
@app.route('%s/callback' % V2_API, methods=['POST', 'GET'])
def callback():
    """
    所有外部系统回调的通用入口,直接唤起worker特殊的callback方法
    :return:

    """
    logger.info('callback :%s' % request.json)
    return run_task()


@app.route('%s/task' % V1_API, methods=['POST'])
@app.route('%s/task' % V2_API, methods=['POST', 'GET'])
def create_task():
    """
    向worker分发任务
    :return:
    """
    logger.info('create_task :%s' % request.json)
    return run_task()


@app.route('%s/run' % V1_API, methods=['POST'])
@app.route('%s/run' % V2_API, methods=['POST'])
def run_task():
    """
    向worker分发任务
    :return:
    """
    correlation_id = str(uuid.uuid4())
    try:
        # 获取JSON格式的请求数据
        if not request.data:
            # 请求数据为空，直接返回
            retval = build_result(exception.EC_DATA_LOST, "request data is empty!")
            return jsonify(retval)
        try:
            reqdata = request.json
        except Exception as exc:  # pylint: disable=broad-except
            # 当无法成功转换为JSON数据时
            retval = build_result(exception.EC_JSON_INVALID, str(exc))
            return jsonify(retval)

        if not reqdata:
            # 请求数据为空，直接返回
            retval = build_result(exception.EC_DATA_LOST, "request json data is invalid")
            return jsonify(retval)

        ctx = reqdata.get('context', {})
        ctx['correlation_id'] = correlation_id
        with ThreadPoolExecutor(max_workers=2) as pool:  # 新增测试线程池
            gt_info = pool.submit(run_task_woker, reqdata, request.headers)
            retval = gt_info.result()

        # with eventlet.Timeout(3600, False):  # 设置超时时间为3600秒
        #     gt_info = eventlet.spawn(run_task_woker, reqdata, request.headers)
        #     coroutine_id = id(gt_info)  # 获取启动协程的id
        #     retval = gt_info.wait()
        # if coroutine_id in _CONTEXT_:
        #     del _CONTEXT_[coroutine_id]
        # context.remove_context_according_id(coroutine_id)
        # gt_info = pool.submit(run_task_woker, reqdata, request.headers)
        # retval = gt_info.result()
        # gt_info.cancel()
    except exception.LogicException as err:
        # 返回数据格式
        retval = {
            "code": err.get_code(),
            "exc_info": err.get_message(),
            "result": None,
            "call_stack": traceback.format_exc(),
            "req_id": correlation_id,
            'system_name': 'proxy',
        }
        logger.exception("[{}]{}".format(err.get_code(), err.get_message()))
    except Exception as exc:  # pylint: disable=broad-except
        # 返回数据格式
        retval = {
            "code": 500,
            "exc_info": str(exc),
            "result": None,
            "call_stack": traceback.format_exc(),
            "req_id": correlation_id,
            'system_name': 'proxy',
        }
        logger.exception("[500]" + str(exc))
    # logger.info(retval)

    return jsonify(retval)


def build_result(code: int, exc_info: str, result=None, call_stack: str = "", req_id: str = "",
                 system_name: str = "proxy") -> dict:
    """
    构建建返回结果
    :param code:
    :param exc_info:
    :param result:
    :param call_stack:
    :param req_id:
    :param system_name:
    :return:
    """
    return {
        "code": code,
        "exc_info": exc_info,
        "result": result,
        "call_stack": call_stack,
        "req_id": req_id,
        'system_name': system_name,
    }


@app.route('/healthcheck', methods=['GET'])
def health_checker():
    """
    健康检查专用
    :return:
    """
    # 返回数据格式
    retval = {
        "code": 0,
        "exc_info": ""
    }
    return jsonify(retval)


@app.route('/healthcheck/coroutine', methods=['GET'])
def coroutine_checker():
    """
    协程创建检查专用
    :return:
    """
    reqdata = {
        'args': {},
        'context':
            {
                'method_name': 'return_test_info',
                'service_name': 'ProbeMonitor',
            },
    }
    # url = "http://ibroker-corebiz:8080/nBroker/api/v1/task"

    # resp = curl.post(title="{}-{}".format("ibroker_service", "healthcheck/coroutine"),
    #                  system_name="ibroker_service", url=url, postdata=json.dumps(reqdata))
    retval = reqdata

    return jsonify(retval)


@app.route('/api/index/HealthProbe', methods=['GET', 'POST'])
def health_probe():
    retval = {
        "ConfigCenter": "",
        "FlowableQuery": "",
        "FlowableStartProcess": "",
        "MySql": "",
        "Nbroker": "",
        "Ndb": "",
        "Ticket": "",
        "Tnm": ""
    }
    return jsonify(retval)


# @app.route('/', methods=['GET'])
# def docs_qq():
#     correlation_id = str(uuid.uuid4())
#     try:
#         code = request.args.get('code')
#         if not code:
#             retval = {"code": 0, "exc_info": ""}
#         else:
#             ctx = {'service_name': 'DocsQQ', 'method_name': 'get_access_token'}
#             reqdata = {'context': ctx, 'args': {'code': code}}
#             ctx['correlation_id'] = correlation_id
#             gt_info = pool.submit(run_task_woker, reqdata, request.headers)
#             retval = gt_info.result()
#     except exception.LogicException as err:
#         # 返回数据格式
#         retval = {
#             "code": err.get_code(),
#             "exc_info": err.get_message(),
#             "result": None,
#             "call_stack": traceback.format_exc(),
#             "req_id": correlation_id,
#             'system_name': 'proxy',
#         }
#         logger.exception("[{}]{}".format(err.get_code(), err.get_message()))
#         zhiyan.send_msg_zy_monitor(traceback.format_exc(), None)
#     except Exception as exc:  # pylint: disable=broad-except
#         # 返回数据格式
#         retval = {
#             "code": 500,
#             "exc_info": str(exc),
#             "result": None,
#             "call_stack": traceback.format_exc(),
#             "req_id": correlation_id,
#             'system_name': 'proxy',
#         }
#         logger.exception("[500]" + str(exc))
#         zhiyan.send_msg_zy_monitor(traceback.format_exc(), None)
#     return jsonify(retval)


if __name__ == '__main__':
    pass
