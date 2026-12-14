from setuptools import find_packages, setup

package_name = "nomad_motor_driver"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="FetaCheese420",
    maintainer_email="FetaCheese420@users.noreply.github.com",
    description="Skid-steer mixer and MDD3A PWM for NOMAD.",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "nomad_motor_driver = nomad_motor_driver.motor_node:main",
        ],
    },
)
