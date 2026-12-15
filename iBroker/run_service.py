# -*- coding: utf-8 -*-

import sys
import threading

# import eventlet
#
# eventlet.monkey_patch()
# from eventlet import wsgi

# import threading

sys.path.append('.')
sys.path.append('..')
from iBroker.proxy import wsgi_proxy
from .config.config_poll import ConfigPoll

app = wsgi_proxy.app


def start(port):
    app.run(host="0.0.0.0", port=port)


def main():
    port = 8080
    # 尝试以启动时的第一个参数作为端口号
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    start(port)


t = threading.Thread(target=getattr(ConfigPoll, "start"),
                     args=(ConfigPoll(),))
t.setDaemon(False)
t.start()
