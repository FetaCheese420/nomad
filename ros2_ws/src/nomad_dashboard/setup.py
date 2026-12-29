from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'nomad_dashboard'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'web'), glob('web/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='FetaCheese420',
    maintainer_email='FetaCheese420@users.noreply.github.com',
    description='Self-made HTTP and WebSocket dashboard for NOMAD.',
    license='MIT',
    entry_points={
        'console_scripts': [
            'nomad_dashboard = nomad_dashboard.dashboard_node:main',
            'pair = nomad_dashboard.cli:pair_main',
            'devices = nomad_dashboard.cli:devices_main',
        ],
    },
)
