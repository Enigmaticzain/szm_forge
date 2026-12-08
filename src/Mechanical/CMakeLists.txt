# SZM Forge — Mechanical component library & attachment contracts (Roadmap Plan 03, 03A)
#
# No CAD kernel, ECS or solver dependency: this module is the contract layer
# that Plan 03B (snapping/joints) and Plan 10 (gearbox acceptance) consume.
# nlohmann_json is provided by the top-level CMakeLists FetchContent block.

add_library(SZM_Mechanical_Library STATIC
    Ports.cpp
    Compatibility.cpp
    Library.cpp
    Json.cpp
)

target_include_directories(SZM_Mechanical_Library PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/..      # so includes resolve as "Mechanical/Ports.hpp"
    ${CMAKE_SOURCE_DIR}/src
)

target_link_libraries(SZM_Mechanical_Library PUBLIC nlohmann_json::nlohmann_json)
target_compile_features(SZM_Mechanical_Library PUBLIC cxx_std_20)

# ---------------------------------------------------------------------------
#  Plan 03B — assembly-level layer (snapping, joints, placement history)
# ---------------------------------------------------------------------------
# These sources need a linear algebra backend (Eigen) because they build mate
# Jacobians and run rank-revealing decompositions. They are kept in a separate
# target so `SZM_Mechanical_Library` stays Eigen-free and usable from code that
# only needs the port/compatibility contract.
if(TARGET Eigen3::Eigen)
    add_library(SZM_Mechanical_Assembly STATIC
        Snap.cpp
        Joints.cpp
        PortMates.cpp
        PlacementHistory.cpp
    )

    target_include_directories(SZM_Mechanical_Assembly PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/..
        ${CMAKE_SOURCE_DIR}/src
    )

    target_link_libraries(SZM_Mechanical_Assembly
        PUBLIC
            SZM_Mechanical_Library
            Eigen3::Eigen
    )
    target_compile_features(SZM_Mechanical_Assembly PUBLIC cxx_std_20)
endif()
