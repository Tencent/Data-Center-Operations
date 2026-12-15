# -*- coding: utf-8 -*-

import logging
from logging.handlers import TimedRotatingFileHandler

from ..lib import pathconst

logger = logging.getLogger(__name__)
logger.propagate = False
logger.setLevel(logging.DEBUG)

# stderr_stream_handler = logging.StreamHandler()
# stderr_stream_handler.setLevel(logging.DEBUG)
# stderr_stream_handler.setFormatter(LogFormatter())
# logger.addHandler(stderr_stream_handler)

logfile = pathconst.LOG_DIR + pathconst.DS + "nbroker.log"

filehandler = TimedRotatingFileHandler(filename=logfile)
filehandler.setLevel(logging.DEBUG)
filehandler.setFormatter(logging.Formatter('[%(levelname)1.1s %(asctime)s %(module)s:%(lineno)d] %(message)s',
                                           '%Y-%m-%d %H:%M:%S'))
logger.addHandler(filehandler)
