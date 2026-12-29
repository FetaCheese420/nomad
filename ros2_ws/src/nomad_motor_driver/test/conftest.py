# Copyright 2026 FetaCheese420
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
# THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

"""Install a minimal in-memory rclpy shim only when ROS 2 is absent from the environment."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import importlib.util
import sys
import time
import types


def _install_fake_ros_modules() -> None:
    if importlib.util.find_spec('rclpy') is not None:
        return

    @dataclass
    class _Vector3:
        x: float = 0.0
        y: float = 0.0
        z: float = 0.0

    @dataclass
    class _Twist:
        linear: _Vector3 = field(default_factory=_Vector3)
        angular: _Vector3 = field(default_factory=_Vector3)

    @dataclass
    class _Float32MultiArray:
        data: list[float] = field(default_factory=list)

    @dataclass
    class _KeyValue:
        key: str = ''
        value: str = ''

    class _DiagnosticStatus:
        """Minimal diagnostic_msgs/DiagnosticStatus shim."""

        OK = 0
        WARN = 1
        ERROR = 2
        STALE = 3

        def __init__(self) -> None:
            self.level = 0
            self.name = ''
            self.message = ''
            self.hardware_id = ''
            self.values: list[_KeyValue] = []

    @dataclass
    class _Header:
        stamp: object = None
        frame_id: str = ''

    class _DiagnosticArray:
        """Minimal diagnostic_msgs/DiagnosticArray shim."""

        def __init__(self) -> None:
            self.header = _Header()
            self.status: list[_DiagnosticStatus] = []

    @dataclass
    class _ParameterDescriptor:
        name: str = ''
        description: str = ''
        read_only: bool = False

    @dataclass
    class _SetParametersResult:
        successful: bool = True
        reason: str = ''

    class _ClockType(Enum):
        ROS_TIME = 1
        SYSTEM_TIME = 2
        STEADY_TIME = 3

    @dataclass(frozen=True)
    class _Time:
        nanoseconds: int

    class _Clock:
        """Minimal rclpy Clock shim."""

        def __init__(self, *, clock_type: _ClockType = _ClockType.SYSTEM_TIME) -> None:
            self._clock_type = clock_type

        @property
        def clock_type(self) -> _ClockType:
            return self._clock_type

        def now(self) -> _TimeWithMsg:
            if self._clock_type == _ClockType.STEADY_TIME:
                return _TimeWithMsg(nanoseconds=time.monotonic_ns())
            return _TimeWithMsg(nanoseconds=time.time_ns())

    @dataclass(frozen=True)
    class _TimeWithMsg:
        nanoseconds: int

        def to_msg(self) -> object:
            return self.nanoseconds

    class _ParameterType(Enum):
        NOT_SET = 0
        BOOL = 1
        INTEGER = 2
        DOUBLE = 3
        STRING = 4

        @classmethod
        def from_parameter_value(cls, value: object) -> _ParameterType:
            if isinstance(value, bool):
                return cls.BOOL
            if isinstance(value, int):
                return cls.INTEGER
            if isinstance(value, float):
                return cls.DOUBLE
            if isinstance(value, str):
                return cls.STRING
            return cls.NOT_SET

    class _Parameter:
        Type = _ParameterType

        def __init__(
            self,
            name: str,
            type_: _ParameterType | None = None,
            value: object = None,
        ) -> None:
            self.name = name
            self.type_ = type_ if type_ is not None else _ParameterType.from_parameter_value(value)
            self.value = value

    class _InvalidHandle(Exception):
        pass

    class _ExternalShutdownException(Exception):
        pass

    class _RCLError(Exception):
        pass

    class _ReliabilityPolicy(Enum):
        BEST_EFFORT = 1
        RELIABLE = 2

    class _DurabilityPolicy(Enum):
        VOLATILE = 1
        TRANSIENT_LOCAL = 2

    class _HistoryPolicy(Enum):
        KEEP_LAST = 1
        KEEP_ALL = 2

    @dataclass
    class _QoSProfile:
        depth: int = 10
        reliability: _ReliabilityPolicy = _ReliabilityPolicy.RELIABLE
        durability: _DurabilityPolicy = _DurabilityPolicy.VOLATILE
        history: _HistoryPolicy = _HistoryPolicy.KEEP_LAST

    class _FakeLogger:
        """Minimal rclpy logger shim."""

        def __init__(self) -> None:
            self.messages: list[tuple[str, str]] = []

        def info(self, msg: str) -> None:
            self.messages.append(('info', msg))

        def warning(self, msg: str) -> None:
            self.messages.append(('warning', msg))

        def error(self, msg: str) -> None:
            self.messages.append(('error', msg))

        def debug(self, msg: str) -> None:
            self.messages.append(('debug', msg))

    class _FakePublisher:
        """Minimal rclpy publisher shim."""

        def __init__(self, msg_type: object, topic: str, qos_profile: object) -> None:
            self.msg_type = msg_type
            self.topic = topic
            self.qos_profile = qos_profile
            self.published: list[object] = []

        def publish(self, msg: object) -> None:
            self.published.append(msg)

    class _FakeSubscription:
        """Minimal rclpy subscription shim."""

        def __init__(
            self,
            msg_type: object,
            topic: str,
            callback: object,
            qos_profile: object,
        ) -> None:
            self.msg_type = msg_type
            self.topic = topic
            self.callback = callback
            self.qos_profile = qos_profile

    class _FakeTimer:
        """Minimal rclpy timer shim."""

        def __init__(
            self,
            period_sec: float,
            callback: object,
            clock: _Clock | None = None,
        ) -> None:
            self.timer_period_sec = period_sec
            self.callback = callback
            self.clock = clock

    class _FakeNode:
        """Minimal rclpy Node shim."""

        def __init__(
            self,
            node_name: str,
            *,
            parameter_overrides: list[_Parameter] | None = None,
        ) -> None:
            self._name = node_name
            self._clock = _Clock(clock_type=_ClockType.ROS_TIME)
            self._logger = _FakeLogger()
            self._parameters: dict[str, _Parameter] = {}
            self._descriptors: dict[str, _ParameterDescriptor] = {}
            self._overrides: dict[str, _Parameter] = {
                p.name: p for p in (parameter_overrides or [])
            }
            self.timers: list[_FakeTimer] = []
            self.subscriptions: list[_FakeSubscription] = []
            self.services: list[tuple[object, str, object]] = []
            self.destroyed = False

        def declare_parameter(
            self,
            name: str,
            value: object = None,
            descriptor: _ParameterDescriptor | None = None,
        ) -> _Parameter:
            desc = (
                _ParameterDescriptor(
                    name=name,
                    description=descriptor.description,
                    read_only=descriptor.read_only,
                )
                if descriptor is not None
                else _ParameterDescriptor(name=name)
            )
            param = self._overrides.get(name, _Parameter(name, value=value))
            self._parameters[name] = param
            self._descriptors[name] = desc
            return param

        def get_parameter(self, name: str) -> _Parameter:
            return self._parameters[name]

        def describe_parameter(self, name: str) -> _ParameterDescriptor:
            return self._descriptors[name]

        def set_parameters(self, parameter_list: list[_Parameter]) -> list[_SetParametersResult]:
            results: list[_SetParametersResult] = []
            for param in parameter_list:
                desc = self._descriptors.get(param.name)
                if desc is not None and desc.read_only:
                    results.append(
                        _SetParametersResult(
                            successful=False,
                            reason=f'Trying to set a read-only parameter: {param.name}.',
                        )
                    )
                else:
                    self._parameters[param.name] = param
                    results.append(_SetParametersResult(successful=True))
            return results

        def get_clock(self) -> _Clock:
            return self._clock

        def get_name(self) -> str:
            return self._name

        def get_logger(self) -> _FakeLogger:
            return self._logger

        def create_publisher(
            self,
            msg_type: object,
            topic: str,
            qos_profile: object,
        ) -> _FakePublisher:
            return _FakePublisher(msg_type, topic, qos_profile)

        def create_subscription(
            self,
            msg_type: object,
            topic: str,
            callback: object,
            qos_profile: object,
        ) -> _FakeSubscription:
            subscription = _FakeSubscription(msg_type, topic, callback, qos_profile)
            self.subscriptions.append(subscription)
            return subscription

        def create_timer(
            self,
            timer_period_sec: float,
            callback: object,
            clock: _Clock | None = None,
        ) -> _FakeTimer:
            timer = _FakeTimer(timer_period_sec, callback, clock=clock)
            self.timers.append(timer)
            return timer

        def create_service(self, srv_type: object, name: str, callback: object) -> object:
            self.services.append((srv_type, name, callback))
            return callback

        def destroy_node(self) -> None:
            self.destroyed = True

    state = {'ok': False}

    def _init(args: list[str] | None = None) -> None:
        del args
        state['ok'] = True

    def _ok() -> bool:
        return state['ok']

    def _spin(node: object) -> None:
        del node

    def _shutdown() -> None:
        if not state['ok']:
            raise RuntimeError('rclpy is not initialized')
        state['ok'] = False

    def _try_shutdown() -> None:
        state['ok'] = False

    def _make_module(name: str, attrs: dict[str, object]) -> types.ModuleType:
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        sys.modules[name] = mod
        return mod

    geom_msg = _make_module('geometry_msgs.msg', {'Twist': _Twist, 'Vector3': _Vector3})
    _make_module('geometry_msgs', {'msg': geom_msg})

    std_msg = _make_module('std_msgs.msg', {'Float32MultiArray': _Float32MultiArray})
    _make_module('std_msgs', {'msg': std_msg})

    class _SetBoolRequest:
        """Minimal std_srvs/SetBool request shim."""

        def __init__(self) -> None:
            self.data = False

    class _SetBoolResponse:
        """Minimal std_srvs/SetBool response shim."""

        def __init__(self) -> None:
            self.success = False
            self.message = ''

    class _SetBool:
        """Minimal std_srvs/SetBool shim."""

        Request = _SetBoolRequest
        Response = _SetBoolResponse

    std_srvs_srv = _make_module('std_srvs.srv', {'SetBool': _SetBool})
    _make_module('std_srvs', {'srv': std_srvs_srv})

    diag_msg = _make_module(
        'diagnostic_msgs.msg',
        {
            'DiagnosticArray': _DiagnosticArray,
            'DiagnosticStatus': _DiagnosticStatus,
            'KeyValue': _KeyValue,
        },
    )
    _make_module('diagnostic_msgs', {'msg': diag_msg})

    rcl_if_msg = _make_module(
        'rcl_interfaces.msg',
        {
            'ParameterDescriptor': _ParameterDescriptor,
            'SetParametersResult': _SetParametersResult,
        },
    )
    _make_module('rcl_interfaces', {'msg': rcl_if_msg})

    clock_mod = _make_module(
        'rclpy.clock',
        {'Clock': _Clock, 'ClockType': _ClockType, 'Time': _Time},
    )
    exc_mod = _make_module('rclpy.exceptions', {'InvalidHandle': _InvalidHandle})
    exec_mod = _make_module(
        'rclpy.executors',
        {'ExternalShutdownException': _ExternalShutdownException},
    )
    node_mod = _make_module('rclpy.node', {'Node': _FakeNode})
    param_mod = _make_module('rclpy.parameter', {'Parameter': _Parameter})
    sub_mod = _make_module('rclpy.subscription', {'RCLError': _RCLError})
    qos_mod = _make_module(
        'rclpy.qos',
        {
            'QoSProfile': _QoSProfile,
            'ReliabilityPolicy': _ReliabilityPolicy,
            'DurabilityPolicy': _DurabilityPolicy,
            'HistoryPolicy': _HistoryPolicy,
        },
    )
    _make_module(
        'rclpy',
        {
            'init': _init,
            'ok': _ok,
            'spin': _spin,
            'shutdown': _shutdown,
            'try_shutdown': _try_shutdown,
            'clock': clock_mod,
            'exceptions': exc_mod,
            'executors': exec_mod,
            'node': node_mod,
            'parameter': param_mod,
            'qos': qos_mod,
            'subscription': sub_mod,
        },
    )


_install_fake_ros_modules()
