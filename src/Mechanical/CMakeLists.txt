# SZM Forge — Mechanical part / port / catalogue contract (Roadmap Plan 03, 03A).
#
# Isolated subset: no CAD kernel, ECS or solver dependency. Only the
# port/compatibility contract, the catalogue library and its JSON loader.
# The assembly layer (Joints, PortMates, PlacementHistory, Snap, Bom,
# Kinematics, Persistence) is intentionally NOT ported here.

add_library(SZM_Mechanical_Library STATIC
    Ports.cpp
    Compatibility.cpp
    Library.cpp
    Json.cpp
)

target_include_directories(SZM_Mechanical_Library PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/..      # resolves includes as "Mechanical/Ports.hpp"
    ${CMAKE_SOURCE_DIR}/src
)

target_link_libraries(SZM_Mechanical_Library PUBLIC nlohmann_json::nlohmann_json)
target_compile_features(SZM_Mechanical_Library PUBLIC cxx_std_20)
