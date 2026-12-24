// Reads Linux pressure stall information (PSI): how long work spent waiting.
#pragma once

#include <cstdint>
#include <optional>
#include <string>

// Microseconds in which at least one task was stalled. The kernel only counts up.
struct Pressure {
  uint64_t cpu = 0;
  uint64_t memory = 0;
  uint64_t io = 0;
};

// Finds the total on the "some" line of a pressure file.
std::optional<uint64_t> parse_some_total(const std::string& text);

// Reads {cpu,memory,io}.pressure from a cgroup directory, or {cpu,memory,io} from
// /proc/pressure. Throws a clear message if the kernel does not provide them.
Pressure read_pressure(const std::string& directory);

// One reading as a line of JSON, holding the stalls since the previous reading.
std::string to_json(const std::string& machine, uint64_t interval_us, const Pressure& before,
                    const Pressure& now);
