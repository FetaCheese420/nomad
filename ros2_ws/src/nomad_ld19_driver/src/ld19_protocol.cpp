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

#include "nomad_ld19_driver/ld19_protocol.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace nomad_ld19_driver
{

namespace
{

// CRC-8 lookup table from the LD19 Development Manual V2.3 (poly 0x4D, init 0x00).
constexpr std::array<uint8_t, 256> kCrcTable = {
  0x00U, 0x4DU, 0x9AU, 0xD7U, 0x79U, 0x34U, 0xE3U, 0xAEU,
  0xF2U, 0xBFU, 0x68U, 0x25U, 0x8BU, 0xC6U, 0x11U, 0x5CU,
  0xA9U, 0xE4U, 0x33U, 0x7EU, 0xD0U, 0x9DU, 0x4AU, 0x07U,
  0x5BU, 0x16U, 0xC1U, 0x8CU, 0x22U, 0x6FU, 0xB8U, 0xF5U,
  0x1FU, 0x52U, 0x85U, 0xC8U, 0x66U, 0x2BU, 0xFCU, 0xB1U,
  0xEDU, 0xA0U, 0x77U, 0x3AU, 0x94U, 0xD9U, 0x0EU, 0x43U,
  0xB6U, 0xFBU, 0x2CU, 0x61U, 0xCFU, 0x82U, 0x55U, 0x18U,
  0x44U, 0x09U, 0xDEU, 0x93U, 0x3DU, 0x70U, 0xA7U, 0xEAU,
  0x3EU, 0x73U, 0xA4U, 0xE9U, 0x47U, 0x0AU, 0xDDU, 0x90U,
  0xCCU, 0x81U, 0x56U, 0x1BU, 0xB5U, 0xF8U, 0x2FU, 0x62U,
  0x97U, 0xDAU, 0x0DU, 0x40U, 0xEEU, 0xA3U, 0x74U, 0x39U,
  0x65U, 0x28U, 0xFFU, 0xB2U, 0x1CU, 0x51U, 0x86U, 0xCBU,
  0x21U, 0x6CU, 0xBBU, 0xF6U, 0x58U, 0x15U, 0xC2U, 0x8FU,
  0xD3U, 0x9EU, 0x49U, 0x04U, 0xAAU, 0xE7U, 0x30U, 0x7DU,
  0x88U, 0xC5U, 0x12U, 0x5FU, 0xF1U, 0xBCU, 0x6BU, 0x26U,
  0x7AU, 0x37U, 0xE0U, 0xADU, 0x03U, 0x4EU, 0x99U, 0xD4U,
  0x7CU, 0x31U, 0xE6U, 0xABU, 0x05U, 0x48U, 0x9FU, 0xD2U,
  0x8EU, 0xC3U, 0x14U, 0x59U, 0xF7U, 0xBAU, 0x6DU, 0x20U,
  0xD5U, 0x98U, 0x4FU, 0x02U, 0xACU, 0xE1U, 0x36U, 0x7BU,
  0x27U, 0x6AU, 0xBDU, 0xF0U, 0x5EU, 0x13U, 0xC4U, 0x89U,
  0x63U, 0x2EU, 0xF9U, 0xB4U, 0x1AU, 0x57U, 0x80U, 0xCDU,
  0x91U, 0xDCU, 0x0BU, 0x46U, 0xE8U, 0xA5U, 0x72U, 0x3FU,
  0xCAU, 0x87U, 0x50U, 0x1DU, 0xB3U, 0xFEU, 0x29U, 0x64U,
  0x38U, 0x75U, 0xA2U, 0xEFU, 0x41U, 0x0CU, 0xDBU, 0x96U,
  0x42U, 0x0FU, 0xD8U, 0x95U, 0x3BU, 0x76U, 0xA1U, 0xECU,
  0xB0U, 0xFDU, 0x2AU, 0x67U, 0xC9U, 0x84U, 0x53U, 0x1EU,
  0xEBU, 0xA6U, 0x71U, 0x3CU, 0x92U, 0xDFU, 0x08U, 0x45U,
  0x19U, 0x54U, 0x83U, 0xCEU, 0x60U, 0x2DU, 0xFAU, 0xB7U,
  0x5DU, 0x10U, 0xC7U, 0x8AU, 0x24U, 0x69U, 0xBEU, 0xF3U,
  0xAFU, 0xE2U, 0x35U, 0x78U, 0xD6U, 0x9BU, 0x4CU, 0x01U,
  0xF4U, 0xB9U, 0x6EU, 0x23U, 0x8DU, 0xC0U, 0x17U, 0x5AU,
  0x06U, 0x4BU, 0x9CU, 0xD1U, 0x7FU, 0x32U, 0xE5U, 0xA8U,
};

constexpr std::size_t kMaxParserBufferBytes = 4096U;
constexpr double kDefaultSpeedDegPerSec = 3600.0;

uint16_t read_u16_le(const uint8_t * ptr)
{
  return static_cast<uint16_t>(
    static_cast<uint16_t>(ptr[0]) |
    (static_cast<uint16_t>(ptr[1]) << 8U));
}

double normalize_deg_0_360(double angle_deg)
{
  double norm = std::fmod(angle_deg, 360.0);
  if (norm < 0.0) {
    norm += 360.0;
  }
  if (norm >= 360.0) {
    norm = 0.0;
  }
  return norm;
}

}  // namespace

bool ScanConfig::validate(std::string * error) const
{
  if (scan_bins < kMinScanBins || scan_bins > kMaxScanBins) {
    if (error != nullptr) {
      *error = "scan_bins must be in [" + std::to_string(kMinScanBins) + ", " +
        std::to_string(kMaxScanBins) + "]";
    }
    return false;
  }
  if (!std::isfinite(range_min) || !std::isfinite(range_max) ||
    range_min <= 0.0f || range_min >= range_max)
  {
    if (error != nullptr) {
      *error = "range_min must be positive and strictly less than range_max";
    }
    return false;
  }
  if (enable_angle_crop) {
    if (!std::isfinite(angle_crop_min_deg) || !std::isfinite(angle_crop_max_deg) ||
      angle_crop_min_deg < 0.0 || angle_crop_min_deg > 360.0 ||
      angle_crop_max_deg < 0.0 || angle_crop_max_deg > 360.0)
    {
      if (error != nullptr) {
        *error = "angle_crop_min_deg and angle_crop_max_deg must be in [0, 360]";
      }
      return false;
    }
  }
  return true;
}

uint8_t compute_crc8(const uint8_t * data, std::size_t length)
{
  uint8_t crc = 0U;
  for (std::size_t i = 0U; i < length; ++i) {
    crc = kCrcTable[(crc ^ data[i]) & 0xFFU];
  }
  return crc;
}

bool decode_packet(const uint8_t * frame, std::size_t length, Ld19Packet * out)
{
  if (frame == nullptr || out == nullptr || length != kPacketSize) {
    return false;
  }
  if (frame[0] != kHeaderByte || frame[1] != kVerLenByte) {
    return false;
  }
  if (compute_crc8(frame, kPacketSize - 1U) != frame[kPacketSize - 1U]) {
    return false;
  }

  const uint16_t start_cdeg = read_u16_le(frame + 4U);
  const uint16_t end_cdeg = read_u16_le(frame + 42U);
  if (start_cdeg >= 36000U || end_cdeg >= 36000U) {
    return false;
  }

  double diff_deg = static_cast<double>(end_cdeg) * 0.01 -
    static_cast<double>(start_cdeg) * 0.01;
  if (diff_deg < 0.0) {
    diff_deg += 360.0;
  }
  if (diff_deg > kMaxPacketAngleSpanDeg) {
    return false;
  }

  out->speed_deg_per_sec = read_u16_le(frame + 2U);
  out->start_angle_cdeg = start_cdeg;
  for (std::size_t i = 0U; i < kPointsPerPacket; ++i) {
    const std::size_t offset = 6U + (i * 3U);
    out->points[i].distance_mm = read_u16_le(frame + offset);
    out->points[i].intensity = frame[offset + 2U];
  }
  out->end_angle_cdeg = end_cdeg;
  out->timestamp_ms = read_u16_le(frame + 44U);
  return true;
}

double ld19_deg_to_ros_rad(double angle_deg, bool counterclockwise)
{
  const double norm_deg = normalize_deg_0_360(angle_deg);
  const double raw_rad = norm_deg * (kPi / 180.0);
  double rad = counterclockwise ? -raw_rad : raw_rad;
  while (rad >= kPi) {
    rad -= kTwoPi;
  }
  while (rad < -kPi) {
    rad += kTwoPi;
  }
  if (rad >= kPi) {
    rad = -kPi;
  }
  return rad;
}

float laser_scan_time_increment(float scan_time, int scan_bins)
{
  if (scan_bins <= 1 || !std::isfinite(scan_time) || scan_time <= 0.0f) {
    return 0.0f;
  }
  return scan_time / static_cast<float>(scan_bins - 1);
}

double first_ray_stamp_seconds(double now_seconds, double scan_time_seconds)
{
  if (!std::isfinite(now_seconds) || now_seconds < 0.0) {
    return 0.0;
  }
  if (!std::isfinite(scan_time_seconds) || scan_time_seconds <= 0.0) {
    return now_seconds;
  }
  const double stamp = now_seconds - scan_time_seconds;
  if (stamp < 0.0) {
    return 0.0;
  }
  if (stamp > now_seconds) {
    return now_seconds;
  }
  return stamp;
}

bool is_angle_cropped(double angle_deg, const ScanConfig & config)
{
  if (!config.enable_angle_crop) {
    return false;
  }
  const double norm_deg = normalize_deg_0_360(angle_deg);
  if (config.angle_crop_min_deg <= config.angle_crop_max_deg) {
    return norm_deg >= config.angle_crop_min_deg &&
           norm_deg <= config.angle_crop_max_deg;
  }
  return norm_deg >= config.angle_crop_min_deg ||
         norm_deg <= config.angle_crop_max_deg;
}

void PacketStreamParser::feed(
  const uint8_t * data,
  std::size_t length,
  std::vector<Ld19Packet> * packets)
{
  if (data == nullptr || length == 0U || packets == nullptr) {
    return;
  }
  buffer_.insert(buffer_.end(), data, data + length);
  if (buffer_.size() > kMaxParserBufferBytes) {
    const std::size_t drop = buffer_.size() - kMaxParserBufferBytes;
    buffer_.erase(buffer_.begin(), buffer_.begin() + static_cast<std::ptrdiff_t>(drop));
    resync_bytes_ += drop;
  }

  std::size_t pos = 0U;
  while (pos + kPacketSize <= buffer_.size()) {
    if (buffer_[pos] != kHeaderByte || buffer_[pos + 1U] != kVerLenByte) {
      ++pos;
      ++resync_bytes_;
      continue;
    }

    Ld19Packet packet;
    if (decode_packet(buffer_.data() + pos, kPacketSize, &packet)) {
      packets->push_back(packet);
      ++valid_packets_;
      pos += kPacketSize;
    } else {
      ++crc_errors_;
      ++pos;
      ++resync_bytes_;
    }
  }

  if (pos > 0U) {
    buffer_.erase(buffer_.begin(), buffer_.begin() + static_cast<std::ptrdiff_t>(pos));
  }
}

void PacketStreamParser::reset()
{
  buffer_.clear();
  valid_packets_ = 0U;
  crc_errors_ = 0U;
  resync_bytes_ = 0U;
}

ScanAccumulator::ScanAccumulator(const ScanConfig & config)
: config_(config)
{
  std::string error;
  if (!config_.validate(&error)) {
    throw std::invalid_argument(error);
  }
  clear_bins();
}

void ScanAccumulator::reset()
{
  has_prev_angle_ = false;
  synchronized_ = false;
  prev_angle_deg_ = 0.0;
  clear_bins();
}

void ScanAccumulator::clear_bins()
{
  const auto n = static_cast<std::size_t>(config_.scan_bins);
  ranges_.assign(n, std::numeric_limits<float>::infinity());
  intensities_.assign(n, 0.0f);
  speed_sum_ = 0.0;
  speed_samples_ = 0U;
  sample_count_ = 0U;
  valid_points_ = 0U;
}

CompletedScan ScanAccumulator::finalize_scan() const
{
  CompletedScan scan;
  const double increment = kTwoPi / static_cast<double>(config_.scan_bins);
  scan.angle_min = static_cast<float>(-kPi);
  scan.angle_increment = static_cast<float>(increment);
  scan.angle_max = static_cast<float>(
    -kPi + increment * static_cast<double>(config_.scan_bins - 1));

  const double mean_speed_deg_s = (speed_samples_ > 0U) ?
    (speed_sum_ / static_cast<double>(speed_samples_)) :
    kDefaultSpeedDegPerSec;
  scan.scan_frequency_hz = mean_speed_deg_s / 360.0;
  scan.scan_time = (scan.scan_frequency_hz > 0.0) ?
    static_cast<float>(1.0 / scan.scan_frequency_hz) :
    0.1f;
  scan.time_increment = laser_scan_time_increment(scan.scan_time, config_.scan_bins);
  scan.range_min = config_.range_min;
  scan.range_max = config_.range_max;
  scan.ranges = ranges_;
  scan.intensities = intensities_;
  scan.valid_points = valid_points_;
  return scan;
}

void ScanAccumulator::add_packet(
  const Ld19Packet & packet,
  std::vector<CompletedScan> * out_scans)
{
  if (out_scans == nullptr) {
    return;
  }

  const double start_deg = static_cast<double>(packet.start_angle_cdeg) * 0.01;
  const double end_deg = static_cast<double>(packet.end_angle_cdeg) * 0.01;
  double diff_deg = end_deg - start_deg;
  if (diff_deg < 0.0) {
    diff_deg += 360.0;
  }
  const double step_deg = diff_deg / static_cast<double>(kPointsPerPacket - 1U);
  const double increment = kTwoPi / static_cast<double>(config_.scan_bins);

  for (std::size_t i = 0U; i < kPointsPerPacket; ++i) {
    const double angle_deg = normalize_deg_0_360(
      start_deg + step_deg * static_cast<double>(i));

    if (has_prev_angle_ && (prev_angle_deg_ - angle_deg) > kWrapThresholdDeg) {
      if (synchronized_ && sample_count_ > 0U) {
        out_scans->push_back(finalize_scan());
      }
      synchronized_ = true;
      clear_bins();
    }

    prev_angle_deg_ = angle_deg;
    has_prev_angle_ = true;

    if (packet.speed_deg_per_sec > 0U) {
      speed_sum_ += static_cast<double>(packet.speed_deg_per_sec);
      ++speed_samples_;
    }
    ++sample_count_;

    const RawPoint & pt = packet.points[i];
    if (pt.distance_mm == 0U) {
      continue;
    }
    const float range_m = static_cast<float>(pt.distance_mm) * 0.001f;
    if (range_m < config_.range_min || range_m > config_.range_max) {
      continue;
    }
    if (is_angle_cropped(angle_deg, config_)) {
      continue;
    }

    const double ros_rad = ld19_deg_to_ros_rad(angle_deg, config_.counterclockwise);
    const double shifted = ros_rad + kPi;
    int bin = static_cast<int>(std::floor((shifted / increment) + 0.5));
    if (bin < 0 || bin >= config_.scan_bins) {
      bin = 0;
    }
    const auto idx = static_cast<std::size_t>(bin);
    if (range_m < ranges_[idx]) {
      if (!std::isfinite(ranges_[idx])) {
        ++valid_points_;
      }
      ranges_[idx] = range_m;
      intensities_[idx] = static_cast<float>(pt.intensity);
    }
  }
}

}  // namespace nomad_ld19_driver
