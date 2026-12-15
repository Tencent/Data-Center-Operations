# -*- coding: utf-8 -*-
# Generated from common/ngw_model.proto's serialized descriptor.
# Do not edit the schema or wire format by hand.
"""Generated protocol buffer code for common/ngw_model.proto."""
from google.protobuf import descriptor_pool as _descriptor_pool
from google.protobuf.internal import builder as _builder

DESCRIPTOR = _descriptor_pool.Default().AddSerializedFile(
    b'\n\x16common/ngw_model.proto\x12\tngw_model"N\n\x08ArpTable\x12\n\n\x02ip\x18\x01 \x01(\t\x12\x0b\n\x03mac\x18\x02 \x01(\t\x12\r\n\x05ivlan\x18\x03 \x01(\x05\x12\r\n\x05ovlan\x18\x04 \x01(\x05\x12\x0b\n\x03vrf\x18\x05 \x01(\t"F\n\x0bArpTableMap\x12\x10\n\x08deviceIp\x18\x01 \x01(\t\x12%\n\x08arpTable\x18\x04 \x03(\x0b2\x13.ngw_model.ArpTableB4\n!com.tencent.sdn.grpc.proto.commonB\rNgwModelProtoP\x01b\x06proto3'
)
_builder.BuildMessageAndEnumDescriptors(DESCRIPTOR, globals())
_builder.BuildTopDescriptorsAndMessages(
    DESCRIPTOR, 'iBroker.sdk.grpc.protobuf.common.ngw_model_pb2', globals()
)
