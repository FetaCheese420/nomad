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

#ifndef NOMAD_LD19_DRIVER__SERIAL_PORT_HPP_
#define NOMAD_LD19_DRIVER__SERIAL_PORT_HPP_

#include <sys/types.h>

#include <cstddef>
#include <cstdint>
#include <string>

namespace nomad_ld19_driver
{

class SerialPort
{
public:
  SerialPort() = default;
  ~SerialPort();

  SerialPort(const SerialPort &) = delete;
  SerialPort & operator=(const SerialPort &) = delete;

  bool open(const std::string & device, int baudrate, std::string * error);
  void close();
  bool is_open() const {return fd_ >= 0;}

  // Returns bytes read (>0), 0 on timeout/EINTR, or -1 on disconnect/error.
  ssize_t read_some(
    uint8_t * buffer,
    std::size_t max_bytes,
    int timeout_ms,
    std::string * error);

private:
  int fd_ = -1;
};

}  // namespace nomad_ld19_driver

#endif  // NOMAD_LD19_DRIVER__SERIAL_PORT_HPP_
