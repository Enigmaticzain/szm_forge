add_library(SZM_CAD_Module STATIC
    CADIntegration.cpp
    CADIntegration.hpp
    CADImporter.cpp
    CADImporter.hpp
)

target_include_directories(SZM_CAD_Module PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_SOURCE_DIR}/src
)

target_compile_features(SZM_CAD_Module PUBLIC cxx_std_20)

target_link_libraries(SZM_CAD_Module PUBLIC
    httplib::httplib
    nlohmann_json::nlohmann_json
)

# Optional: Mayo CAD kernel
# find_package(Mayo QUIET)
# if(Mayo_FOUND)
#     target_link_libraries(SZM_CAD_Module PUBLIC Mayo::Core)
#     target_compile_definitions(SZM_CAD_Module PUBLIC SZM_HAS_MAYO=1)
# endif()

if(BUILD_TESTING)
    add_executable(test_cad_integration ${CMAKE_SOURCE_DIR}/tests/test_cad_integration.cpp)
    target_link_libraries(test_cad_integration PRIVATE SZM_CAD_Module)
    add_test(NAME cad_integration COMMAND test_cad_integration)
endif()
