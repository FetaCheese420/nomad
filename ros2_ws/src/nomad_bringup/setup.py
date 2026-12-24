from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'nomad_bringup'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (
            os.path.join('share', package_name, 'bags', 'ld19_synth'),
            glob('bags/ld19_synth/*'),
        ),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='FetaCheese420',
    maintainer_email='FetaCheese420@users.noreply.github.com',
    description='Launch and parameter files for NOMAD bring-up.',
    license='MIT',
    entry_points={
        'console_scripts': [
            'lifecycle_probe = nomad_bringup.lifecycle_probe:main',
            'nomad_health = nomad_bringup.health_node:main',
        ],
    },
)
