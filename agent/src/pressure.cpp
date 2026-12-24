#include "pressure.hpp"

#include <charconv>
#include <fstream>
#include <sstream>
#include <stdexcept>

std::optional<uint64_t> parse_some_total(const std::string& text) {
  std::istringstream lines(text);
  std::string line;
  while (std::getline(lines, line)) {
    if (line.rfind("some ", 0) != 0) continue;
    const std::string key = " total=";
    const size_t at = line.find(key);
    if (at == std::string::npos) return std::nullopt;
    const char* first = line.data() + at + key.size();
    const char* last = line.data() + line.size();
    uint64_t total = 0;
    const auto [end, error] = std::from_chars(first, last, total);
    if (error != std::errc() || end != last) return std::nullopt;
    return total;
  }
  return std::nullopt;
}

namespace {
uint64_t read_total(const std::string& directory, const std::string& resource) {
  for (const std::string& path :
       {directory + "/" + resource + ".pressure", directory + "/" + resource}) {
    std::ifstream file(path);
    std::ostringstream text;
    // Some kernels list the file but refuse to read it, so check the read as well.
    if (!file || !(text << file.rdbuf())) continue;
    if (const auto total = parse_some_total(text.str())) return *total;
  }
  throw std::runtime_error("no usable " + resource + " pressure data in " + directory +
                           ". The kernel needs CONFIG_PSI, and may need psi=1 at boot.");
}
}  // namespace

Pressure read_pressure(const std::string& directory) {
  return {read_total(directory, "cpu"), read_total(directory, "memory"),
          read_total(directory, "io")};
}

std::string to_json(const std::string& machine, uint64_t interval_us, const Pressure& before,
                    const Pressure& now) {
  std::ostringstream out;
  out << "{\"machine\":\"" << machine << "\",\"interval_us\":" << interval_us
      << ",\"cpu_us\":" << now.cpu - before.cpu << ",\"memory_us\":" << now.memory - before.memory
      << ",\"io_us\":" << now.io - before.io << "}\n";
  return out.str();
}
