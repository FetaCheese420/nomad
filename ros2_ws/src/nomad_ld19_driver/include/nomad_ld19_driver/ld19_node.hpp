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

#ifndef NOMAD_LD19_DRIVER__LD19_NODE_HPP_
#define NOMAD_LD19_DRIVER__LD19_NODE_HPP_

#include <atomic>
#include <memory>
#include <string>
#include <thread>

#include "nomad_ld19_driver/ld19_protocol.hpp"
#include "nomad_ld19_driver/serial_port.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace nomad_ld19_driver
{

class Ld19Node : public rclcpp::Node
{
public:
  explicit Ld19Node(const rclcpp::NodeOptions & options = rclcpp::NodeOptions());
  ~Ld19Node() override;

  void stop();

private:
  void publish_scan(const CompletedScan & scan);
  void reader_loop();
  bool wait_for_reconnect();
  void sleep_interruptible_ms(int duration_ms);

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

#endif  // NOMAD_LD19_DRIVER__LD19_NODE_HPP_
