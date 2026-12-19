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

#include "nomad_ld19_driver/serial_port.hpp"

#include <fcntl.h>
#include <poll.h>
#include <termios.h>
#include <unistd.h>

#include <cerrno>
#include <cstring>
#include <string>

namespace nomad_ld19_driver
{

namespace
{

bool baudrate_to_speed(int baudrate, speed_t * speed)
{
  switch (baudrate) {
    case 9600:
      *speed = B9600;
      return true;
    case 19200:
      *speed = B19200;
      return true;
    case 38400:
      *speed = B38400;
      return true;
    case 57600:
      *speed = B57600;
      return true;
    case 115200:
      *speed = B115200;
      return true;
    case 230400:
      *speed = B230400;
      return true;
#ifdef B460800
    case 460800:
      *speed = B460800;
      return true;
#endif
#ifdef B921600
    case 921600:
      *speed = B921600;
      return true;
#endif
    default:
      return false;
  }
}

std::string errno_message(const std::string & prefix, int err)
{
  char buf[256];
#if defined(_GNU_SOURCE) && !defined(__APPLE__)
  const char * msg = ::strerror_r(err, buf, sizeof(buf));
  return prefix + ": " + (msg != nullptr ? msg : "unknown error");
#else
  if (::strerror_r(err, buf, sizeof(buf)) == 0) {
    return prefix + ": " + buf;
  }
  return prefix + ": errno " + std::to_string(err);
#endif
}

}  // namespace

SerialPort::~SerialPort()
{
  close();
}

bool SerialPort::open(const std::string & device, int baudrate, std::string * error)
{
  close();

  if (device.empty()) {
    if (error != nullptr) {
      *error = "serial device path is empty";
    }
    return false;
  }

  speed_t speed = B0;
  if (!baudrate_to_speed(baudrate, &speed)) {
    if (error != nullptr) {
      *error = "unsupported serial baudrate: " + std::to_string(baudrate);
    }
    return false;
  }

  int fd = ::open(device.c_str(), O_RDWR | O_NOCTTY | O_NONBLOCK);
  if (fd < 0 && errno == EACCES) {
    fd = ::open(device.c_str(), O_RDONLY | O_NOCTTY | O_NONBLOCK);
  }
  if (fd < 0) {
    if (error != nullptr) {
      *error = errno_message("failed to open " + device, errno);
    }
    return false;
  }

  struct termios tty;
  std::memset(&tty, 0, sizeof(tty));
  if (::tcgetattr(fd, &tty) != 0) {
    const int err = errno;
    ::close(fd);
    if (error != nullptr) {
      *error = errno_message("tcgetattr failed on " + device, err);
    }
    return false;
  }

  ::cfmakeraw(&tty);
  tty.c_cflag |= static_cast<tcflag_t>(CLOCAL | CREAD);
  tty.c_cflag &= ~static_cast<tcflag_t>(CSIZE | PARENB | CSTOPB);
  tty.c_cflag |= static_cast<tcflag_t>(CS8);
#ifdef CRTSCTS
  tty.c_cflag &= ~static_cast<tcflag_t>(CRTSCTS);
#endif
  tty.c_cc[VMIN] = 0;
  tty.c_cc[VTIME] = 0;

  if (::cfsetispeed(&tty, speed) != 0 || ::cfsetospeed(&tty, speed) != 0) {
    const int err = errno;
    ::close(fd);
    if (error != nullptr) {
      *error = errno_message("failed to set baudrate on " + device, err);
    }
    return false;
  }

  if (::tcsetattr(fd, TCSANOW, &tty) != 0) {
    const int err = errno;
    ::close(fd);
    if (error != nullptr) {
      *error = errno_message("tcsetattr failed on " + device, err);
    }
    return false;
  }

  ::tcflush(fd, TCIFLUSH);
  fd_ = fd;
  return true;
}

void SerialPort::close()
{
  if (fd_ >= 0) {
    ::close(fd_);
    fd_ = -1;
  }
}

ssize_t SerialPort::read_some(
  uint8_t * buffer,
  std::size_t max_bytes,
  int timeout_ms,
  std::string * error)
{
  if (fd_ < 0 || buffer == nullptr || max_bytes == 0U) {
    if (error != nullptr) {
      *error = "serial port is not open";
    }
    return -1;
  }

  struct pollfd pfd;
  pfd.fd = fd_;
  pfd.events = POLLIN;
  pfd.revents = 0;

  const int ready = ::poll(&pfd, 1, timeout_ms);
  if (ready < 0) {
    if (errno == EINTR) {
      return 0;
    }
    if (error != nullptr) {
      *error = errno_message("poll failed on serial port", errno);
    }
    return -1;
  }
  if (ready == 0) {
    return 0;
  }
  if ((pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) != 0) {
    if (error != nullptr) {
      *error = "serial port disconnected or hung up";
    }
    return -1;
  }

  const ssize_t n = ::read(fd_, buffer, max_bytes);
  if (n < 0) {
    if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) {
      return 0;
    }
    if (error != nullptr) {
      *error = errno_message("read failed on serial port", errno);
    }
    return -1;
  }
  if (n == 0) {
    if (error != nullptr) {
      *error = "serial port returned EOF";
    }
    return -1;
  }
  return n;
}

}  // namespace nomad_ld19_driver
