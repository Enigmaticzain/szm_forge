cmake_minimum_required(VERSION 3.21)
project(SZM_Forge VERSION 0.2.1 LANGUAGES CXX C)
include(CTest)

# ============================================================
#  Global C++20 Standard
# ============================================================
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# ============================================================
#  Build Mode
# ============================================================
option(
    SZM_BUILD_FULL_DESKTOP
    "Build full desktop stack (GLFW, Eigen, Graphics/UI/Core modules)"
    OFF
)

option(
    SZM_CHAIN_DESKTOP_AFTER_DEMO
    "In lightweight mode, launch desktop Application after terminal demo (requires full GUI deps in code path)"
    OFF
)

option(
    SZM_ENABLE_BULLET_BACKEND
    "Build and link Bullet backend from external_projects/bullet3"
    OFF
)

# ============================================================
#  Integration Options (from codes folder)
# ============================================================
option(
    SZM_ENABLE_THREEJS_INTEGRATION
    "Enable Three.js integration for web-based 3D visualization"
    ON
)

option(
    SZM_ENABLE_ENTT_ECS
    "Use EnTT Entity Component System for architecture"
    ON
)

option(
    SZM_ENABLE_FASTAPI_SERVER
    "Enable FastAPI-based REST simulation server"
    ON
)

option(
    SZM_BUILD_WEBUI
    "Build React-based web dashboard (requires Node.js + npm)"
    ON
)

option(
    SZM_BUILD_AI_SERVICE
    "Build Python AI service with PyTorch backend (requires Python 3.8+)"
    OFF
)

option(
    SZM_USE_REACT_WEBVIEW
    "Launch React dashboard from new ui/ in embedded webview (Theme 1 + Theme 2)"
    ON
)

# ============================================================
#  Platform Definitions
# ============================================================
if(WIN32)
    add_compile_definitions(SZM_PLATFORM_WINDOWS)
elseif(UNIX AND NOT APPLE)
    add_compile_definitions(SZM_PLATFORM_LINUX)
elseif(APPLE)
    add_compile_definitions(SZM_PLATFORM_MACOS)
endif()

# ============================================================
#  Compiler Warnings
# ============================================================
if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    add_compile_options(-Wall -Wextra -Wpedantic)
elseif(CMAKE_CXX_COMPILER_ID MATCHES "MSVC")
    add_compile_options(/W4)
    add_compile_definitions(_CRT_SECURE_NO_WARNINGS)
endif()

# ============================================================
#  Integrated External Libraries (from codes folder)
# ============================================================

# EnTT — Header-only Entity Component System (vendored under codes/entt-main,
# exposed through the external/entt symlink; see docs/ECS_INTEGRATION.md).
if(SZM_ENABLE_ENTT_ECS)
    set(ENTT_DIR "${CMAKE_SOURCE_DIR}/external/entt"
        CACHE PATH "EnTT root directory (contains single_include/entt/entt.hpp)")

    set(SZM_ENTT_INCLUDE_DIR "" CACHE INTERNAL "Resolved EnTT include directory")
    foreach(SZM_ENTT_CANDIDATE
        "${ENTT_DIR}/single_include"
        "${ENTT_DIR}"
        "${CMAKE_SOURCE_DIR}/codes/entt-main/single_include"
        "${CMAKE_SOURCE_DIR}/external/entt/single_include"
    )
        if(EXISTS "${SZM_ENTT_CANDIDATE}/entt/entt.hpp")
            set(SZM_ENTT_INCLUDE_DIR "${SZM_ENTT_CANDIDATE}")
            break()
        endif()
    endforeach()

    if(SZM_ENTT_INCLUDE_DIR)
        message(STATUS "EnTT found at ${SZM_ENTT_INCLUDE_DIR}")
        add_library(entt INTERFACE)
        add_library(EnTT::EnTT ALIAS entt)
        target_include_directories(entt INTERFACE ${SZM_ENTT_INCLUDE_DIR})
        target_compile_definitions(entt INTERFACE SZM_USE_ENTT=1)
    else()
        message(FATAL_ERROR
            "SZM_ENABLE_ENTT_ECS=ON but entt.hpp was not found. "
            "Expected ${ENTT_DIR}/single_include/entt/entt.hpp or "
            "${CMAKE_SOURCE_DIR}/codes/entt-main/single_include/entt/entt.hpp. "
            "Clone EnTT into external/entt or point ENTT_DIR at an existing checkout.")
    endif()
