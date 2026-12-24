# Copyright (C) 2009 The Android Open Source Project
# Copyright (C) 2019 The Mokee Open Source Project
# Copyright (C) 2019 The LineageOS Open Source Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""AETHER OTA guard.

DN2101 A.20 partition inventory and AVB/update semantics are not yet verified.
Do not emit an OTA that unconditionally overwrites DTBO or vbmeta partitions.
OTA generation intentionally fails closed until the device-specific update
contract and recovery path are backed by real device evidence.
"""


def FullOTA_InstallBegin(info):
    info.script.AppendExtra('ifelse(is_mounted("/apex"), unmount("/apex"));')


def FullOTA_InstallEnd(info):
    OTA_InstallEnd(info, False)


def IncrementalOTA_InstallEnd(info):
    OTA_InstallEnd(info, True)


def OTA_InstallEnd(info, incremental):
    del info, incremental
    raise RuntimeError(
        "AETHER OTA disabled: DN2101 A.20 partition inventory, AVB chain, "
        "and update/recovery semantics have not been validated. "
        "Do not flash DTBO/vbmeta images through an unverified OTA."
    )
