# import sys
# import json
# json_body = {
#     "a":"aaaaaaaaaaaaaa"
# }
#
#
# def recursive_send_message(key_to_break, start_point, json_body):
#     """
#     if the message is too long, break it into shorter ones
#
#     :param topic:
#     :param key_to_break: the key needs to break
#     :param json_body: request body in json
#     :return:
#     """
#
#     json_body[key_to_break] = json_body[key_to_break][start_point:start_point + 1]
#     return json_body
#
# if sys.getsizeof(json.dumps(json_body).encode('utf-8')) > 1:
#     start_point = 0
#     while sys.getsizeof(json.dumps(json_body).encode('utf-8')) > 1:
#         json_body = recursive_send_message("a", start_point, json_body)
#         start_point += 1
#         print(json_body)
#         print(len(json.dumps(json_body)))
#         print(sys.getsizeof(json.dumps(json_body)))
#         import time
#         time.sleep(2)
