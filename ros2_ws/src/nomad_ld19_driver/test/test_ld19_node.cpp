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
#include <unistd.h>

#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "nomad_ld19_driver/ld19_diagnostics.hpp"
#include "nomad_ld19_driver/ld19_node.hpp"
#include "nomad_ld19_driver/ld19_protocol.hpp"
#include "rclcpp/qos.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace nomad_ld19_driver
{

namespace
{

constexpr int kScanBins = 450;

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

std::vector<uint8_t> revolution_bytes(int revolutions)
{
  std::vector<uint8_t> wire;
  const double step_deg = 360.0 / 450.0;
  for (int rev = 0; rev < revolutions; ++rev) {
    int idx = 0;
    while (idx < 450) {
      Ld19Packet pkt;
      pkt.speed_deg_per_sec = 3600U;
      const double start_deg = std::fmod(idx * step_deg, 360.0);
      const double end_deg = std::fmod(
        (idx + static_cast<int>(kPointsPerPacket) - 1) * step_deg, 360.0);
      pkt.start_angle_cdeg = static_cast<uint16_t>(std::lround(start_deg * 100.0)) % 36000U;
      pkt.end_angle_cdeg = static_cast<uint16_t>(std::lround(end_deg * 100.0)) % 36000U;
      pkt.timestamp_ms = static_cast<uint16_t>((idx * 2) % 30000);
      for (std::size_t p = 0U; p < kPointsPerPacket; ++p) {
        pkt.points[p].distance_mm = 2500U;
        pkt.points[p].intensity = 200U;
      }
      const auto raw = encode_packet(pkt);
      wire.insert(wire.end(), raw.begin(), raw.end());
      idx += static_cast<int>(kPointsPerPacket);
    }
  }
  return wire;
}

class PtyLink
{
public:
  PtyLink()
  {
    link_ = std::string("/tmp/nomad_ld19_pty_") + std::to_string(::getpid());
    reopen();
  }

  ~PtyLink()
  {
    close_master();
    ::unlink(link_.c_str());
  }

  PtyLink(const PtyLink &) = delete;
  PtyLink & operator=(const PtyLink &) = delete;

  const std::string & path() const {return link_;}

  void close_master()
  {
    if (master_fd_ >= 0) {
      ::close(master_fd_);
      master_fd_ = -1;
    }
  }

  void reopen()
  {
    close_master();
    master_fd_ = ::posix_openpt(O_RDWR | O_NOCTTY);
    ASSERT_GE(master_fd_, 0);
    ASSERT_EQ(::grantpt(master_fd_), 0);
    ASSERT_EQ(::unlockpt(master_fd_), 0);
    const char * slave_name = ::ptsname(master_fd_);
    ASSERT_NE(slave_name, nullptr);
    ::unlink(link_.c_str());
    ASSERT_EQ(::symlink(slave_name, link_.c_str()), 0);
  }

  void write_all(const std::vector<uint8_t> & wire)
  {
    std::size_t written = 0U;
    while (written < wire.size()) {
      const ssize_t n = ::write(master_fd_, wire.data() + written, wire.size() - written);
      ASSERT_GT(n, 0);
      written += static_cast<std::size_t>(n);
    }
  }

private:
  int master_fd_ = -1;
  std::string link_;
};

class RclcppGuard
{
public:
  RclcppGuard()
  {
    if (!rclcpp::ok()) {
      rclcpp::init(0, nullptr);
    }
  }

  ~RclcppGuard()
  {
    if (rclcpp::ok()) {
      rclcpp::shutdown();
    }
  }
};

double stamp_seconds(const builtin_interfaces::msg::Time & stamp)
{
  return static_cast<double>(stamp.sec) + static_cast<double>(stamp.nanosec) * 1e-9;
}

void expect_ld19_scan(const sensor_msgs::msg::LaserScan & msg, const rclcpp::Time & received)
{
  EXPECT_EQ(msg.header.frame_id, "laser_frame");
  ASSERT_EQ(msg.ranges.size(), static_cast<std::size_t>(kScanBins));
  ASSERT_EQ(msg.intensities.size(), static_cast<std::size_t>(kScanBins));
  ASSERT_GT(msg.scan_time, 0.0f);
  EXPECT_NEAR(
    msg.time_increment,
    msg.scan_time / static_cast<float>(kScanBins - 1),
    1e-6f);
  const double stamp = stamp_seconds(msg.header.stamp);
  EXPECT_GT(stamp, 0.0);
  EXPECT_LE(stamp, received.seconds() + 1e-3);
  const double age = received.seconds() - stamp;
  EXPECT_GE(age, 0.0);
  EXPECT_LT(age, 1.0);
}

}  // namespace

std::string diagnostic_value(
  const diagnostic_msgs::msg::DiagnosticStatus & status,
  const std::string & key)
{
  for (const auto & item : status.values) {
    if (item.key == key) {
      return item.value;
    }
  }
  return {};
}

LidarDiagnosticsSnapshot healthy_lidar_snapshot()
{
  LidarDiagnosticsSnapshot snapshot;
  snapshot.serial_open = true;
  snapshot.scan_hz = 10.0;
  snapshot.scan_bins = 450;
  snapshot.valid_points = 400U;
  snapshot.last_scan_age_ms = 50;
  snapshot.valid_packets = 100U;
  snapshot.crc_errors = 0U;
  return snapshot;
}

TEST(Ld19DiagnosticsTest, OkWhenStreamingInsideWindow)
{
  const auto result = evaluate_lidar_diagnostics(healthy_lidar_snapshot(), 1000, 0U);
  EXPECT_EQ(result.level, diagnostic_msgs::msg::DiagnosticStatus::OK);
}

TEST(Ld19DiagnosticsTest, ErrorWhenSerialClosedOrScanTimedOut)
{
  auto closed = healthy_lidar_snapshot();
  closed.serial_open = false;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(closed, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::ERROR);

  auto stale = healthy_lidar_snapshot();
  stale.last_scan_age_ms = 1000;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(stale, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::ERROR);
}

TEST(Ld19DiagnosticsTest, WarnOnRatePointsAndCrc)
{
  auto slow = healthy_lidar_snapshot();
  slow.scan_hz = 7.9;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(slow, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::WARN);

  auto empty = healthy_lidar_snapshot();
  empty.valid_points = 0U;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(empty, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::WARN);

  auto crc = healthy_lidar_snapshot();
  crc.crc_errors = 2U;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(crc, 1000, 1U).level,
    diagnostic_msgs::msg::DiagnosticStatus::WARN);
}