else()
    # The scene graph, simulation tick and inspector API all include
    # <entt/entt.hpp> unconditionally, so disabling EnTT cannot produce a
    # working build. Fail here instead of with a confusing "target entt not
    # found" later in the module setup.
    message(FATAL_ERROR
        "SZM_ENABLE_ENTT_ECS=OFF is not supported: src/Scene and the simulation "
        "pipeline require EnTT. Re-run with -DSZM_ENABLE_ENTT_ECS=ON.")
endif()

# Three.js — JavaScript library (included for reference)
if(SZM_ENABLE_THREEJS_INTEGRATION)
    set(THREEJS_DIR ${CMAKE_SOURCE_DIR}/external/three.js)
    if(EXISTS "${THREEJS_DIR}/build/three.min.js")
        message(STATUS "Three.js found at ${THREEJS_DIR}")
        add_compile_definitions(SZM_USE_THREEJS=1)
    else()
        message(WARNING "Three.js requested but not found at ${THREEJS_DIR}")
    endif()
endif()

# FastAPI — Python framework (referenced for Python service)
if(SZM_ENABLE_FASTAPI_SERVER)
    message(STATUS "FastAPI integration enabled for Python backend")
    add_compile_definitions(SZM_USE_FASTAPI=1)
endif()

# nlohmann/json — JSON library (required for AI module)
#
# Supply-chain controls (see docs/security/NATIVE_DEPENDENCY_POLICY.md):
#  * the URL is an immutable tag archive, not a mutable branch or release alias;
#  * URL_HASH pins the exact bytes CMake will unpack, so a replaced upstream
#    archive fails the configure step instead of silently entering the build.
# Recompute after an intentional upgrade:
#   curl -fsSL <url> | sha256sum
include(FetchContent)
FetchContent_Declare(
    nlohmann_json
    URL https://codeload.github.com/nlohmann/json/tar.gz/refs/tags/v3.11.3
    URL_HASH SHA256=0d8ef5af7f9794e3263480193c491549b2ba6cc74bb018906202ada498a79406
)
FetchContent_MakeAvailable(nlohmann_json)

# cpp-httplib - Header-only HTTP server for WebAPI/WebViewer
FetchContent_Declare(
    cpp_httplib
    URL https://github.com/yhirose/cpp-httplib/archive/refs/tags/v0.14.3.tar.gz
    URL_HASH SHA256=dcf6486d9030937636d8a4f820ca9531808fd7edb283893dddbaa05f99357e63
)
FetchContent_MakeAvailable(cpp_httplib)

# Eigen3 — Linear Algebra (Constraint Solver, Assembly & Math)
find_package(Eigen3 3.4 QUIET NO_MODULE)

