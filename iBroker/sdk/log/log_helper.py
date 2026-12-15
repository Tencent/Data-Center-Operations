import logging
import os
import sys
import time
from contextlib import contextmanager

from iBroker.lib import pathconst

from iBroker.common.settings import SYSTEM_NAME, BIZ_LOG_NAME, LOG_BASE
from iBroker.sdk import settings


def init_logger(logger_name):
    formatter = logging.Formatter('%(asctime)s - %(module)s.%(funcName)s@line:%(lineno)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(logger_name)
    logger.setLevel(level=logging.DEBUG)

    if settings.SDK_STANDALONE:
        # 若为standalone模式，log输出到控制台
        fd_handler = logging.StreamHandler(sys.stdout)
    else:
        if os.path.exists(LOG_BASE):
            fd_handler = logging.FileHandler('{}/{}.log'.format(LOG_BASE, logger_name))
        else:
            fd_handler = logging.FileHandler('{}/{}.log'.format(pathconst.VAR_DIR, logger_name))

    fd_handler.setLevel(level=logging.DEBUG)
    fd_handler.setFormatter(formatter)
    logger.addHandler(fd_handler)


def make_timing_logger(logger, precision=3, level=logging.DEBUG):
    @contextmanager
    def log_time(msg, *args):
        """ Log `msg` and `*args` with (naive wallclock) timing information
        when the context block exits.
        """
        start_time = time.time()

        try:
            yield
        finally:
            message = "{} in %0.{}fs".format(msg, precision)
            duration = time.time() - start_time
            args = args + (duration,)
            logger.log(level, message, *args)

    return log_time


init_logger(SYSTEM_NAME)
init_logger(BIZ_LOG_NAME)
