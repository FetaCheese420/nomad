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

}  // namespace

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
    throw std::runtime_error(serial_error);
  }

  scan_pub_ = this->create_publisher<sensor_msgs::msg::LaserScan>(
    topic_name_, rclcpp::SensorDataQoS());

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
}

void Ld19Node::publish_scan(const CompletedScan & scan)
{
  sensor_msgs::msg::LaserScan msg;
  const rclcpp::Time now = this->now();
  const double stamp_seconds = first_ray_stamp_seconds(
    now.seconds(), static_cast<double>(scan.scan_time));
  msg.header.stamp = rclcpp::Time(
    static_cast<int64_t>(std::llround(stamp_seconds * 1.0e9)),
    now.get_clock_type());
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
      parser_.reset();
      accumulator_->reset();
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
      parser_.reset();
      accumulator_->reset();
      last_scan_time = std::chrono::steady_clock::now();
      continue;
    }

    if (bytes_read > 0) {
      packets.clear();
      parser_.feed(chunk.data(), static_cast<std::size_t>(bytes_read), &packets);
      for (const Ld19Packet & packet : packets) {
        scans.clear();
        accumulator_->add_packet(packet, &scans);
        for (const CompletedScan & scan : scans) {
          publish_scan(scan);
          last_scan_time = std::chrono::steady_clock::now();
        }
      }
    }

    const auto now = std::chrono::steady_clock::now();
    if ((now - last_scan_time) >= timeout_duration) {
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
