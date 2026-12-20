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

#include <atomic>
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

}  // namespace

class Ld19Node : public rclcpp::Node
{
public:
  Ld19Node()
  : Node("nomad_ld19_driver")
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

  ~Ld19Node() override
  {
    stop();
  }

  void stop()
  {
    stop_requested_.store(true);
    if (reader_thread_.joinable()) {
      reader_thread_.join();
    }
    serial_.close();
  }

private:
  void publish_scan(const CompletedScan & scan)
  {
    sensor_msgs::msg::LaserScan msg;
    const rclcpp::Time now = this->now();
    rclcpp::Time stamp = now;
    if (std::isfinite(scan.scan_time) && scan.scan_time > 0.0f) {
      stamp = now - rclcpp::Duration::from_seconds(static_cast<double>(scan.scan_time));
    }
    if (stamp.nanoseconds() < 0) {
      stamp = rclcpp::Time(0, 0, now.get_clock_type());
    } else if (stamp > now) {
      stamp = now;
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

  void reader_loop()
  {
    std::vector<uint8_t> chunk(kReadChunkBytes);
    std::vector<Ld19Packet> packets;
    std::vector<CompletedScan> scans;
    packets.reserve(32U);
    scans.reserve(4U);

    auto last_scan_time = std::chrono::steady_clock::now();
    const auto timeout_duration = std::chrono::milliseconds(serial_timeout_ms_);

    while (!stop_requested_.load() && rclcpp::ok()) {
      std::string error;
      const ssize_t bytes_read = serial_.read_some(
        chunk.data(), chunk.size(), kPollSliceMs, &error);

      if (bytes_read < 0) {
        if (!stop_requested_.load()) {
          RCLCPP_ERROR(
            this->get_logger(),
            "LD19 serial read failed on %s: %s",
            port_name_.c_str(),
            error.c_str());
          rclcpp::shutdown();
        }
        break;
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

  std::string port_name_;
  int baudrate_ = 230400;
  std::string frame_id_;
  std::string topic_name_;
  int serial_timeout_ms_ = 1000;

  SerialPort serial_;
  PacketStreamParser parser_;
  std::unique_ptr<ScanAccumulator> accumulator_;
  rclcpp::Publisher<sensor_msgs::msg::LaserScan>::SharedPtr scan_pub_;
  std::atomic<bool> stop_requested_{false};
  std::thread reader_thread_;
};

}  // namespace nomad_ld19_driver

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  int exit_code = 0;
  try {
    auto node = std::make_shared<nomad_ld19_driver::Ld19Node>();
    rclcpp::spin(node);
    node->stop();
  } catch (const std::exception & exc) {
    RCLCPP_FATAL(
      rclcpp::get_logger("nomad_ld19_driver"),
      "LD19 driver failed: %s",
      exc.what());
    exit_code = 1;
  }
  if (rclcpp::ok()) {
    rclcpp::shutdown();
  }
  return exit_code;
}
