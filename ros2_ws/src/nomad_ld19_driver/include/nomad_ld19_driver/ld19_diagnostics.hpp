// Copyright 2026 FetaCheese420
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
// THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
// THE SOFTWARE.

#ifndef NOMAD_LD19_DRIVER__LD19_DIAGNOSTICS_HPP_
#define NOMAD_LD19_DRIVER__LD19_DIAGNOSTICS_HPP_

#include <cstdint>
#include <string>

#include "diagnostic_msgs/msg/diagnostic_status.hpp"

namespace nomad_ld19_driver
{

constexpr double kLidarScanHzMin = 8.0;
constexpr double kLidarScanHzMax = 12.0;
constexpr char kLidarDiagnosticName[] = "nomad_ld19_driver: lidar";
constexpr char kLidarHardwareId[] = "nomad/ld19";

struct LidarDiagnosticsSnapshot
{
  bool serial_open = false;
  double scan_hz = 0.0;
  int scan_bins = 450;
  uint64_t valid_points = 0U;
  int64_t last_scan_age_ms = 0;
  uint64_t valid_packets = 0U;
  uint64_t crc_errors = 0U;
  uint64_t resync_bytes = 0U;
  uint64_t reconnect_count = 0U;
  uint64_t timeout_count = 0U;
};

struct LidarDiagnosticsLevel
{
  uint8_t level = diagnostic_msgs::msg::DiagnosticStatus::OK;
  std::string message;
};

// previous_crc_errors is the crc_errors value from the last 1 Hz publish.
// The first interval compares against 0.
// reconnect_count is historical telemetry and does not affect the level.
LidarDiagnosticsLevel evaluate_lidar_diagnostics(
  const LidarDiagnosticsSnapshot & snapshot,
  int serial_timeout_ms,
  uint64_t previous_crc_errors);

}  // namespace nomad_ld19_driver

#endif  // NOMAD_LD19_DRIVER__LD19_DIAGNOSTICS_HPP_
