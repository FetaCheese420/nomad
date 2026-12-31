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

#include "nomad_ld19_driver/ld19_node.hpp"

#include <chrono>
#include <cmath>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "nomad_ld19_driver/ld19_diagnostics.hpp"
#include "nomad_ld19_driver/ld19_protocol.hpp"
#include "nomad_ld19_driver/serial_port.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace nomad_ld19_driver
{

namespace
{

constexpr int kPollSliceMs = 50;
constexpr std::size_t kReadChunkBytes = 512U;
constexpr int kMinTimeoutMs = 100;
constexpr int kMaxTimeoutMs = 30000;
constexpr int kReconnectIntervalMs = 500;

rclcpp::QoS diagnostics_qos()
{
  return rclcpp::QoS(rclcpp::KeepLast(10)).reliable().durability_volatile();
}

diagnostic_msgs::msg::KeyValue kv(const std::string & key, const std::string & value)
{
  diagnostic_msgs::msg::KeyValue item;
  item.key = key;
  item.value = value;
  return item;
}

}  // namespace

int64_t Ld19Node::steady_now_ns()
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count();
}

Ld19Node::Ld19Node(const rclcpp::NodeOptions & options)
: Node("nomad_ld19_driver", options)
{
  port_name_ = this->declare_parameter<std::string>("port_name", "/dev/ld19");
  baudrate_ = static_cast<int>(this->declare_parameter<int64_t>("baudrate", 230400));
  frame_id_ = this->declare_parameter<std::string>("frame_id", "laser_frame");
  topic_name_ = this->declare_parameter<std::string>("topic_name", "scan");
  serial_timeout_ms_ = static_cast<int>(
    this->declare_parameter<int64_t>("serial_timeout_ms", 1000));

  ScanConfig config;
  config.scan_bins = static_cast<int>(this->declare_parameter<int64_t>("scan_bins", 450));
  scan_bins_ = config.scan_bins;
  config.range_min = static_cast<float>(this->declare_parameter<double>("range_min", 0.02));
  config.range_max = static_cast<float>(this->declare_parameter<double>("range_max", 12.0));
  config.counterclockwise = this->declare_parameter<bool>("counterclockwise", true);
  config.enable_angle_crop = this->declare_parameter<bool>("enable_angle_crop", false);
  config.angle_crop_min_deg = this->declare_parameter<double>("angle_crop_min_deg", 135.0);
  config.angle_crop_max_deg = this->declare_parameter<double>("angle_crop_max_deg", 225.0);

  if (port_name_.empty()) {
    throw std::invalid_argument("port_name must not be empty");
  }
  if (frame_id_.empty()) {
    throw std::invalid_argument("frame_id must not be empty");
  }
  if (topic_name_.empty()) {
    throw std::invalid_argument("topic_name must not be empty");
  }
  if (serial_timeout_ms_ < kMinTimeoutMs || serial_timeout_ms_ > kMaxTimeoutMs) {
    throw std::invalid_argument("serial_timeout_ms must be in [100, 30000]");
  }

  std::string config_error;
  if (!config.validate(&config_error)) {
    throw std::invalid_argument(config_error);
  }

  accumulator_ = std::make_unique<ScanAccumulator>(config);

  std::string serial_error;
  if (!serial_.open(port_name_, baudrate_, &serial_error)) {
    RCLCPP_ERROR(
      this->get_logger(),
      "LD19 serial open failed on %s: %s; retrying until the port appears",
      port_name_.c_str(),
      serial_error.c_str());
    serial_open_.store(false, std::memory_order_relaxed);
  } else {
    serial_open_.store(true, std::memory_order_relaxed);
    last_scan_steady_ns_.store(steady_now_ns(), std::memory_order_relaxed);
  }

  scan_pub_ = this->create_publisher<sensor_msgs::msg::LaserScan>(
    topic_name_, rclcpp::SensorDataQoS());
  diagnostics_pub_ = this->create_publisher<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics", diagnostics_qos());
  diagnostics_timer_ = this->create_wall_timer(
    std::chrono::seconds(1),
    [this]() {publish_diagnostics();});

  RCLCPP_INFO(
    this->get_logger(),
    "LD19 driver started on %s at %d baud (topic=%s, frame=%s, bins=%d, range=[%.2f, %.2f] m)",
    port_name_.c_str(),
    baudrate_,
    topic_name_.c_str(),
    frame_id_.c_str(),
    config.scan_bins,
    config.range_min,
    config.range_max);

  reader_thread_ = std::thread(&Ld19Node::reader_loop, this);
}

Ld19Node::~Ld19Node()
{
  stop();
}

