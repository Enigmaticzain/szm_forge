add_library(SZM_Simulation_Module
    SimulationEngine.cpp
    SimulationEngine.hpp
    SimulationComponent.hpp
    Scheduler.cpp
    CouplingManager.cpp
    BridgeClient.cpp
    BridgeClient.hpp
    ../Scene/Scene.cpp
    ../Scene/SceneSystems.cpp
    ../Scene/ComponentCatalog.cpp
)

target_include_directories(SZM_Simulation_Module PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)

target_link_libraries(SZM_Simulation_Module PUBLIC
    AppCore_Input_Event_Bus
    SZM_Materials_Module
    entt
    httplib::httplib
    nlohmann_json::nlohmann_json
)

target_compile_features(SZM_Simulation_Module PUBLIC cxx_std_20)

# Plan 04/06: the engine can solve externally meshed Tet4 parts with the
# validated in-house solver. Guarded so headless builds without Eigen keep working.
if(TARGET SZM_FEA_Module)
    target_link_libraries(SZM_Simulation_Module PUBLIC SZM_FEA_Module)
    target_compile_definitions(SZM_Simulation_Module PRIVATE SZM_HAS_FEA_MODULE=1)
endif()
