// Tests the parsing, then the real agent process against a local server.

#include <arpa/inet.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

#include <chrono>
#include <csignal>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

#include "pressure.hpp"

#define CHECK(condition)                                                        \
  do {                                                                          \
    if (!(condition)) {                                                         \
      std::cerr << "line " << __LINE__ << ": failed: " << #condition << "\n"; \
      std::exit(1);                                                             \
    }                                                                           \
  } while (false)

namespace {
const std::string kSample =
    "some avg10=1.50 avg60=0.00 avg300=0.00 total=356656\n"
    "full avg10=0.00 avg60=0.00 avg300=0.00 total=12\n";

void test_parsing() {
  CHECK(parse_some_total(kSample) == 356656u);
  CHECK(parse_some_total("some avg10=0.00 total=18446744073709551615\n") == UINT64_MAX);
  CHECK(!parse_some_total(""));
  CHECK(!parse_some_total("full avg10=0.00 total=12\n"));
  CHECK(!parse_some_total("some avg10=0.00\n"));
  CHECK(!parse_some_total("some avg10=0.00 total=\n"));
  CHECK(!parse_some_total("some avg10=0.00 total=12x\n"));
  CHECK(to_json("m1", 1000, {5, 6, 7}, {15, 6, 9}) ==
        "{\"machine\":\"m1\",\"interval_us\":1000,\"cpu_us\":10,\"memory_us\":0,\"io_us\":2}\n");
}

void write_pressure(const std::string& directory, const std::string& text) {
  for (const char* name : {"cpu", "memory", "io"}) {
    std::ofstream(directory + "/" + name + ".pressure") << text;
  }
}

pid_t start_agent(const std::string& path, int port, const std::string& directory) {
  const pid_t child = fork();
  CHECK(child >= 0);
  if (child == 0) {
    execl(path.c_str(), "agent", "127.0.0.1", std::to_string(port).c_str(), "m1", "20",
          directory.c_str(), nullptr);
    _exit(127);
  }
  return child;
}

int exit_code(pid_t child) {
  int status = 0;
  CHECK(waitpid(child, &status, 0) == child);
  return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
}

int accept_within(int listener, int milliseconds) {
  pollfd p{listener, POLLIN, 0};
  CHECK(poll(&p, 1, milliseconds) == 1);
  return accept(listener, nullptr, nullptr);
}

std::string read_some(int fd) {
  char chunk[1024];
  const ssize_t n = recv(fd, chunk, sizeof chunk, 0);
  CHECK(n > 0);
  return std::string(chunk, static_cast<size_t>(n));
}

void test_process(const std::string& agent) {
  char name[] = "/tmp/pressure-XXXXXX";
  const std::string directory = mkdtemp(name);

  // Without pressure files it must fail loudly, never report zeros.
  CHECK(exit_code(start_agent(agent, 1, directory)) == 1);

  write_pressure(directory, kSample);
  const int listener = socket(AF_INET, SOCK_STREAM, 0);
  sockaddr_in address{};
  address.sin_family = AF_INET;
  address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  socklen_t size = sizeof address;
  CHECK(bind(listener, reinterpret_cast<sockaddr*>(&address), size) == 0);
  CHECK(getsockname(listener, reinterpret_cast<sockaddr*>(&address), &size) == 0);
  CHECK(listen(listener, 1) == 0);

  const pid_t child = start_agent(agent, ntohs(address.sin_port), directory);
  int peer = accept_within(listener, 5000);
  CHECK(read_some(peer).rfind("{\"machine\":\"m1\",\"interval_us\":", 0) == 0);

  // It must come back after losing the server, and stop cleanly when asked.
  close(peer);
  peer = accept_within(listener, 5000);
  CHECK(!read_some(peer).empty());
  const auto asked = std::chrono::steady_clock::now();
  kill(child, SIGTERM);
  CHECK(exit_code(child) == 0);
  CHECK(std::chrono::steady_clock::now() - asked < std::chrono::seconds(1));
  close(peer);

  // It must also stop promptly while waiting to retry a server that is not there.
  close(listener);
  const pid_t lonely = start_agent(agent, ntohs(address.sin_port), directory);
  usleep(700'000);
  kill(lonely, SIGTERM);
  CHECK(exit_code(lonely) == 0);
  std::filesystem::remove_all(directory);
}
}  // namespace

int main(int argc, char** argv) {
  CHECK(argc == 2);
  test_parsing();
  test_process(argv[1]);
  std::cout << "all agent tests passed\n";
}
