// A small TCP client whose waits all end early when the process is told to stop.
#pragma once

#include <chrono>
#include <string>

// Turns SIGTERM and SIGINT into something poll() can wait for.
class StopSignal {
 public:
  StopSignal();
  ~StopSignal();
  StopSignal(const StopSignal&) = delete;
  StopSignal& operator=(const StopSignal&) = delete;

  // Sleeps for the given time. Returns true if the process should stop.
  bool wait(std::chrono::milliseconds time) const;
  int fd() const { return fd_; }

 private:
  int fd_;
};

class Connection {
 public:
  Connection() = default;
  ~Connection() { close(); }
  Connection(const Connection&) = delete;
  Connection& operator=(const Connection&) = delete;

  // Makes one attempt to connect. Returns false on failure or a stop signal.
  bool open(const std::string& host, const std::string& port, const StopSignal& stop);
  // Sends all of the text. On failure the connection is closed.
  bool send_all(const std::string& text);
  // Reads up to the next newline, which is dropped. False once closed or stopped.
  bool read_line(std::string& line, const StopSignal& stop);
  void close();
  bool is_open() const { return fd_ >= 0; }

 private:
  int fd_ = -1;
  std::string buffer_;
};
