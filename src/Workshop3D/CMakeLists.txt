cmake_minimum_required(VERSION 3.21)

# Workshop3D Module
# Provides 3D CAD part library, assembly management, and visualization

set(SZM_WORKSHOP3D_SOURCES
    PartLibrary.hpp
    PartLibrary.cpp
    AssemblyManager.hpp
    AssemblyManager.cpp
    CADImporter.hpp
    CADImporter.cpp
    WorkshopRasterizer.hpp
    WorkshopMeshRender.hpp
    WorkshopSceneSync.hpp
    WorkshopSceneSync.cpp
    WorkshopManager.hpp
    WorkshopManager.cpp
    WorkshopPanels.hpp
    WorkshopPanels.cpp
    ComponentBrowserPanel.hpp
    ComponentBrowserPanel.cpp
    ComponentWeightTablePanel.hpp
    ComponentWeightTablePanel.cpp
    AttachmentPanel.hpp
    AttachmentPanel.cpp
    AttachmentRenderer.hpp
    AttachmentRenderer.cpp
)

# Create Workshop3D module library
add_library(SZM_Workshop3D_Module OBJECT ${SZM_WORKSHOP3D_SOURCES})

target_include_directories(SZM_Workshop3D_Module 
    PUBLIC
        ${CMAKE_SOURCE_DIR}/src
)

# Link dependencies
target_link_libraries(SZM_Workshop3D_Module 
    PUBLIC
        SZM_CAD_Module
        SZM_Assembly_Module
        DataCore_SceneGraph
        SZM_FEA_Module
        SZM_Geometry_Module
        SZM_Graphics_Module
        SZM_Simulation_Module
        SZM_UI_Module
)

# Enable C++20
set_target_properties(SZM_Workshop3D_Module PROPERTIES
    CXX_STANDARD 20
    CXX_STANDARD_REQUIRED ON
)

# Compiler warnings
if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(SZM_Workshop3D_Module PRIVATE -Wall -Wextra -Wpedantic)
elseif(CMAKE_CXX_COMPILER_ID MATCHES "MSVC")
    target_compile_options(SZM_Workshop3D_Module PRIVATE /W4)
endif()

message(STATUS "[Workshop3D] Module configured")

if(BUILD_TESTING)
    add_executable(test_workshop_scene_sync ${CMAKE_SOURCE_DIR}/tests/test_workshop_scene_sync.cpp)
    target_link_libraries(test_workshop_scene_sync PRIVATE SZM_Workshop3D_Module)
    add_test(NAME workshop_scene_sync COMMAND test_workshop_scene_sync)
    # Manual smoke test: requires a running bridge and a 10 mm drilled STEP block.
    add_executable(test_workshop_cad_live ${CMAKE_SOURCE_DIR}/tests/test_workshop_cad_live.cpp)
    target_link_libraries(test_workshop_cad_live PRIVATE SZM_Workshop3D_Module)
    add_executable(test_workshop_rasterizer ${CMAKE_SOURCE_DIR}/tests/test_workshop_rasterizer.cpp)
    target_include_directories(test_workshop_rasterizer PRIVATE ${CMAKE_SOURCE_DIR}/src)
    target_compile_features(test_workshop_rasterizer PRIVATE cxx_std_20)
    add_test(NAME workshop_rasterizer COMMAND test_workshop_rasterizer)
    add_executable(test_workshop_mesh_render ${CMAKE_SOURCE_DIR}/tests/test_workshop_mesh_render.cpp)
    target_include_directories(test_workshop_mesh_render PRIVATE ${CMAKE_SOURCE_DIR}/src)
    target_link_libraries(test_workshop_mesh_render PRIVATE entt)
    target_compile_features(test_workshop_mesh_render PRIVATE cxx_std_20)
    add_test(NAME workshop_mesh_render COMMAND test_workshop_mesh_render)
endif()
