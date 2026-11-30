# Copyright 2026 Wimble Robotics
# SPDX-License-Identifier: Apache-2.0
"""Install the wr_event_bag package."""

from glob import glob

from setuptools import find_packages, setup

PACKAGE = 'wr_event_bag'

setup(
    name=PACKAGE,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', [f'resource/{PACKAGE}']),
        (f'share/{PACKAGE}', ['package.xml']),
        (f'share/{PACKAGE}/config', glob('config/*.yaml')),
        (f'share/{PACKAGE}/launch', glob('launch/*.py')),
        (f'share/{PACKAGE}/examples', glob('examples/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Mike Wimble',
    maintainer_email='mike@wimblerobotics.org',
    description='A rosbag2 snapshot ring buffer written around interesting events.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'event_snapshot = wr_event_bag.event_snapshot:main',
            'camera_stills = wr_event_bag.camera_stills:main',
        ],
    },
)