void Ld19Node::stop()
{
  stop_requested_.store(true);
  if (reader_thread_.joinable()) {
    reader_thread_.join();
  }
  serial_.close();
  serial_open_.store(false, std::memory_order_relaxed);
}

void Ld19Node::publish_scan(const CompletedScan & scan)
{
  sensor_msgs::msg::LaserScan msg;
  const rclcpp::Time now = this->now();
  rclcpp::Time stamp = now;
  if (std::isfinite(scan.scan_time) && scan.scan_time > 0.0F) {
    const rclcpp::Duration scan_duration =
      rclcpp::Duration::from_seconds(static_cast<double>(scan.scan_time));
    if (now.nanoseconds() > scan_duration.nanoseconds()) {
      stamp = now - scan_duration;
    } else {
      stamp = rclcpp::Time(0, 0, now.get_clock_type());
    }
  }
  msg.header.stamp = stamp;
  msg.header.frame_id = frame_id_;
  msg.angle_min = scan.angle_min;
  msg.angle_max = scan.angle_max;
  msg.angle_increment = scan.angle_increment;
  msg.time_increment = scan.time_increment;
  msg.scan_time = scan.scan_time;
  msg.range_min = scan.range_min;
  msg.range_max = scan.range_max;
  msg.ranges = scan.ranges;
  msg.intensities = scan.intensities;
  scan_pub_->publish(msg);
}

void Ld19Node::note_parser_counters()
{
  valid_packets_.store(
    parser_valid_base_ + static_cast<uint64_t>(parser_.valid_packets()),
    std::memory_order_relaxed);
  crc_errors_.store(
    parser_crc_base_ + static_cast<uint64_t>(parser_.crc_errors()),
    std::memory_order_relaxed);
  resync_bytes_.store(
    parser_resync_base_ + static_cast<uint64_t>(parser_.resync_bytes()),
    std::memory_order_relaxed);
}

void Ld19Node::reset_stream_preserving_counters()
{
  parser_valid_base_ += static_cast<uint64_t>(parser_.valid_packets());
  parser_crc_base_ += static_cast<uint64_t>(parser_.crc_errors());
  parser_resync_base_ += static_cast<uint64_t>(parser_.resync_bytes());
  parser_.reset();
  accumulator_->reset();
  note_parser_counters();
}

LidarDiagnosticsSnapshot Ld19Node::snapshot_diagnostics() const
{
  LidarDiagnosticsSnapshot snapshot;
  snapshot.serial_open = serial_open_.load(std::memory_order_relaxed);
  snapshot.scan_hz = scan_hz_.load(std::memory_order_relaxed);
  snapshot.scan_bins = scan_bins_;
  snapshot.valid_points = valid_points_.load(std::memory_order_relaxed);
  const int64_t last_ns = last_scan_steady_ns_.load(std::memory_order_relaxed);
  const int64_t now_ns = steady_now_ns();
  snapshot.last_scan_age_ms = (now_ns > last_ns) ? ((now_ns - last_ns) / 1000000) : 0;
  snapshot.valid_packets = valid_packets_.load(std::memory_order_relaxed);
  snapshot.crc_errors = crc_errors_.load(std::memory_order_relaxed);
  snapshot.resync_bytes = resync_bytes_.load(std::memory_order_relaxed);
  snapshot.reconnect_count = reconnect_count_.load(std::memory_order_relaxed);
  snapshot.timeout_count = timeout_count_.load(std::memory_order_relaxed);
  return snapshot;
}

void Ld19Node::publish_diagnostics()
{
  const LidarDiagnosticsSnapshot snapshot = snapshot_diagnostics();
  const LidarDiagnosticsLevel evaluated = evaluate_lidar_diagnostics(
    snapshot, serial_timeout_ms_, last_published_crc_errors_);
  last_published_crc_errors_ = snapshot.crc_errors;

  diagnostic_msgs::msg::DiagnosticStatus status;
  status.level = evaluated.level;
  status.name = kLidarDiagnosticName;
  status.message = evaluated.message;
  status.hardware_id = kLidarHardwareId;
  status.values = {
    kv("serial_open", snapshot.serial_open ? "true" : "false"),
    kv("scan_hz", std::to_string(snapshot.scan_hz)),
    kv("scan_bins", std::to_string(snapshot.scan_bins)),
    kv("valid_points", std::to_string(snapshot.valid_points)),
    kv("last_scan_age_ms", std::to_string(snapshot.last_scan_age_ms)),
    kv("valid_packets", std::to_string(snapshot.valid_packets)),
    kv("crc_errors", std::to_string(snapshot.crc_errors)),
    kv("resync_bytes", std::to_string(snapshot.resync_bytes)),
    kv("reconnect_count", std::to_string(snapshot.reconnect_count)),
    kv("timeout_count", std::to_string(snapshot.timeout_count)),
  };

  diagnostic_msgs::msg::DiagnosticArray array;
  array.header.stamp = this->now();
  array.status.push_back(status);
  diagnostics_pub_->publish(array);
}