TEST(Ld19DiagnosticsTest, OkWhenStreamingAfterReconnect)
{
  auto recovered = healthy_lidar_snapshot();
  recovered.reconnect_count = 1U;
  const auto result = evaluate_lidar_diagnostics(recovered, 1000, 0U);
  EXPECT_EQ(result.level, diagnostic_msgs::msg::DiagnosticStatus::OK);
  EXPECT_EQ(result.message, "lidar streaming");

  auto flapped = healthy_lidar_snapshot();
  flapped.reconnect_count = 4U;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(flapped, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::OK);
}

TEST(Ld19DiagnosticsTest, ErrorStillWinsAfterReconnectWhenUnhealthy)
{
  auto closed = healthy_lidar_snapshot();
  closed.serial_open = false;
  closed.reconnect_count = 2U;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(closed, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::ERROR);

  auto stale = healthy_lidar_snapshot();
  stale.last_scan_age_ms = 1000;
  stale.reconnect_count = 2U;
  EXPECT_EQ(
    evaluate_lidar_diagnostics(stale, 1000, 0U).level,
    diagnostic_msgs::msg::DiagnosticStatus::ERROR);
}

TEST(Ld19NodeTest, PtyPublishesScanAndReconnectsAfterHangup)
{
  RclcppGuard guard;
  PtyLink pty;

  rclcpp::NodeOptions options;
  options.parameter_overrides({
    rclcpp::Parameter("port_name", pty.path()),
    rclcpp::Parameter("topic_name", "scan_pty"),
    rclcpp::Parameter("serial_timeout_ms", 1000),
  });
  auto driver = std::make_shared<Ld19Node>(options);

  auto probe = std::make_shared<rclcpp::Node>("ld19_pty_probe");
  std::mutex scan_mutex;
  sensor_msgs::msg::LaserScan::SharedPtr latest;
  rclcpp::Time latest_received(0, 0, RCL_ROS_TIME);
  auto sub = probe->create_subscription<sensor_msgs::msg::LaserScan>(
    "scan_pty",
    rclcpp::SensorDataQoS(),
    [&](sensor_msgs::msg::LaserScan::SharedPtr msg) {
      std::lock_guard<std::mutex> lock(scan_mutex);
      latest = std::move(msg);
      latest_received = probe->now();
    });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(driver);
  executor.add_node(probe);
  struct SpinnerGuard
  {
    rclcpp::executors::SingleThreadedExecutor * executor;
    std::thread thread;
    explicit SpinnerGuard(rclcpp::executors::SingleThreadedExecutor * exec)
    : executor(exec), thread([exec]() {exec->spin();})
    {
    }
    ~SpinnerGuard()
    {
      executor->cancel();
      if (thread.joinable()) {
        thread.join();
      }
    }
  } spinner(&executor);

  const auto wire = revolution_bytes(3);
  pty.write_all(wire);

  const auto wait_for_scan = [&](std::chrono::milliseconds timeout) {
      const auto deadline = std::chrono::steady_clock::now() + timeout;
      while (std::chrono::steady_clock::now() < deadline) {
        {
          std::lock_guard<std::mutex> lock(scan_mutex);
          if (latest) {
            return true;
          }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
      }
      std::lock_guard<std::mutex> lock(scan_mutex);
      return latest != nullptr;
    };

  ASSERT_TRUE(wait_for_scan(std::chrono::milliseconds(3000)));
  {
    std::lock_guard<std::mutex> lock(scan_mutex);
    ASSERT_TRUE(latest);
    expect_ld19_scan(*latest, latest_received);
    latest.reset();
  }

  pty.close_master();
  std::this_thread::sleep_for(std::chrono::milliseconds(200));
  EXPECT_TRUE(rclcpp::ok());

  pty.reopen();
  // SerialPort::open() flushes the slave. Wait past the 500 ms reconnect
  // interval so the node has the new PTY open before packets are written.
  std::this_thread::sleep_for(std::chrono::milliseconds(1000));
  pty.write_all(wire);
  ASSERT_TRUE(wait_for_scan(std::chrono::milliseconds(4000)));
  {
    std::lock_guard<std::mutex> lock(scan_mutex);
    ASSERT_TRUE(latest);
    expect_ld19_scan(*latest, latest_received);
  }
  EXPECT_TRUE(rclcpp::ok());

  const auto stop_started = std::chrono::steady_clock::now();
  driver->stop();
  const auto stop_elapsed = std::chrono::steady_clock::now() - stop_started;
  EXPECT_LT(stop_elapsed, std::chrono::seconds(2));
}

TEST(Ld19NodeTest, PtyPublishesDiagnosticsAndTracksReconnect)
{
  RclcppGuard guard;
  PtyLink pty;

  rclcpp::NodeOptions options;
  options.parameter_overrides({
    rclcpp::Parameter("port_name", pty.path()),
    rclcpp::Parameter("topic_name", "scan_pty_diag"),
    rclcpp::Parameter("serial_timeout_ms", 1000),
  });
  auto driver = std::make_shared<Ld19Node>(options);

  auto probe = std::make_shared<rclcpp::Node>("ld19_diag_probe");
  std::mutex diag_mutex;
  diagnostic_msgs::msg::DiagnosticStatus::SharedPtr latest;
  auto qos = rclcpp::QoS(rclcpp::KeepLast(10)).reliable().durability_volatile();
  auto sub = probe->create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics",
    qos,
    [&](diagnostic_msgs::msg::DiagnosticArray::SharedPtr msg) {
      for (const auto & status : msg->status) {
        if (status.name == kLidarDiagnosticName) {
          std::lock_guard<std::mutex> lock(diag_mutex);
          latest = std::make_shared<diagnostic_msgs::msg::DiagnosticStatus>(status);
        }
      }
    });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(driver);
  executor.add_node(probe);
  struct SpinnerGuard
  {
    rclcpp::executors::SingleThreadedExecutor * executor;
    std::thread thread;
    explicit SpinnerGuard(rclcpp::executors::SingleThreadedExecutor * exec)
    : executor(exec), thread([exec]() {exec->spin();})
    {
    }
    ~SpinnerGuard()
    {
      executor->cancel();
      if (thread.joinable()) {
        thread.join();
      }
    }
  } spinner(&executor);

  const auto wait_for_level = [&](uint8_t level, std::chrono::milliseconds timeout) {
      const auto deadline = std::chrono::steady_clock::now() + timeout;
      while (std::chrono::steady_clock::now() < deadline) {
        {
          std::lock_guard<std::mutex> lock(diag_mutex);
          if (latest && latest->level == level) {
            return true;
          }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
      }
      std::lock_guard<std::mutex> lock(diag_mutex);
      return latest && latest->level == level;
    };

  const auto wire = revolution_bytes(8);
  pty.write_all(wire);
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::OK, std::chrono::milliseconds(4000)));
  {
    std::lock_guard<std::mutex> lock(diag_mutex);
    ASSERT_TRUE(latest);
    EXPECT_EQ(latest->hardware_id, kLidarHardwareId);
    EXPECT_EQ(diagnostic_value(*latest, "serial_open"), "true");
    EXPECT_EQ(diagnostic_value(*latest, "scan_bins"), "450");
    EXPECT_FALSE(diagnostic_value(*latest, "scan_hz").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "valid_points").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "last_scan_age_ms").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "valid_packets").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "crc_errors").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "resync_bytes").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "reconnect_count").empty());
    EXPECT_FALSE(diagnostic_value(*latest, "timeout_count").empty());
  }

  pty.close_master();
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::ERROR, std::chrono::milliseconds(4000)));

  pty.reopen();
  std::this_thread::sleep_for(std::chrono::milliseconds(1000));
  pty.write_all(wire);
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::OK, std::chrono::milliseconds(5000)));
  {
    std::lock_guard<std::mutex> lock(diag_mutex);
    ASSERT_TRUE(latest);
    EXPECT_EQ(latest->hardware_id, kLidarHardwareId);
    EXPECT_EQ(latest->message, "lidar streaming");
    EXPECT_EQ(diagnostic_value(*latest, "reconnect_count"), "1");
  }

  // Keep streaming past one diagnostic period so a healthy reconnect cannot
  // fall back to a latched WARN.
  const auto hold_until =
    std::chrono::steady_clock::now() + std::chrono::milliseconds(2200);
  while (std::chrono::steady_clock::now() < hold_until) {
    pty.write_all(revolution_bytes(2));
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
  }
  {
    std::lock_guard<std::mutex> lock(diag_mutex);
    ASSERT_TRUE(latest);
    EXPECT_EQ(latest->level, diagnostic_msgs::msg::DiagnosticStatus::OK);
    EXPECT_EQ(diagnostic_value(*latest, "reconnect_count"), "1");
  }

  pty.close_master();
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::ERROR, std::chrono::milliseconds(4000)));

  pty.reopen();
  std::this_thread::sleep_for(std::chrono::milliseconds(1000));
  pty.write_all(wire);
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::OK, std::chrono::milliseconds(5000)));
  {
    std::lock_guard<std::mutex> lock(diag_mutex);
    ASSERT_TRUE(latest);
    EXPECT_EQ(latest->level, diagnostic_msgs::msg::DiagnosticStatus::OK);
    EXPECT_EQ(diagnostic_value(*latest, "reconnect_count"), "2");
  }

  driver->stop();
}

