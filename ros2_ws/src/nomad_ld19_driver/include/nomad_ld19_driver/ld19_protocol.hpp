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

#ifndef NOMAD_LD19_DRIVER__LD19_PROTOCOL_HPP_
#define NOMAD_LD19_DRIVER__LD19_PROTOCOL_HPP_

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace nomad_ld19_driver
{

constexpr uint8_t kHeaderByte = 0x54U;
constexpr uint8_t kVerLenByte = 0x2CU;
constexpr std::size_t kPointsPerPacket = 12U;
constexpr std::size_t kPacketSize = 47U;
constexpr int kMinScanBins = 36;
constexpr int kMaxScanBins = 3600;
constexpr double kMaxPacketAngleSpanDeg = 45.0;
constexpr double kWrapThresholdDeg = 180.0;
constexpr double kPi = 3.14159265358979323846;
constexpr double kTwoPi = 2.0 * kPi;

struct RawPoint
{
  uint16_t distance_mm = 0U;
  uint8_t intensity = 0U;
};

struct Ld19Packet
{
  uint16_t speed_deg_per_sec = 0U;
  uint16_t start_angle_cdeg = 0U;
  std::array<RawPoint, kPointsPerPacket> points{};
  uint16_t end_angle_cdeg = 0U;
  uint16_t timestamp_ms = 0U;
};

struct ScanConfig
{
  int scan_bins = 450;
  float range_min = 0.02f;
  float range_max = 12.0f;
  bool counterclockwise = true;
  bool enable_angle_crop = false;
  double angle_crop_min_deg = 135.0;
  double angle_crop_max_deg = 225.0;

  bool validate(std::string * error) const;
};

struct CompletedScan
{
  float angle_min = 0.0f;
  float angle_max = 0.0f;
  float angle_increment = 0.0f;
  float time_increment = 0.0f;
  float scan_time = 0.0f;
  float range_min = 0.02f;
  float range_max = 12.0f;
  std::vector<float> ranges;
  std::vector<float> intensities;
  double scan_frequency_hz = 0.0;
  std::size_t valid_points = 0U;
};

uint8_t compute_crc8(const uint8_t * data, std::size_t length);

bool decode_packet(const uint8_t * frame, std::size_t length, Ld19Packet * out);

double ld19_deg_to_ros_rad(double angle_deg, bool counterclockwise);

bool is_angle_cropped(double angle_deg, const ScanConfig & config);

// LaserScan.time_increment is the time between adjacent beams. A scan of N
// bins has N-1 intervals, so this is scan_time / (scan_bins - 1) when
// scan_bins > 1. Returns 0 when the inputs cannot form a valid increment.
float laser_scan_time_increment(float scan_time, int scan_bins);

// sensor_msgs/LaserScan.header.stamp is the time of the first ray. Given the
// publish time at the end of the scan, subtract scan_time and clamp so the
// stamp is never negative or later than now_seconds.
double first_ray_stamp_seconds(double now_seconds, double scan_time_seconds);

class PacketStreamParser
{
public:
  PacketStreamParser() = default;

  void feed(
    const uint8_t * data,
    std::size_t length,
    std::vector<Ld19Packet> * packets);

  void reset();

  std::size_t valid_packets() const {return valid_packets_;}
  std::size_t crc_errors() const {return crc_errors_;}
  std::size_t resync_bytes() const {return resync_bytes_;}

private:
  std::vector<uint8_t> buffer_;
  std::size_t valid_packets_ = 0U;
  std::size_t crc_errors_ = 0U;
  std::size_t resync_bytes_ = 0U;
};

class ScanAccumulator
{
public:
  explicit ScanAccumulator(const ScanConfig & config);

  void add_packet(
    const Ld19Packet & packet,
    std::vector<CompletedScan> * out_scans);

  void reset();

private:
  void clear_bins();
  CompletedScan finalize_scan() const;

  ScanConfig config_;
  std::vector<float> ranges_;
  std::vector<float> intensities_;
  bool has_prev_angle_ = false;
  bool synchronized_ = false;
  double prev_angle_deg_ = 0.0;
  double speed_sum_ = 0.0;
  std::size_t speed_samples_ = 0U;
  std::size_t sample_count_ = 0U;
  std::size_t valid_points_ = 0U;
};

}  // namespace nomad_ld19_driver

#endif  // NOMAD_LD19_DRIVER__LD19_PROTOCOL_HPP_
