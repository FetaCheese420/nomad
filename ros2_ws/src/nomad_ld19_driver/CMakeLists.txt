cmake_minimum_required(VERSION 3.16)
project(nomad_ld19_driver)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

add_library(ld19_protocol STATIC
  src/ld19_protocol.cpp
  src/serial_port.cpp
)
target_include_directories(ld19_protocol PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

add_library(ld19_driver_node STATIC
  src/ld19_diagnostics.cpp
  src/ld19_node.cpp
)
target_include_directories(ld19_driver_node PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_link_libraries(ld19_driver_node PUBLIC
  ld19_protocol
  rclcpp::rclcpp
  ${diagnostic_msgs_TARGETS}
  ${sensor_msgs_TARGETS}
)

add_executable(ld19_node
  src/ld19_main.cpp
)
target_link_libraries(ld19_node PRIVATE
  ld19_driver_node
)

install(TARGETS ld19_node
  DESTINATION lib/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_cmake_copyright REQUIRED)
  find_package(ament_cmake_cppcheck REQUIRED)
  find_package(ament_cmake_cpplint REQUIRED)
  find_package(ament_cmake_gtest REQUIRED)
  find_package(ament_cmake_lint_cmake REQUIRED)
  find_package(ament_cmake_xmllint REQUIRED)

  ament_copyright()
  ament_cppcheck(
    LANGUAGE c++
    LIBRARIES googletest
    INCLUDE_DIRS ${CMAKE_CURRENT_SOURCE_DIR}/include
  )
  # Ubuntu 26.04 ships cppcheck >= 2.0, which ament_cppcheck skips unless
  # explicitly enabled; this small package completes in under a second.
  set_tests_properties(cppcheck PROPERTIES
    ENVIRONMENT "AMENT_CPPCHECK_ALLOW_SLOW_VERSIONS=1"
  )
  ament_cpplint()
  ament_lint_cmake()
  ament_xmllint()

  ament_add_gtest(test_ld19_protocol
    test/test_ld19_protocol.cpp
  )
  if(TARGET test_ld19_protocol)
    target_link_libraries(test_ld19_protocol ld19_protocol)
  endif()

  ament_add_gtest(test_ld19_node
    test/test_ld19_node.cpp
  )
  if(TARGET test_ld19_node)
    target_link_libraries(test_ld19_node ld19_driver_node)
  endif()
endif()

ament_package()
