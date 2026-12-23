"""Decode the BILRESA scroll wheel's native double click in Zigbee mode."""

from zigpy.zcl import ClusterType
from zigpy.zcl.clusters.general import Scenes

from zhaquirks.builder import QuirkBuilder
from zhaquirks.const import (
    CLUSTER_ID, COMMAND, COMMAND_PRESS, DOUBLE_PRESS, ENDPOINT_ID, PARAMS, TRIPLE_PRESS,
)
from zhaquirks.ikea import IKEA, ScenesCluster

# E2490 sends IKEA's Scenes 0x07 command on a double click, not two On/Off
# commands. Leave its single-click and level-control clusters unchanged.
(
    QuirkBuilder(IKEA, "09BA")
    .replaces(ScenesCluster, cluster_type=ClusterType.Client, endpoint_id=1)
    .device_automation_triggers(
        {
            (DOUBLE_PRESS, "dial"): {
                ENDPOINT_ID: 1,
                CLUSTER_ID: Scenes.cluster_id,
                COMMAND: COMMAND_PRESS,
                PARAMS: {"param1": 256, "param2": 13, "param3": 0},
            },
            (TRIPLE_PRESS, "dial"): {
                ENDPOINT_ID: 1,
                CLUSTER_ID: Scenes.cluster_id,
                COMMAND: COMMAND_PRESS,
                PARAMS: {"param1": 257, "param2": 13, "param3": 0},
            },
        }
    )
    .add_to_registry()
)