void Ld19Node::sleep_interruptible_ms(int duration_ms)
{
  int remaining_ms = duration_ms;
  while (remaining_ms > 0 && !stop_requested_.load() && rclcpp::ok()) {
    const int slice_ms = remaining_ms < kPollSliceMs ? remaining_ms : kPollSliceMs;
    std::this_thread::sleep_for(std::chrono::milliseconds(slice_ms));
    remaining_ms -= slice_ms;
  }
}

bool Ld19Node::wait_for_reconnect()
{
  while (!stop_requested_.load() && rclcpp::ok()) {
    std::string error;
    if (serial_.open(port_name_, baudrate_, &error)) {
      reset_stream_preserving_counters();
      serial_open_.store(true, std::memory_order_relaxed);
      reconnect_count_.fetch_add(1U, std::memory_order_relaxed);
      RCLCPP_INFO(
        this->get_logger(),
        "LD19 serial reconnected on %s",
        port_name_.c_str());
      return true;
    }
    RCLCPP_WARN_THROTTLE(
      this->get_logger(),
      *this->get_clock(),
      2000,
      "LD19 serial reopen failed on %s: %s; retrying every %d ms.",
      port_name_.c_str(),
      error.c_str(),
      kReconnectIntervalMs);
    sleep_interruptible_ms(kReconnectIntervalMs);
  }
  return false;
}

void Ld19Node::reader_loop()
{
  std::vector<uint8_t> chunk(kReadChunkBytes);
  std::vector<Ld19Packet> packets;
  std::vector<CompletedScan> scans;
  packets.reserve(32U);
  scans.reserve(4U);

  auto last_scan_time = std::chrono::steady_clock::now();
  const auto timeout_duration = std::chrono::milliseconds(serial_timeout_ms_);

  while (!stop_requested_.load() && rclcpp::ok()) {
    if (!serial_.is_open()) {
      serial_open_.store(false, std::memory_order_relaxed);
      if (!wait_for_reconnect()) {
        break;
      }
      last_scan_time = std::chrono::steady_clock::now();
      continue;
    }

    std::string error;
    const ssize_t bytes_read = serial_.read_some(
      chunk.data(), chunk.size(), kPollSliceMs, &error);

    if (bytes_read < 0) {
      if (stop_requested_.load() || !rclcpp::ok()) {
        break;
      }
      RCLCPP_WARN_THROTTLE(
        this->get_logger(),
        *this->get_clock(),
        2000,
        "LD19 serial disconnected on %s: %s; closing and retrying every %d ms.",
        port_name_.c_str(),
        error.c_str(),
        kReconnectIntervalMs);
      serial_.close();
      serial_open_.store(false, std::memory_order_relaxed);
      reset_stream_preserving_counters();
      last_scan_time = std::chrono::steady_clock::now();
      continue;
    }

    if (bytes_read > 0) {
      packets.clear();
      parser_.feed(chunk.data(), static_cast<std::size_t>(bytes_read), &packets);
      note_parser_counters();
      for (const Ld19Packet & packet : packets) {
        scans.clear();
        accumulator_->add_packet(packet, &scans);
        for (const CompletedScan & scan : scans) {
          publish_scan(scan);
          last_scan_time = std::chrono::steady_clock::now();
          last_scan_steady_ns_.store(steady_now_ns(), std::memory_order_relaxed);
          scan_hz_.store(scan.scan_frequency_hz, std::memory_order_relaxed);
          valid_points_.store(
            static_cast<uint64_t>(scan.valid_points), std::memory_order_relaxed);
          timeout_latched_ = false;
        }
      }
    }

    const auto now = std::chrono::steady_clock::now();
    if ((now - last_scan_time) >= timeout_duration) {
      if (!timeout_latched_) {
        timeout_count_.fetch_add(1U, std::memory_order_relaxed);
        timeout_latched_ = true;
      }
      RCLCPP_WARN_THROTTLE(
        this->get_logger(),
        *this->get_clock(),
        2000,
        "No complete LD19 scan received on %s for %d ms (valid_packets=%zu, crc_errors=%zu).",
        port_name_.c_str(),
        serial_timeout_ms_,
        parser_.valid_packets(),
        parser_.crc_errors());
    }
  }
}

}  // namespace nomad_ld19_driver
