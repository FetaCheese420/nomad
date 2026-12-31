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

#include <fcntl.h>
#include <gtest/gtest.h>
#include <stdlib.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

#include "nomad_ld19_driver/ld19_protocol.hpp"
#include "nomad_ld19_driver/serial_port.hpp"

namespace nomad_ld19_driver
{

namespace
{

std::array<uint8_t, kPacketSize> encode_packet(const Ld19Packet & pkt)
{
  std::array<uint8_t, kPacketSize> raw{};
  raw[0] = kHeaderByte;
  raw[1] = kVerLenByte;
  raw[2] = static_cast<uint8_t>(pkt.speed_deg_per_sec & 0xFFU);
  raw[3] = static_cast<uint8_t>((pkt.speed_deg_per_sec >> 8U) & 0xFFU);
  raw[4] = static_cast<uint8_t>(pkt.start_angle_cdeg & 0xFFU);
  raw[5] = static_cast<uint8_t>((pkt.start_angle_cdeg >> 8U) & 0xFFU);
  for (std::size_t i = 0U; i < kPointsPerPacket; ++i) {
    const std::size_t offset = 6U + (i * 3U);
    raw[offset] = static_cast<uint8_t>(pkt.points[i].distance_mm & 0xFFU);
    raw[offset + 1U] = static_cast<uint8_t>((pkt.points[i].distance_mm >> 8U) & 0xFFU);
    raw[offset + 2U] = pkt.points[i].intensity;
  }
  raw[42] = static_cast<uint8_t>(pkt.end_angle_cdeg & 0xFFU);
  raw[43] = static_cast<uint8_t>((pkt.end_angle_cdeg >> 8U) & 0xFFU);
  raw[44] = static_cast<uint8_t>(pkt.timestamp_ms & 0xFFU);
  raw[45] = static_cast<uint8_t>((pkt.timestamp_ms >> 8U) & 0xFFU);
  raw[46] = compute_crc8(raw.data(), kPacketSize - 1U);
  return raw;
}

std::vector<Ld19Packet> make_revolution_packets(
  int total_points,
  uint16_t speed_deg_per_sec,
  uint16_t default_distance_mm,
  double start_offset_deg = 0.0)
{
  std::vector<Ld19Packet> packets;
  const double step_deg = 360.0 / static_cast<double>(total_points);
  int idx = 0;
  while (idx < total_points) {
    Ld19Packet pkt;
    pkt.speed_deg_per_sec = speed_deg_per_sec;
    const double start_deg = std::fmod(start_offset_deg + (idx * step_deg), 360.0);
    const double end_deg = std::fmod(
      start_offset_deg + ((idx + static_cast<int>(kPointsPerPacket) - 1) * step_deg), 360.0);
    pkt.start_angle_cdeg = static_cast<uint16_t>(std::lround(start_deg * 100.0)) % 36000U;
    pkt.end_angle_cdeg = static_cast<uint16_t>(std::lround(end_deg * 100.0)) % 36000U;
    pkt.timestamp_ms = static_cast<uint16_t>((idx * 2) % 30000);
    for (std::size_t p = 0U; p < kPointsPerPacket; ++p) {
      pkt.points[p].distance_mm = default_distance_mm;
      pkt.points[p].intensity = 200U;
    }
    packets.push_back(pkt);
    idx += static_cast<int>(kPointsPerPacket);
  }
  return packets;
}

// Mirrors slam_toolbox's laser_utils.cpp + Karto Update() float32 check.
std::size_t slam_toolbox_expected_readings(const CompletedScan & scan)
{
  bool is_360_lidar = false;
  const float angular_range = std::fabs(scan.angle_max - scan.angle_min);
  const float eps_term = std::numeric_limits<float>::epsilon() *
    static_cast<float>(2.0 * kPi);
  if (std::fabs(angular_range - static_cast<float>(2.0 * kPi)) <
    (scan.angle_increment - eps_term))
  {
    is_360_lidar = true;
  }
  if (angular_range > 6.10865f &&
    static_cast<std::size_t>(std::round(angular_range / scan.angle_increment)) + 1U ==
    scan.ranges.size())
  {
    is_360_lidar = false;
  }
  const int residual = is_360_lidar ? 0 : 1;
  return static_cast<std::size_t>(
    std::lround(
      static_cast<double>(scan.angle_max - scan.angle_min) /
      static_cast<double>(scan.angle_increment)) +
    residual);
}

}  // namespace

TEST(Ld19ProtocolTest, DecodesManualReferencePacket)
{
  // Official LD19 Development Manual V2.3 Section 3.3 example frame.
  const std::array<uint8_t, kPacketSize> raw = {
    0x54, 0x2C, 0x68, 0x08, 0xAB, 0x7E,
    0xE0, 0x00, 0xE4, 0xDC, 0x00, 0xE2, 0xD9, 0x00, 0xE5, 0xD5, 0x00, 0xE3,
    0xD3, 0x00, 0xE4, 0xD0, 0x00, 0xE9, 0xCD, 0x00, 0xE4, 0xCA, 0x00, 0xE2,
    0xC7, 0x00, 0xE9, 0xC5, 0x00, 0xE5, 0xC2, 0x00, 0xE5, 0xC0, 0x00, 0xE5,
    0xBE, 0x82, 0x3A, 0x1A, 0x50,
  };

  EXPECT_EQ(compute_crc8(raw.data(), kPacketSize - 1U), 0x50U);

  Ld19Packet pkt;
  ASSERT_TRUE(decode_packet(raw.data(), raw.size(), &pkt));
  EXPECT_EQ(pkt.speed_deg_per_sec, 2152U);
  EXPECT_EQ(pkt.start_angle_cdeg, 32427U);
  EXPECT_EQ(pkt.end_angle_cdeg, 33470U);
  EXPECT_EQ(pkt.timestamp_ms, 0x1A3AU);
  EXPECT_EQ(pkt.points[0].distance_mm, 224U);
  EXPECT_EQ(pkt.points[0].intensity, 228U);
  EXPECT_EQ(pkt.points[1].distance_mm, 220U);
  EXPECT_EQ(pkt.points[1].intensity, 226U);
  EXPECT_EQ(pkt.points[11].distance_mm, 192U);
  EXPECT_EQ(pkt.points[11].intensity, 229U);
}

TEST(Ld19ProtocolTest, RejectsInvalidPackets)
{
  Ld19Packet src;
  src.speed_deg_per_sec = 3600U;
  src.start_angle_cdeg = 1000U;
  src.end_angle_cdeg = 1900U;
  auto raw = encode_packet(src);

  Ld19Packet out;
  EXPECT_FALSE(decode_packet(raw.data(), kPacketSize - 1U, &out));
  EXPECT_FALSE(decode_packet(nullptr, kPacketSize, &out));

  // Corrupt CRC
  auto bad_crc = raw;
  bad_crc[46] ^= 0x01U;
  EXPECT_FALSE(decode_packet(bad_crc.data(), bad_crc.size(), &out));

  // Bad header / ver_len
  auto bad_hdr = raw;
  bad_hdr[0] = 0x55U;
  bad_hdr[46] = compute_crc8(bad_hdr.data(), kPacketSize - 1U);
  EXPECT_FALSE(decode_packet(bad_hdr.data(), bad_hdr.size(), &out));

  auto bad_ver = raw;
  bad_ver[1] = 0x2DU;
  bad_ver[46] = compute_crc8(bad_ver.data(), kPacketSize - 1U);
  EXPECT_FALSE(decode_packet(bad_ver.data(), bad_ver.size(), &out));

  // Out-of-range angle >= 36000
  Ld19Packet bad_angle = src;
  bad_angle.start_angle_cdeg = 36000U;
  auto raw_bad_angle = encode_packet(bad_angle);
  EXPECT_FALSE(decode_packet(raw_bad_angle.data(), raw_bad_angle.size(), &out));

  // Excessive angular span (> 45 deg)
  Ld19Packet wide_span = src;
  wide_span.start_angle_cdeg = 0U;
  wide_span.end_angle_cdeg = 6000U;
  auto raw_wide = encode_packet(wide_span);
  EXPECT_FALSE(decode_packet(raw_wide.data(), raw_wide.size(), &out));
}

TEST(Ld19ProtocolTest, StreamParserResyncsAcrossNoiseAndFalseHeaders)
{
  Ld19Packet p1;
  p1.speed_deg_per_sec = 3600U;
  p1.start_angle_cdeg = 0U;
  p1.end_angle_cdeg = 900U;
  p1.points[0] = {1500U, 210U};

  Ld19Packet p2 = p1;
  p2.start_angle_cdeg = 980U;
  p2.end_angle_cdeg = 1880U;
  p2.points[0] = {2500U, 190U};

  auto raw1 = encode_packet(p1);
  auto raw2 = encode_packet(p2);

  std::vector<uint8_t> stream = {0xAAU, 0x54U, 0x2CU, 0x01U, 0x02U};
  stream.insert(stream.end(), raw1.begin(), raw1.end());
  stream.push_back(0x54U);
  stream.push_back(0xFFU);
  stream.insert(stream.end(), raw2.begin(), raw2.end());

  PacketStreamParser parser;
  std::vector<Ld19Packet> parsed;
  // Feed in tiny 7-byte chunks to exercise boundary reassembly.
  for (std::size_t offset = 0U; offset < stream.size(); offset += 7U) {
    const std::size_t n = std::min<std::size_t>(7U, stream.size() - offset);
    parser.feed(stream.data() + offset, n, &parsed);
  }

  ASSERT_EQ(parsed.size(), 2U);
  EXPECT_EQ(parsed[0].points[0].distance_mm, 1500U);
  EXPECT_EQ(parsed[1].points[0].distance_mm, 2500U);
  EXPECT_EQ(parser.valid_packets(), 2U);
  EXPECT_GE(parser.crc_errors(), 1U);
}

TEST(Ld19ProtocolTest, ConvertsLeftHandedClockwiseToRep103Ccw)
{
  EXPECT_NEAR(ld19_deg_to_ros_rad(0.0, true), 0.0, 1e-9);
  EXPECT_NEAR(ld19_deg_to_ros_rad(90.0, true), -kPi / 2.0, 1e-9);
  EXPECT_NEAR(ld19_deg_to_ros_rad(180.0, true), -kPi, 1e-9);
  EXPECT_NEAR(ld19_deg_to_ros_rad(270.0, true), kPi / 2.0, 1e-9);
  EXPECT_NEAR(ld19_deg_to_ros_rad(359.0, true), 1.0 * kPi / 180.0, 1e-9);

  // Non-inverted (raw CW) mode
  EXPECT_NEAR(ld19_deg_to_ros_rad(90.0, false), kPi / 2.0, 1e-9);
  EXPECT_NEAR(ld19_deg_to_ros_rad(270.0, false), -kPi / 2.0, 1e-9);
}

TEST(Ld19ProtocolTest, FixedSizeNonOverlappingScansMatchSlamToolbox)
{
  for (int bins : {36, 180, 360, 450, 455, 720, 1440}) {
    ScanConfig cfg;
    cfg.scan_bins = bins;
    ScanAccumulator acc(cfg);

    std::vector<CompletedScan> scans;
    // Feed 3 revolutions with intentionally varying raw point counts (jitter).
    for (int raw_points : {444, 456, 444, 450}) {
      for (const auto & pkt : make_revolution_packets(raw_points, 3600U, 2000U)) {
        acc.add_packet(pkt, &scans);
      }
    }

    ASSERT_GE(scans.size(), 2U) << "bins=" << bins;
    for (const auto & scan : scans) {
      EXPECT_EQ(scan.ranges.size(), static_cast<std::size_t>(bins));
      EXPECT_EQ(scan.intensities.size(), static_cast<std::size_t>(bins));
      EXPECT_LT(
        static_cast<double>(scan.angle_max) - static_cast<double>(scan.angle_min),
        kTwoPi) << "0/360 endpoint overlap for bins=" << bins;
      EXPECT_EQ(slam_toolbox_expected_readings(scan), scan.ranges.size())
        << "slam_toolbox Karto mismatch for bins=" << bins;
      EXPECT_NEAR(scan.scan_time, 0.1f, 1e-4f);
      EXPECT_NEAR(
        scan.time_increment,
        0.1f / static_cast<float>(bins - 1),
        1e-6f);
      EXPECT_NEAR(
        scan.time_increment,
        laser_scan_time_increment(scan.scan_time, bins),
        1e-6f);
    }
  }
}

TEST(Ld19ProtocolTest, CardinalDirectionMappingAndClosestRangeTieBreak)
{
  ScanConfig cfg;
  cfg.scan_bins = 450;
  ScanAccumulator acc(cfg);

  // Synchronize accumulator with one wraparound across 355 deg -> 0 deg.
  std::vector<CompletedScan> scans;
  Ld19Packet pre_wrap;
  pre_wrap.speed_deg_per_sec = 3600U;
  pre_wrap.start_angle_cdeg = 35000U;
  pre_wrap.end_angle_cdeg = 35880U;
  acc.add_packet(pre_wrap, &scans);
  EXPECT_TRUE(scans.empty());

  // Build packets within one monotonic [0, 360) revolution hitting cardinal directions:
  // 0 deg (front, +X -> bin 225): two points, 4.00 m then closer 1.50 m
  // 90 deg CW (right, -Y -> -pi/2 -> bin 112 or 113): 2.50 m
  // 180 deg (rear, -X -> -pi -> bin 0): 3.50 m
  // 270 deg CW (left, +Y -> +pi/2 -> bin 337 or 338): 4.50 m
  Ld19Packet p_front;
  p_front.speed_deg_per_sec = 3600U;
  p_front.start_angle_cdeg = 0U;
  p_front.end_angle_cdeg = 11U;  // All 12 points within 0.11 deg of 0 deg -> bin 225
  p_front.points[0] = {4000U, 100U};
  p_front.points[1] = {1500U, 240U};
  p_front.points[2] = {0U, 0U};  // Zero-distance must not overwrite 1.50 m
  acc.add_packet(p_front, &scans);

  Ld19Packet p_right;
  p_right.speed_deg_per_sec = 3600U;
  p_right.start_angle_cdeg = 9000U;
  p_right.end_angle_cdeg = 9011U;
  p_right.points[0] = {2500U, 180U};
  acc.add_packet(p_right, &scans);

  Ld19Packet p_rear;
  p_rear.speed_deg_per_sec = 3600U;
  p_rear.start_angle_cdeg = 18000U;
  p_rear.end_angle_cdeg = 18011U;
  p_rear.points[0] = {3500U, 160U};
  acc.add_packet(p_rear, &scans);

  Ld19Packet p_left;
  p_left.speed_deg_per_sec = 3600U;
  p_left.start_angle_cdeg = 27000U;
  p_left.end_angle_cdeg = 27011U;
  p_left.points[0] = {4500U, 140U};
  acc.add_packet(p_left, &scans);

  // Trigger wraparound (270 deg -> 1 deg) to emit the completed scan.
  Ld19Packet next_rev;
  next_rev.speed_deg_per_sec = 3600U;
  next_rev.start_angle_cdeg = 100U;
  next_rev.end_angle_cdeg = 980U;
  acc.add_packet(next_rev, &scans);

  ASSERT_EQ(scans.size(), 1U);
  const auto & scan = scans[0];
  // 0 deg (+X) -> bin 225 (closer 1.50 m won over 4.00 m)
  EXPECT_NEAR(scan.ranges[225], 1.50f, 1e-4f);
  EXPECT_NEAR(scan.intensities[225], 240.0f, 1e-4f);
  // 90 deg CW (-pi/2) -> bin floor(112.5 + 0.5) = 113
  EXPECT_NEAR(scan.ranges[113], 2.50f, 1e-4f);
  // 180 deg (-pi) -> bin 0
  EXPECT_NEAR(scan.ranges[0], 3.50f, 1e-4f);
  // 270 deg CW (+pi/2) -> bin floor(337.5 + 0.5) = 338
  EXPECT_NEAR(scan.ranges[338], 4.50f, 1e-4f);
  // Unobserved bin stays +inf with 0 intensity (REP-117).
  EXPECT_TRUE(std::isinf(scan.ranges[50]));
  EXPECT_GT(scan.ranges[50], 0.0f);
  EXPECT_FLOAT_EQ(scan.intensities[50], 0.0f);
}

TEST(Ld19ProtocolTest, AngleCropMasksNormalAndWraparoundSectors)
{
  ScanConfig normal;
  normal.enable_angle_crop = true;
  normal.angle_crop_min_deg = 135.0;
  normal.angle_crop_max_deg = 225.0;
  EXPECT_FALSE(is_angle_cropped(90.0, normal));
  EXPECT_TRUE(is_angle_cropped(135.0, normal));
  EXPECT_TRUE(is_angle_cropped(180.0, normal));
  EXPECT_TRUE(is_angle_cropped(225.0, normal));
  EXPECT_FALSE(is_angle_cropped(270.0, normal));

  ScanConfig wrap;
  wrap.enable_angle_crop = true;
  wrap.angle_crop_min_deg = 350.0;
  wrap.angle_crop_max_deg = 10.0;
  EXPECT_TRUE(is_angle_cropped(355.0, wrap));
  EXPECT_TRUE(is_angle_cropped(0.0, wrap));
  EXPECT_TRUE(is_angle_cropped(5.0, wrap));
  EXPECT_FALSE(is_angle_cropped(180.0, wrap));
}

TEST(Ld19ProtocolTest, ValidatesScanConfigBounds)
{
  ScanConfig cfg;
  std::string err;
  EXPECT_TRUE(cfg.validate(&err));

  cfg.scan_bins = 10;
  EXPECT_FALSE(cfg.validate(&err));
  cfg.scan_bins = 450;

  cfg.range_min = 0.0f;
  EXPECT_FALSE(cfg.validate(&err));
  cfg.range_min = 12.0f;
  EXPECT_FALSE(cfg.validate(&err));
  cfg.range_min = 0.02f;

  cfg.enable_angle_crop = true;
  cfg.angle_crop_max_deg = 400.0;
  EXPECT_FALSE(cfg.validate(&err));
}

TEST(Ld19SerialPortTest, RejectsInvalidDeviceAndBaudrate)
{
  SerialPort port;
  std::string err;
  EXPECT_FALSE(port.open("", 230400, &err));
  EXPECT_FALSE(err.empty());
  EXPECT_FALSE(port.open("/dev/null", 12345, &err));
  EXPECT_FALSE(err.empty());
  EXPECT_FALSE(port.open("/dev/nonexistent_ld19_device", 230400, &err));
  EXPECT_FALSE(port.is_open());
}

TEST(Ld19SerialPortTest, EndToEndPtyRoundTripProducesFixedScan)
{
  const int master_fd = ::posix_openpt(O_RDWR | O_NOCTTY);
  ASSERT_GE(master_fd, 0);
  ASSERT_EQ(::grantpt(master_fd), 0);
  ASSERT_EQ(::unlockpt(master_fd), 0);
  const char * slave_name = ::ptsname(master_fd);
  ASSERT_NE(slave_name, nullptr);

  SerialPort port;
  std::string err;
  ASSERT_TRUE(port.open(slave_name, 230400, &err)) << err;

  // Verify non-blocking timeout returns 0 when idle.
  std::array<uint8_t, 64> idle_buf{};
  EXPECT_EQ(port.read_some(idle_buf.data(), idle_buf.size(), 20, &err), 0);

  // Stream two full revolutions of valid 47-byte LD19 packets into master_fd.
  std::vector<uint8_t> wire;
  for (int rev = 0; rev < 3; ++rev) {
    for (const auto & pkt : make_revolution_packets(450, 3600U, 2500U)) {
      const auto raw = encode_packet(pkt);
      wire.insert(wire.end(), raw.begin(), raw.end());
    }
  }

  PacketStreamParser parser;
  ScanConfig cfg;
  cfg.scan_bins = 450;
  ScanAccumulator acc(cfg);
  std::vector<Ld19Packet> packets;
  std::vector<CompletedScan> scans;

  // Write and drain in chunks so we never fill the PTY kernel buffer.
  std::size_t written = 0U;
  std::array<uint8_t, 512> rx{};
  while (written < wire.size()) {
    const std::size_t chunk = std::min<std::size_t>(256U, wire.size() - written);
    const ssize_t w = ::write(master_fd, wire.data() + written, chunk);
    ASSERT_GT(w, 0);
    written += static_cast<std::size_t>(w);

    const ssize_t r = port.read_some(rx.data(), rx.size(), 100, &err);
    ASSERT_GE(r, 0) << err;
    if (r > 0) {
      packets.clear();
      parser.feed(rx.data(), static_cast<std::size_t>(r), &packets);
      for (const auto & p : packets) {
        acc.add_packet(p, &scans);
      }
    }
  }

  // Drain any remaining bytes buffered in the PTY.
  for (int tries = 0; tries < 20; ++tries) {
    const ssize_t r = port.read_some(rx.data(), rx.size(), 20, &err);
    if (r <= 0) {
      break;
    }
    packets.clear();
    parser.feed(rx.data(), static_cast<std::size_t>(r), &packets);
    for (const auto & p : packets) {
      acc.add_packet(p, &scans);
    }
  }

  port.close();
  ::close(master_fd);

  ASSERT_GE(scans.size(), 2U);
  EXPECT_EQ(scans[0].ranges.size(), 450U);
  EXPECT_EQ(slam_toolbox_expected_readings(scans[0]), 450U);
  EXPECT_GT(scans[0].valid_points, 350U);
}

TEST(Ld19ProtocolTest, TimeIncrementUsesScanBinsMinusOneIntervals)
{
  EXPECT_FLOAT_EQ(laser_scan_time_increment(0.1f, 450), 0.1f / 449.0f);
  EXPECT_FLOAT_EQ(laser_scan_time_increment(0.1f, 2), 0.1f);
  EXPECT_FLOAT_EQ(laser_scan_time_increment(0.1f, 1), 0.0f);
  EXPECT_FLOAT_EQ(laser_scan_time_increment(0.1f, 0), 0.0f);
  EXPECT_FLOAT_EQ(laser_scan_time_increment(0.0f, 450), 0.0f);
  EXPECT_FLOAT_EQ(laser_scan_time_increment(-0.1f, 450), 0.0f);
}

TEST(Ld19ProtocolTest, FirstRayStampIsScanStartAndNeverNegativeOrFuture)
{
  EXPECT_EQ(first_ray_stamp_ns(10000000000LL, 0.125F), 9875000000LL);
  EXPECT_EQ(first_ray_stamp_ns(50000000LL, 0.1F), 0);
  EXPECT_EQ(first_ray_stamp_ns(10000000000LL, 0.0F), 10000000000LL);
  EXPECT_EQ(first_ray_stamp_ns(10000000000LL, -0.1F), 10000000000LL);
  EXPECT_EQ(first_ray_stamp_ns(-1, 0.1F), 0);
  EXPECT_LE(first_ray_stamp_ns(10000000000LL, 0.1F), 10000000000LL);
  EXPECT_GE(first_ray_stamp_ns(10000000000LL, 0.1F), 0);
  EXPECT_NEAR(
    static_cast<double>(first_ray_stamp_ns(10000000000LL, 0.1F)), 9900000000.0, 2.0);
}

}  // namespace nomad_ld19_driver
