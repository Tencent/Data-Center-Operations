# -*- coding: utf-8 -*-
# Generated from common/common.proto's serialized descriptor.
# Do not edit the schema or wire format by hand.
"""Generated protocol buffer code for common/common.proto."""
from google.protobuf import descriptor_pool as _descriptor_pool
from google.protobuf.internal import builder as _builder

DESCRIPTOR = _descriptor_pool.Default().AddSerializedFile(
    b'\n\x13common/common.proto\x12\x06common"*\n\tInputInfo\x12\x0c\n\x04type\x18\x01 \x01(\t\x12\x0f\n\x07message\x18\x02 \x01(\t"+\n\nReturnInfo\x12\x0c\n\x04code\x18\x01 \x01(\x05\x12\x0f\n\x07message\x18\x02 \x01(\t"\x0e\n\x0cEmptyRequest"U\n\x08IpPrefix\x12\x11\n\tprefixLen\x18\x01 \x01(\x05\x12\x0f\n\x07address\x18\x02 \x01(\t\x12%\n\x06family\x18\x03 \x01(\x0e2\x15.common.IpAddressType*#\n\rIpAddressType\x12\x08\n\x04IPV4\x10\x00\x12\x08\n\x04IPV6\x10\x01*;\n\tQueueType\x12\x08\n\x04NONE\x10\x00\x12\n\n\x06COMMIT\x10\x01\x12\x0c\n\x08UNCOMMIT\x10\x02\x12\n\n\x06FAILED\x10\x03*4\n\nDeviceRole\x12\r\n\tROLE_NONE\x10\x00\x12\n\n\x06ACTIVE\x10\x01\x12\x0b\n\x07STANDBY\x10\x02*B\n\x0cConfigStatus\x12\x0f\n\x0bCONFIG_NONE\x10\x00\x12\n\n\x06NORMAL\x10\x01\x12\n\n\x06SAVING\x10\x02\x12\t\n\x05SAVED\x10\x03*_\n\x19DeviceManagerResourceType\x12\x11\n\rRESOURCE_NONE\x10\x00\x12\n\n\x06DEVICE\x10\x01\x12\x10\n\x0cDEVICE_GROUP\x10\x02\x12\x11\n\rSERVICE_GROUP\x10\x032D\n\rCommonService\x123\n\nsystemInfo\x12\x11.common.InputInfo\x1a\x12.common.ReturnInfoB2\n!com.tencent.sdn.grpc.proto.commonB\x0bCommonProtoP\x01b\x06proto3'
)
_builder.BuildMessageAndEnumDescriptors(DESCRIPTOR, globals())
_builder.BuildTopDescriptorsAndMessages(
    DESCRIPTOR, 'iBroker.sdk.grpc.protobuf.common.common_pb2', globals()
)