TEST(Ld19NodeTest, PtyDiagnosticsStayErrorWhileReconnectFails)
{
  RclcppGuard guard;
  PtyLink pty;

  rclcpp::NodeOptions options;
  options.parameter_overrides({
    rclcpp::Parameter("port_name", pty.path()),
    rclcpp::Parameter("topic_name", "scan_pty_diag_fail"),
    rclcpp::Parameter("serial_timeout_ms", 1000),
  });
  auto driver = std::make_shared<Ld19Node>(options);

  auto probe = std::make_shared<rclcpp::Node>("ld19_diag_fail_probe");
  std::mutex diag_mutex;
  diagnostic_msgs::msg::DiagnosticStatus::SharedPtr latest;
  auto qos = rclcpp::QoS(rclcpp::KeepLast(10)).reliable().durability_volatile();
  auto sub = probe->create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics",
    qos,
    [&](diagnostic_msgs::msg::DiagnosticArray::SharedPtr msg) {
      for (const auto & status : msg->status) {
        if (status.name == kLidarDiagnosticName) {
          std::lock_guard<std::mutex> lock(diag_mutex);
          latest = std::make_shared<diagnostic_msgs::msg::DiagnosticStatus>(status);
        }
      }
    });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(driver);
  executor.add_node(probe);
  struct SpinnerGuard
  {
    rclcpp::executors::SingleThreadedExecutor * executor;
    std::thread thread;
    explicit SpinnerGuard(rclcpp::executors::SingleThreadedExecutor * exec)
    : executor(exec), thread([exec]() {exec->spin();})
    {
    }
    ~SpinnerGuard()
    {
      executor->cancel();
      if (thread.joinable()) {
        thread.join();
      }
    }
  } spinner(&executor);

  const auto wait_for_level = [&](uint8_t level, std::chrono::milliseconds timeout) {
      const auto deadline = std::chrono::steady_clock::now() + timeout;
      while (std::chrono::steady_clock::now() < deadline) {
        {
          std::lock_guard<std::mutex> lock(diag_mutex);
          if (latest && latest->level == level) {
            return true;
          }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
      }
      std::lock_guard<std::mutex> lock(diag_mutex);
      return latest && latest->level == level;
    };

  const auto wire = revolution_bytes(8);
  pty.write_all(wire);
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::OK, std::chrono::milliseconds(4000)));

  pty.close_master();
  ASSERT_TRUE(wait_for_level(
      diagnostic_msgs::msg::DiagnosticStatus::ERROR, std::chrono::milliseconds(4000)));
  {
    std::lock_guard<std::mutex> lock(diag_mutex);
    ASSERT_TRUE(latest);
    EXPECT_EQ(diagnostic_value(*latest, "serial_open"), "false");
    EXPECT_EQ(diagnostic_value(*latest, "reconnect_count"), "0");
  }

  const auto hold_until =
    std::chrono::steady_clock::now() + std::chrono::milliseconds(2200);
  while (std::chrono::steady_clock::now() < hold_until) {
    {
      std::lock_guard<std::mutex> lock(diag_mutex);
      ASSERT_TRUE(latest);
      EXPECT_EQ(latest->level, diagnostic_msgs::msg::DiagnosticStatus::ERROR);
      EXPECT_EQ(diagnostic_value(*latest, "serial_open"), "false");
      EXPECT_EQ(diagnostic_value(*latest, "reconnect_count"), "0");
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
  }

  driver->stop();
}

