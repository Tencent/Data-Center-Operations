import json
import traceback

from kombu import Connection, Exchange
from iBroker.common import settings
from iBroker.logone import logger


def emit_resp_to_proxy(correlation_id, result, exc_info):
    """
    generate message via provider, exchanging in rmq exchange and forward it to actual worker.
    bind an reply event waiting for appropriate response.
    :return: Actual payload from worker
    """
    logger.debug('response for correlation_id %s' % correlation_id)
    msg = {'result': result, 'exc_info': exc_info}
    exchange = Exchange('backward', durable=True, type="direct")
    routing_key = 'out_queue_1'
    msg_headers = {}
    print(msg)
    try:
        simple_producing_msg(msg, msg_headers, exchange, routing_key, correlation_id)
    except Exception:  # pylint: disable=broad-except
        logger.debug('simple_producing_msg %s' % traceback.format_exc())
        traceback.print_exc()


def simple_producing_msg(body, header: dict, target_exchange, routing_key, correlation_id=None):
    """
    helper function for simply producing message to an exchange via new connection.
    this synchronous method is not highly effective, but easy to approach.
    :param header:
    :param body:
    :param routing_key:
    :param target_exchange:
    :param correlation_id: optional
    :return:
    """
    # Add extra properties
    amqp_uri = settings.AMQP_URI
    heartbeat = settings.AMQP_HEARTBEAT
    transport_options = settings.DEFAULT_TRANSPORT_OPTIONS
    conn = Connection(amqp_uri,
                      transport_options=transport_options,
                      heartbeat=heartbeat
                      )
    dumped_body = json.dumps(body)
    if correlation_id:
        conn.Producer().publish(dumped_body, routing_key=routing_key, content_type='application/json',
                                content_encoding='utf-8', headers=header,
                                exchange=target_exchange, correlation_id=correlation_id)
    else:
        conn.Producer().publish(dumped_body, routing_key=routing_key, content_type='application/json',
                                content_encoding='utf-8', headers=header,
                                exchange=target_exchange, correlation_id=correlation_id)
