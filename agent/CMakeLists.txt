cmake_minimum_required(VERSION 3.20)
project(pacer_agent CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
add_compile_options(-Wall -Wextra -Werror)

option(SANITIZE "Build with address and undefined-behaviour checks" OFF)
if(SANITIZE)
  add_compile_options(-fsanitize=address,undefined -fno-sanitize-recover=all)
  add_link_options(-fsanitize=address,undefined)
else()
  add_link_options(-static-libstdc++ -static-libgcc)
endif()

add_library(common src/net.cpp src/pressure.cpp)
target_include_directories(common PUBLIC src)

add_executable(agent src/agent.cpp)
target_link_libraries(agent common)

add_executable(worker ../real/worker.cpp)
target_link_libraries(worker common)

enable_testing()
add_executable(agent_test tests/agent_test.cpp)
target_link_libraries(agent_test common)
add_test(NAME agent_test COMMAND agent_test $<TARGET_FILE:agent>)