if(SZM_BUILD_FULL_DESKTOP)

    if(SZM_ENABLE_BULLET_BACKEND)
        unset(SZM_BULLET_SOURCE_DIR)
        set(SZM_BULLET_CANDIDATE_DIRS
            ${CMAKE_SOURCE_DIR}/external_projects/bullet3
            ${CMAKE_SOURCE_DIR}/codes/code\ 4
            ${CMAKE_SOURCE_DIR}/code\ 4
        )
        foreach(SZM_BULLET_CANDIDATE ${SZM_BULLET_CANDIDATE_DIRS})
            if(EXISTS "${SZM_BULLET_CANDIDATE}/CMakeLists.txt")
                set(SZM_BULLET_SOURCE_DIR ${SZM_BULLET_CANDIDATE})
                break()
            endif()
        endforeach()

        if(SZM_BULLET_SOURCE_DIR)
            set(BUILD_CPU_DEMOS OFF CACHE BOOL "" FORCE)
            set(BUILD_BULLET2_DEMOS OFF CACHE BOOL "" FORCE)
            set(BUILD_OPENGL3_DEMOS OFF CACHE BOOL "" FORCE)
            set(BUILD_EXTRAS OFF CACHE BOOL "" FORCE)
            set(BUILD_UNIT_TESTS OFF CACHE BOOL "" FORCE)
            set(BUILD_BULLET3 OFF CACHE BOOL "" FORCE)
            set(BUILD_PYBULLET OFF CACHE BOOL "" FORCE)
            set(BUILD_ENET OFF CACHE BOOL "" FORCE)
            set(BUILD_CLSOCKET OFF CACHE BOOL "" FORCE)
            set(USE_GRAPHICAL_BENCHMARK OFF CACHE BOOL "" FORCE)
            set(INSTALL_LIBS OFF CACHE BOOL "" FORCE)
            add_subdirectory(
                ${SZM_BULLET_SOURCE_DIR}
                ${CMAKE_BINARY_DIR}/bullet3
                EXCLUDE_FROM_ALL
            )
            message(STATUS "Bullet backend enabled from ${SZM_BULLET_SOURCE_DIR}")
        else()
            message(WARNING "SZM_ENABLE_BULLET_BACKEND=ON, but no Bullet source bundle was found in external_projects/bullet3, codes/code 4, or code 4.")
        endif()
    endif()

    # ========================================================
    #  External Dependencies (full desktop mode)
    # ========================================================
    # Build GLFW 3.3 from source (avoids system version mismatch)
    set(GLFW_BUILD_DOCS OFF CACHE BOOL "" FORCE)
    set(GLFW_BUILD_TESTS OFF CACHE BOOL "" FORCE)
    set(GLFW_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
    set(GLFW_INSTALL OFF CACHE BOOL "" FORCE)
    add_subdirectory(${CMAKE_SOURCE_DIR}/external/glfw EXCLUDE_FROM_ALL)

    # OpenGL
    find_package(OpenGL REQUIRED)

    # GLAD — OpenGL function loader
    set(GLAD_DIR ${CMAKE_SOURCE_DIR}/external/glad)
    add_library(glad STATIC ${GLAD_DIR}/src/gl.c)
    target_include_directories(glad PUBLIC ${GLAD_DIR}/include)

    # Dear ImGui — Docking Branch (must be cloned manually)
    # git clone -b docking https://github.com/ocornut/imgui.git external/imgui
    set(IMGUI_DIR ${CMAKE_SOURCE_DIR}/external/imgui)
    add_library(imgui STATIC
        ${IMGUI_DIR}/imgui.cpp
        ${IMGUI_DIR}/imgui_draw.cpp
        ${IMGUI_DIR}/imgui_tables.cpp
        ${IMGUI_DIR}/imgui_widgets.cpp
        ${IMGUI_DIR}/backends/imgui_impl_glfw.cpp
        ${IMGUI_DIR}/backends/imgui_impl_opengl3.cpp
    )
    target_include_directories(imgui PUBLIC
        ${IMGUI_DIR}
        ${IMGUI_DIR}/backends
    )
    target_compile_definitions(imgui PUBLIC IMGUI_IMPL_OPENGL_LOADER_GLAD)
    target_link_libraries(imgui PUBLIC glfw glad OpenGL::GL)

    # ========================================================
    #  Sub-Module Libraries
    # ========================================================
    add_subdirectory(src/Input)
    add_subdirectory(src/Graphics)
    add_subdirectory(src/Data)
    add_subdirectory(src/Geometry)
    add_subdirectory(src/Math)
    add_subdirectory(src/Knowledge)
    add_subdirectory(src/Materials)
    add_subdirectory(src/FEA)
    add_subdirectory(src/Simulation)
    add_subdirectory(src/UI)
    add_subdirectory(src/Core)
    add_subdirectory(src/Physics)
    add_subdirectory(src/Fluids)
    add_subdirectory(src/Mechanical)
    add_subdirectory(src/Assembly)
    add_subdirectory(src/Thermal)
    add_subdirectory(src/Electrical)
    add_subdirectory(src/Chemistry)
    add_subdirectory(src/AI)
    add_subdirectory(src/Workshop3D)
    add_subdirectory(src/WebViewer)
    add_subdirectory(src/CAD)
    add_subdirectory(src/AI/Predictions)
    add_subdirectory(src/WebAPI)
    add_subdirectory(src/DigitalTwin)
    add_subdirectory(src/Omniverse)

    # ========================================================
    #  Main Executable
    # ========================================================
    add_executable(SZM_Forge src/main.cpp)
    target_include_directories(SZM_Forge PRIVATE src)
    target_compile_definitions(SZM_Forge PRIVATE SZM_MODE_DESKTOP=1)
    target_link_libraries(SZM_Forge PRIVATE
        SZM_Core
        SZM_UI_Module
        AppCore_Input_Event_Bus
        SZM_Graphics_Module
        DataCore_SceneGraph
        SZM_Geometry_Module
        SZM_Constraint_Solver
        SZM_Materials_Module
        SZM_Physics_Module
        SZM_Assembly_Module
        SZM_FEA_Module
        SZM_Simulation_Module
        SZM_Thermal_Module
        SZM_Electrical_Module
        SZM_Chemistry_Module
        SZM_AI_Module
        SZM_Workshop3D_Module
        SZM_WebViewer_Module
        SZM_CAD_Module
        SZM_AI_Predictions_Module
        SZM_WebAPI_Module
        SZM_DigitalTwin_Module
        SZM_Omniverse_Module
        SZMFluids
        glfw
        glad
        OpenGL::GL
    )

    # ========================================================
    #  Desktop UI bundle — built at *build* time from locked dependencies
    # ========================================================
    # Previously the full desktop build never built the React UI: the
    # executable served whatever "new ui/dist" happened to contain (including a
    # stale committed bundle). The bundle now goes next to the executable
    # (<build>/ui, the same layout as the packaged app) and is rebuilt whenever
    # UI sources, the knowledge base or the lockfile change. A failed install or
    # build fails the build instead of continuing with an old bundle.
    if(SZM_BUILD_WEBUI)
        find_program(NPM_COMMAND npm)
        if(NOT NPM_COMMAND)
            message(FATAL_ERROR "SZM_BUILD_WEBUI=ON requires npm (Node.js 22). "
                                "Install Node.js or configure with -DSZM_BUILD_WEBUI=OFF.")
        endif()
        set(SZM_UI_SOURCE_DIR "${CMAKE_SOURCE_DIR}/new ui")
        set(SZM_UI_OUTPUT_DIR "${CMAKE_BINARY_DIR}/ui")
        file(GLOB_RECURSE SZM_UI_SOURCES CONFIGURE_DEPENDS
            "${SZM_UI_SOURCE_DIR}/src/*"
            "${CMAKE_SOURCE_DIR}/data/knowledge/*")
        set(SZM_UI_DEPS_STAMP "${CMAKE_BINARY_DIR}/ui-npm-ci.stamp")
        add_custom_command(
            OUTPUT "${SZM_UI_DEPS_STAMP}"
            COMMAND "${NPM_COMMAND}" ci --no-audit --no-fund
            COMMAND "${CMAKE_COMMAND}" -E touch "${SZM_UI_DEPS_STAMP}"
            DEPENDS "${SZM_UI_SOURCE_DIR}/package-lock.json" "${SZM_UI_SOURCE_DIR}/package.json"
            WORKING_DIRECTORY "${SZM_UI_SOURCE_DIR}"
            COMMENT "Installing locked desktop UI dependencies (npm ci)"
            VERBATIM)
        add_custom_command(
            OUTPUT "${SZM_UI_OUTPUT_DIR}/index.html" "${SZM_UI_OUTPUT_DIR}/build-info.json"
            COMMAND "${NPM_COMMAND}" run build -- --outDir "${SZM_UI_OUTPUT_DIR}" --emptyOutDir
            DEPENDS
                "${SZM_UI_DEPS_STAMP}"
                # Rewritten only when the commit or modified state changes, so
                # the UI manifest always names the same revision as the binary.
                "${CMAKE_BINARY_DIR}/generated/szm_native_build_info.h"
                ${SZM_UI_SOURCES}
                "${SZM_UI_SOURCE_DIR}/index.html"
                "${SZM_UI_SOURCE_DIR}/vite.config.ts"
                "${SZM_UI_SOURCE_DIR}/build-identity.ts"
                "${SZM_UI_SOURCE_DIR}/tsconfig.json"
            WORKING_DIRECTORY "${SZM_UI_SOURCE_DIR}"
            COMMENT "Building desktop UI bundle into ${SZM_UI_OUTPUT_DIR}"
            VERBATIM)
        add_custom_target(szm_desktop_ui ALL
            DEPENDS "${SZM_UI_OUTPUT_DIR}/index.html" "${SZM_UI_OUTPUT_DIR}/build-info.json")
        add_dependencies(szm_desktop_ui szm_native_build_info)
        add_dependencies(SZM_Forge szm_desktop_ui)
    endif()
else()
    message(STATUS "Configuring lightweight mechanical demo build.")

    # ========================================================
    #  Lightweight Build (simulation-only, no GUI dependencies)
    # ========================================================
    add_subdirectory(src/Input)
    add_subdirectory(src/Data)
    add_subdirectory(src/Geometry)
    add_subdirectory(src/Mechanical)
    add_subdirectory(src/Assembly)
    add_subdirectory(src/Knowledge)
    add_subdirectory(src/Materials)
    add_subdirectory(src/FEA)
    if(TARGET Eigen3::Eigen)
        add_subdirectory(src/Electrical)
    endif()
    add_subdirectory(src/Simulation)
    add_subdirectory(src/Fluids)
    add_subdirectory(src/CLI)
    add_subdirectory(src/AI)
    add_subdirectory(src/AI/Predictions)
    add_subdirectory(src/DigitalTwin)
    add_subdirectory(src/WebAPI)
    add_subdirectory(src/WebViewer)
    add_subdirectory(src/Chemistry)
    add_subdirectory(src/Omniverse)

    # ========================================================
    #  React UI Build (if enabled)
    # ========================================================
    if(SZM_BUILD_WEBUI)
        message(STATUS "Building React UI...")
        
        # Check if Node.js is available
        find_program(NPM_COMMAND npm)
        if(NPM_COMMAND)
            message(STATUS "Found npm: ${NPM_COMMAND}")
            
            # Build React UI
            set(REACT_UI_PATH "${CMAKE_SOURCE_DIR}/new ui")
            
            # Run npm install if node_modules doesn't exist
            if(NOT EXISTS "${REACT_UI_PATH}/node_modules")
                message(STATUS "Installing React dependencies...")
                execute_process(
                    COMMAND ${NPM_COMMAND} install
                    WORKING_DIRECTORY ${REACT_UI_PATH}
                    RESULT_VARIABLE NPM_INSTALL_RESULT
                )
                if(NOT NPM_INSTALL_RESULT EQUAL 0)
                    message(WARNING "Failed to install React dependencies")
                else()
                    message(STATUS "React dependencies installed successfully")
                endif()
            endif()
            
            # Build React UI
            message(STATUS "Building React UI...")
            execute_process(
                COMMAND ${NPM_COMMAND} run build
                WORKING_DIRECTORY ${REACT_UI_PATH}
                RESULT_VARIABLE NPM_BUILD_RESULT
            )
            if(NOT NPM_BUILD_RESULT EQUAL 0)
                message(WARNING "Failed to build React UI")
            else()
                message(STATUS "React UI built successfully")
            endif()
        else()
            message(WARNING "npm not found - React UI will not be built")
        endif()
    endif()

    # ========================================================
    #  Main Executable
    # ========================================================
    add_executable(SZM_Forge src/main.cpp)
    target_include_directories(SZM_Forge PRIVATE src)
    target_link_libraries(SZM_Forge PRIVATE
        DataCore_SceneGraph
        SZM_Geometry_Module
        SZM_Assembly_Module
        SZM_Simulation_Module
        SZMFluids
        SZM_CLI_Module
        SZM_AI_Module
        SZM_AI_Predictions_Module
        SZM_DigitalTwin_Module
        SZM_WebAPI_Module
        SZM_WebViewer_Module
        SZM_Chemistry_Module
        SZM_Omniverse_Module
    )
endif()

if(BUILD_TESTING)
    # AI proposal previews must never write files or report simulated sandbox success.
    add_executable(test_ai_modification_preview
        tests/test_ai_modification_preview.cpp
        src/AI/LegendaryCore/ModificationSystem.cpp)
    target_include_directories(test_ai_modification_preview PRIVATE ${CMAKE_SOURCE_DIR}/src ${CMAKE_SOURCE_DIR}/src/AI)
    target_link_libraries(test_ai_modification_preview PRIVATE nlohmann_json::nlohmann_json)
    add_test(NAME test_ai_modification_preview COMMAND test_ai_modification_preview)

    # AI inference and reliability calculations must fail closed without a
    # validated provider; these tests do not require the graphics application.
    add_executable(test_ai_engine_unavailable
        tests/test_ai_engine_unavailable.cpp
        src/AI/AIEngine.cpp
        src/AI/Predictions/FailurePredictor.cpp)
    target_include_directories(test_ai_engine_unavailable PRIVATE ${CMAKE_SOURCE_DIR}/src)
    add_test(NAME test_ai_engine_unavailable COMMAND test_ai_engine_unavailable)

    # ── Plan 06: EnTT ECS suites ───────────────────────────────────────────
    if(TARGET entt)
        add_executable(ecs_core_test
            tests/ecs/test_ecs_core.cpp
            src/Scene/Scene.cpp
            src/Scene/SceneSystems.cpp
            src/Scene/ComponentCatalog.cpp
        )
        target_include_directories(ecs_core_test PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(ecs_core_test PRIVATE entt)
        target_compile_features(ecs_core_test PRIVATE cxx_std_20)
        add_test(NAME ecs_core_test COMMAND ecs_core_test)

        if(TARGET SZM_Simulation_Module)
            add_executable(ecs_bridge_test tests/ecs/test_ecs_bridge.cpp)
            target_include_directories(ecs_bridge_test PRIVATE ${CMAKE_SOURCE_DIR}/src)
            target_link_libraries(ecs_bridge_test PRIVATE SZM_Simulation_Module entt)
            target_compile_features(ecs_bridge_test PRIVATE cxx_std_20)
            add_test(NAME ecs_bridge_test COMMAND ecs_bridge_test)
        endif()

        if(TARGET SZM_EcsApi)
            add_executable(ecs_api_test tests/ecs/test_ecs_api.cpp)
            target_include_directories(ecs_api_test PRIVATE ${CMAKE_SOURCE_DIR}/src)
            target_link_libraries(ecs_api_test PRIVATE SZM_EcsApi)
            target_compile_features(ecs_api_test PRIVATE cxx_std_20)
            add_test(NAME ecs_api_test COMMAND ecs_api_test)
        endif()
    endif()

    # ── Plan 03/04: CalculiX-backed Tet4 mesh benchmark ───────────────────
    if(TARGET Eigen3::Eigen AND TARGET SZM_FEA_Module)
        add_executable(test_fea_static_benchmark tests/test_fea_static_benchmark.cpp)
        target_include_directories(test_fea_static_benchmark PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(test_fea_static_benchmark PRIVATE SZM_FEA_Module Eigen3::Eigen)
        add_test(NAME test_fea_static_benchmark COMMAND test_fea_static_benchmark)

        # CAD (Gmsh) -> Tet4 mesh -> validated solver, driven by a mesh JSON
        # produced by ai_service/cad_mesher.py (see scripts/verify_cad_fea_pipeline.py).
        add_executable(test_cad_mesh_fea tests/test_cad_mesh_fea.cpp)
        target_include_directories(test_cad_mesh_fea PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(test_cad_mesh_fea PRIVATE
            SZM_FEA_Module SZM_Materials_Module nlohmann_json::nlohmann_json)
        # The mesh is produced by scripts/verify_cad_fea_pipeline.py; register the
        # CTest only when that evidence artifact is present.
        if(EXISTS ${CMAKE_SOURCE_DIR}/build-cad/mesh.json)
            add_test(NAME test_cad_mesh_fea COMMAND test_cad_mesh_fea ${CMAKE_SOURCE_DIR}/build-cad/mesh.json)
        endif()
    endif()

    # ── Plan 04/06: SimulationEngine Tet4 dispatch ────────────────────────
    if(TARGET SZM_Simulation_Module AND TARGET SZM_FEA_Module)
        add_executable(test_simulation_tet4_job tests/test_simulation_tet4_job.cpp)
        target_include_directories(test_simulation_tet4_job PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(test_simulation_tet4_job PRIVATE SZM_Simulation_Module entt)
        add_test(NAME test_simulation_tet4_job COMMAND test_simulation_tet4_job)
    endif()

    # ── Plan 03 / assignment 018: world-frame assembly bounds ─────────────
    # Header-only measurement (Geometry/AABB + Assembly/WorldBounds.hpp), so it
    # builds without Eigen, Eigen3::Eigen or any external solver.
    # Plan 03A: part/port contract, catalogue fixtures and compatibility reasons.
    add_executable(test_mechanical_library tests/test_mechanical_library.cpp)
    target_include_directories(test_mechanical_library PRIVATE ${CMAKE_SOURCE_DIR}/src)
    target_link_libraries(test_mechanical_library PRIVATE SZM_Mechanical_Library)
    add_test(NAME test_mechanical_library COMMAND test_mechanical_library)

    add_executable(test_assembly_world_bounds tests/test_assembly_world_bounds.cpp)
    target_include_directories(test_assembly_world_bounds PRIVATE ${CMAKE_SOURCE_DIR}/src)
    target_compile_features(test_assembly_world_bounds PRIVATE cxx_std_20)
    add_test(NAME test_assembly_world_bounds COMMAND test_assembly_world_bounds)

    # ── Assignment 14.002: bearing-seat fit from signed tolerance limits ───
    # The classifier is header-only (Assembly/Definitions.hpp) and needs no
    # Eigen, solver or CAD kernel, so this target builds on a bare compiler.
    add_executable(test_assembly_bearing_seat_fit tests/test_assembly_bearing_seat_fit.cpp)
    target_include_directories(test_assembly_bearing_seat_fit PRIVATE ${CMAKE_SOURCE_DIR}/src)
    target_compile_features(test_assembly_bearing_seat_fit PRIVATE cxx_std_20)
    add_test(NAME test_assembly_bearing_seat_fit COMMAND test_assembly_bearing_seat_fit)

    add_executable(simulation_test tests/simulation_test.cpp)
    target_include_directories(simulation_test PRIVATE ${CMAKE_SOURCE_DIR}/src)
    target_link_libraries(simulation_test PRIVATE SZM_Simulation_Module)
    add_test(NAME simulation_test COMMAND simulation_test)

    if(TARGET Eigen3::Eigen)
        add_executable(test_kinematic_solver_phase02 tests/test_kinematic_solver_phase02.cpp)
        target_include_directories(test_kinematic_solver_phase02 PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(test_kinematic_solver_phase02 PRIVATE SZM_Assembly_Module Eigen3::Eigen)
        add_test(NAME test_kinematic_solver_phase02 COMMAND test_kinematic_solver_phase02)

        # 14.002: the seat mate command and the AttachmentManager snap gate.
        add_executable(test_assembly_bearing_seat_mate tests/test_assembly_bearing_seat_mate.cpp)
        target_include_directories(test_assembly_bearing_seat_mate PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(test_assembly_bearing_seat_mate PRIVATE SZM_Assembly_Module Eigen3::Eigen)
        add_test(NAME test_assembly_bearing_seat_mate COMMAND test_assembly_bearing_seat_mate)
    endif()

    if(TARGET SZM_Electrical_Module AND TARGET SZM_Simulation_Module AND TARGET SZM_WebAPI_Module)
        add_executable(test_shared_simulation_fixes tests/test_shared_simulation_fixes.cpp)
        target_include_directories(test_shared_simulation_fixes PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(test_shared_simulation_fixes PRIVATE
            SZM_Electrical_Module
            SZM_Simulation_Module
            SZM_WebAPI_Module
            SZM_Geometry_Module
            SZM_Materials_Module
        )
        add_test(NAME test_shared_simulation_fixes COMMAND test_shared_simulation_fixes)
    endif()

    if(SZM_BUILD_FULL_DESKTOP)
        if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
            add_test(NAME installed_machine_samples
                COMMAND python3 -B ${CMAKE_SOURCE_DIR}/tests/check_installed_samples.py $<TARGET_FILE:SZM_Forge>)
        endif()
        add_executable(main_test tests/main_test.cpp)
        target_include_directories(main_test PRIVATE ${CMAKE_SOURCE_DIR}/src)
        target_link_libraries(main_test PRIVATE
            SZM_Core
            SZM_Graphics_Module
            SZM_Workshop3D_Module
            SZM_FEA_Module
            SZM_Materials_Module
            SZM_Physics_Module
            SZM_Constraint_Solver
            SZM_Geometry_Module
            SZM_Assembly_Module
            SZM_Simulation_Module
            DataCore_SceneGraph
            AppCore_Input_Event_Bus
            Eigen3::Eigen
        )
        add_test(NAME main_test COMMAND main_test)
        set_tests_properties(main_test PROPERTIES
            ENVIRONMENT "SZM_CODE8_DIR=${CMAKE_SOURCE_DIR}/codes/code 8"
        )
    endif()
endif()
