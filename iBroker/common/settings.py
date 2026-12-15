import os
import argparse

MAX_WORKERS = 1000
AMQP_URI_CONFIG_KEY = 'AMQP_URI'
AMQP_HEARTBEAT = 60

DEFAULT_TRANSPORT_OPTIONS = {
    'max_retries': 3,
    'interval_start': 2,
    'interval_step': 1,
    'interval_max': 5
}

AMQP_URI = ''
AMQP_HOST = '127.0.0.1'
AMQP_USER, AMQP_PASSWD = 'guest', 'guest'

SYSTEM_NAME = 'nBrokerCore'
BIZ_LOG_NAME = 'nBrokerBiz'
LOG_BASE = '/data/wwwlogs'
LOG_FILE = 'nbroker.log'

DB_HOST = os.environ.get('DB_HOST', '127.0.0.1')
DB_USER = os.environ.get('DB_USER', 'root')
DB_PASSWD = os.environ.get('DB_PASSWD', 'root')

TIME_FORMAT = '%Y-%m-%d %H:%M:%S'

SDK_STANDALONE = False


def load_config_from_cli():
    global DB_USER, DB_HOST, DB_PASSWD
    parser = argparse.ArgumentParser()
    parser.add_argument("id")
    parser.add_argument("--broker", help="AMQP broker URI. for example: amqp://guest:guest@127.0.0.1:5672/")
    parser.add_argument("--db_host", help="db hostname. default to 3306 port")
    parser.add_argument("--db_user", help="db username")
    parser.add_argument("--db_passwd", help="db password")
    parser.add_argument("--disable_plugins", action="store_true")
    cli_args = parser.parse_args()
    new_amqp_uri = cli_args.broker
    DB_HOST = cli_args.db_host
    DB_USER = cli_args.db_user
    DB_PASSWD = cli_args.db_passwd
    update_uri(new_amqp_uri)
    return cli_args


def update_uri(new_uri):
    global AMQP_HOST, AMQP_USER, AMQP_PASSWD
    AMQP_HOST = new_uri.split('@')[-1].split(':')[0]
    AMQP_USER, AMQP_PASSWD = new_uri.split('@')[0].split('/')[-1].split(':')
