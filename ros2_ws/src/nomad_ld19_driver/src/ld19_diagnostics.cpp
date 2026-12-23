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

#include "nomad_ld19_driver/ld19_diagnostics.hpp"

#include <cmath>
#include <string>

namespace nomad_ld19_driver
{

LidarDiagnosticsLevel evaluate_lidar_diagnostics(
  const LidarDiagnosticsSnapshot & snapshot,
  int serial_timeout_ms,
  uint64_t previous_crc_errors)
{
  LidarDiagnosticsLevel result;
  if (!snapshot.serial_open) {
    result.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR;
    result.message = "serial port closed";
    return result;
  }
  if (snapshot.last_scan_age_ms >= static_cast<int64_t>(serial_timeout_ms)) {
    result.level = diagnostic_msgs::msg::DiagnosticStatus::ERROR;
    result.message = "scan timeout";
    return result;
  }

  const bool scan_hz_ok =
    std::isfinite(snapshot.scan_hz) &&
    snapshot.scan_hz >= kLidarScanHzMin &&
    snapshot.scan_hz <= kLidarScanHzMax;
  const bool crc_increased = snapshot.crc_errors > previous_crc_errors;
  const bool recovered = snapshot.reconnect_count > 0U;
  if (!scan_hz_ok || snapshot.valid_points == 0U || crc_increased || recovered) {
    result.level = diagnostic_msgs::msg::DiagnosticStatus::WARN;
    if (!scan_hz_ok) {
      result.message = "scan_hz out of range";
    } else if (snapshot.valid_points == 0U) {
      result.message = "no valid points";
    } else if (crc_increased) {
      result.message = "crc errors increased";
    } else {
      result.message = "recovered after reconnect";
    }
    return result;
  }

  result.level = diagnostic_msgs::msg::DiagnosticStatus::OK;
  result.message = "lidar streaming";
  return result;
}

}  // namespace nomad_ld19_driver
