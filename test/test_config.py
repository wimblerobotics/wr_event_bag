# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""The shipped config lists the nodes' parameters with their defaults."""

import ast
from pathlib import Path
import re

import pytest
import yaml

PACKAGE = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((PACKAGE / 'config' / 'event_bag.yaml').read_text())


def _declared(source: str, pattern: str) -> dict:
    text = (PACKAGE / 'wr_event_bag' / source).read_text()
    found = {}
    for name, value in re.findall(pattern, text):
        default = ast.literal_eval(value.split(', strings')[0])
        if default != []:              # empty lists cannot be written in the YAML
            found[name] = default
    return found


@pytest.mark.parametrize('node, source, pattern', [
    ('event_snapshot', 'event_snapshot.py', r"p\('([a-z_]+)', ([^)]*?)\)\.value"),
    ('camera_stills', 'camera_stills.py',
     r"self\.declare_parameter\('([a-z_]+)', ([^)]*?)\)\.value"),
])
def test_config_matches_node_defaults(node, source, pattern):
    declared = _declared(source, pattern)
    configured = CONFIG[node]['ros__parameters']
    assert set(configured) == set(declared)
    for name, default in declared.items():
        assert type(configured[name]) is type(default), name
        assert configured[name] == default, name
