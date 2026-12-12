# Standalone configure for the assignment-018 world-frame bounds check.
#
# The full repository configure pulls the whole app (nlohmann/json, cpp-httplib,
# X11, Eigen, GL). The bounds measurement is header-only — it needs only
# `src/Geometry/AABB.hpp` and `src/Assembly/WorldBounds.hpp` — so this file
# builds exactly that test with no network fetch and no system graphics stack.
# CI and reviewers who have the full stack can also run the same test through
# the root CMakeLists target `test_assembly_world_bounds`.
cmake_minimum_required(VERSION 3.21)
project(szm_assembly_bounds_018 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(NOT SZM_SOURCE_DIR)
    get_filename_component(SZM_SOURCE_DIR "${CMAKE_CURRENT_LIST_DIR}/../.." ABSOLUTE)
endif()

add_executable(test_assembly_world_bounds
    "${CMAKE_CURRENT_LIST_DIR}/../test_assembly_world_bounds.cpp")
target_include_directories(test_assembly_world_bounds PRIVATE "${SZM_SOURCE_DIR}/src")

enable_testing()
add_test(NAME test_assembly_world_bounds COMMAND test_assembly_world_bounds)