TEST(Ld19NodeTest, MissingPortStartsReconnectLoop)
{
  RclcppGuard guard;
  rclcpp::NodeOptions options;
  options.parameter_overrides({
    rclcpp::Parameter("port_name", "/dev/nomad-ld19-missing"),
    rclcpp::Parameter("topic_name", "scan_missing"),
    rclcpp::Parameter("serial_timeout_ms", 1000),
  });
  std::shared_ptr<Ld19Node> driver;
  EXPECT_NO_THROW(driver = std::make_shared<Ld19Node>(options));
  ASSERT_TRUE(driver);

  auto probe = std::make_shared<rclcpp::Node>("ld19_missing_probe");
  std::mutex diag_mutex;
  diagnostic_msgs::msg::DiagnosticStatus::SharedPtr latest;
  auto qos = rclcpp::QoS(rclcpp::KeepLast(10)).reliable().durability_volatile();
  auto sub = probe->create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics",
    qos,
    [&](diagnostic_msgs::msg::DiagnosticArray::SharedPtr msg) {
      for (const auto & status : msg->status) {
        if (status.name == kLidarDiagnosticName) {
          std::lock_guard<std::mutex> lock(diag_mutex);
          latest = std::make_shared<diagnostic_msgs::msg::DiagnosticStatus>(status);
        }
      }
    });

  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(driver);
  executor.add_node(probe);
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(3);
  while (std::chrono::steady_clock::now() < deadline) {
    executor.spin_some();
    {
      std::lock_guard<std::mutex> lock(diag_mutex);
      if (latest && latest->level == diagnostic_msgs::msg::DiagnosticStatus::ERROR) {
        break;
      }
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
  }
  {
    std::lock_guard<std::mutex> lock(diag_mutex);
    ASSERT_TRUE(latest);
    EXPECT_EQ(latest->level, diagnostic_msgs::msg::DiagnosticStatus::ERROR);
  }
  driver->stop();
}

TEST(Ld19NodeTest, StopDuringReconnectDoesNotHang)
{
  RclcppGuard guard;
  PtyLink pty;

  rclcpp::NodeOptions options;
  options.parameter_overrides({
    rclcpp::Parameter("port_name", pty.path()),
    rclcpp::Parameter("topic_name", "scan_pty_stop"),
  });
  auto driver = std::make_shared<Ld19Node>(options);
  pty.close_master();
  std::this_thread::sleep_for(std::chrono::milliseconds(100));
  EXPECT_TRUE(rclcpp::ok());

  const auto stop_started = std::chrono::steady_clock::now();
  driver->stop();
  const auto stop_elapsed = std::chrono::steady_clock::now() - stop_started;
  EXPECT_LT(stop_elapsed, std::chrono::seconds(2));
}

}  // namespace nomad_ld19_driver
