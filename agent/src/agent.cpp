// Reports a machine's pressure stalls at a fixed interval, as JSON lines over TCP.
//
// usage: agent HOST PORT MACHINE [INTERVAL_MS] [PRESSURE_DIRECTORY]

#include <algorithm>
#include <cctype>
#include <chrono>
#include <iostream>
#include <random>
#include <string>

#include "net.hpp"
#include "pressure.hpp"

using std::chrono::milliseconds;
using Clock = std::chrono::steady_clock;

namespace {
constexpr milliseconds kFirstRetry{100};
constexpr milliseconds kLongestRetry{5000};

bool is_plain_name(const std::string& name) {
  // Names go into JSON unescaped, so allow only characters that are safe there.
  return !name.empty() && std::all_of(name.begin(), name.end(), [](unsigned char c) {
    return std::isalnum(c) || c == '-' || c == '_' || c == '.';
  });
}

void run(const std::string& host, const std::string& port, const std::string& machine,
         milliseconds interval, const std::string& directory) {
  const StopSignal stop;
  Pressure before = read_pressure(directory);  // fails at once if the kernel lacks PSI
  Clock::time_point read_at = Clock::now();
  Connection connection;
  milliseconds retry = kFirstRetry;
  std::minstd_rand random{std::random_device{}()};

  while (true) {
    if (!connection.is_open() && !connection.open(host, port, stop)) {
      // A random part keeps a whole fleet from reconnecting at the same moment.
      const milliseconds jitter{std::uniform_int_distribution<int>(
          0, static_cast<int>(retry.count() / 2))(random)};
      if (stop.wait(retry + jitter)) return;
      retry = std::min(retry * 2, kLongestRetry);
      continue;
    }
    if (stop.wait(interval)) return;
    const Pressure now = read_pressure(directory);
    const Clock::time_point time = Clock::now();
    const auto elapsed = std::chrono::duration_cast<std::chrono::microseconds>(time - read_at);
    // After a failed send, the next reading covers the gap, so no stall time is lost.
    if (connection.send_all(
            to_json(machine, static_cast<uint64_t>(elapsed.count()), before, now))) {
      before = now;
      read_at = time;
      retry = kFirstRetry;
    }
  }
}
}  // namespace

int main(int argc, char** argv) {
  if (argc < 4 || argc > 6) {
    std::cerr << "usage: agent HOST PORT MACHINE [INTERVAL_MS] [PRESSURE_DIRECTORY]\n";
    return 2;
  }
  try {
    const std::string machine = argv[3];
    const int interval = argc > 4 ? std::stoi(argv[4]) : 1000;
    if (!is_plain_name(machine) || interval <= 0) throw std::invalid_argument("bad argument");
    run(argv[1], argv[2], machine, milliseconds(interval), argc > 5 ? argv[5] : "/sys/fs/cgroup");
  } catch (const std::exception& error) {
    std::cerr << "agent: " << error.what() << "\n";
    return 1;
  }
}
