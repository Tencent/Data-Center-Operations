# -*- coding: utf-8 -*-
import json  # pylint: disable=unused-import

from ..sdk.task.context import get_context


class ProbeMonitor(object):
    def __init__(self):
        self.ctx = get_context()

    def return_test_info(self):
        return {"code": 0, "exc_info": "service is ok!"}
