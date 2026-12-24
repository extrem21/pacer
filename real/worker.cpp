// Runs jobs sent by the scheduler, one at a time, and reports how long each took.
//
// usage: worker HOST PORT MACHINE
//
// Receives "RUN <job id> <slices>" and answers "DONE <job id> <seconds>". A slice is
// a fixed amount of real work: arithmetic, touching memory, and a write to disk.

#include <fcntl.h>
#include <sys/mman.h>
#include <unistd.h>

#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

#include "net.hpp"

namespace {
constexpr int kArithmeticSteps = 2'000'000;
constexpr size_t kBlock = 16 * 1024;
constexpr off_t kFileSize = 1024 * 1024;
constexpr size_t kScratch = 256 * 1024;

class Work {
 public:
  Work() {
    // O_DIRECT skips the page cache, so every write really reaches the disk and
    // counts against the container's disk limit.
    file_ = open("/work.dat", O_RDWR | O_CREAT | O_DIRECT, 0600);
    if (file_ < 0 || posix_fallocate(file_, 0, kFileSize) != 0) {
      throw std::runtime_error("cannot create the work file");
    }
    if (posix_memalign(&block_, 4096, kBlock) != 0) throw std::bad_alloc();
  }
  ~Work() {
    close(file_);
    free(block_);
  }
  Work(const Work&) = delete;
  Work& operator=(const Work&) = delete;

  void slice() {
    for (int i = 0; i < kArithmeticSteps; ++i) {
      state_ ^= state_ << 13;
      state_ ^= state_ >> 7;
      state_ ^= state_ << 17;
    }
    // Fresh pages each time, so a container short of memory has to stall for them.
    void* fresh = mmap(nullptr, kScratch, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (fresh == MAP_FAILED) throw std::runtime_error("mmap failed");
    for (size_t i = 0; i < kScratch; i += 4096) {
      static_cast<volatile char*>(fresh)[i] = static_cast<char>(state_);
    }
    munmap(fresh, kScratch);

    static_cast<uint64_t*>(block_)[0] = state_;
    if (pwrite(file_, block_, kBlock, offset_) != static_cast<ssize_t>(kBlock)) {
      throw std::runtime_error("write failed");
    }
    offset_ = (offset_ + static_cast<off_t>(kBlock)) % kFileSize;
  }

 private:
  int file_ = -1;
  void* block_ = nullptr;
  off_t offset_ = 0;
  uint64_t state_ = 88172645463325252ull;
};
}  // namespace

int main(int argc, char** argv) {
  if (argc != 4) {
    std::cerr << "usage: worker HOST PORT MACHINE\n";
    return 2;
  }
  try {
    const StopSignal stop;
    Work work;
    Connection connection;
    while (true) {
      if (!connection.is_open()) {
        if (!connection.open(argv[1], argv[2], stop) ||
            !connection.send_all("HELLO " + std::string(argv[3]) + "\n")) {
          if (stop.wait(std::chrono::milliseconds(300))) return 0;
          continue;
        }
      }
      std::string line;
      if (!connection.read_line(line, stop)) {
        if (stop.wait(std::chrono::milliseconds(0))) return 0;
        connection.close();
        continue;
      }
      std::istringstream words(line);
      std::string command;
      long job = 0;
      int slices = 0;
      if (!(words >> command >> job >> slices) || command != "RUN") {
        throw std::runtime_error("unexpected message: " + line);
      }
      const auto start = std::chrono::steady_clock::now();
      for (int i = 0; i < slices; ++i) work.slice();
      const std::chrono::duration<double> took = std::chrono::steady_clock::now() - start;
      std::ostringstream reply;
      reply << "DONE " << job << " " << std::fixed << std::setprecision(6) << took.count() << "\n";
      connection.send_all(reply.str());
    }
  } catch (const std::exception& error) {
    std::cerr << "worker: " << error.what() << "\n";
    return 1;
  }
}
