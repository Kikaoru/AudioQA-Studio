cmake_minimum_required(VERSION 3.16)
project(audioqa_native LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_library(audioqa_dsp STATIC
  src/analysis/analysis.cpp
  src/transforms/fft.cpp
  src/filters/filters.cpp
  src/resampling/resample.cpp
  src/dynamics/repair.cpp
  src/core/pipeline.cpp
  src/streaming/streaming.cpp
  src/streaming/lockfree_ring.cpp
  src/realtime/realtime.cpp
)
target_include_directories(audioqa_dsp PUBLIC include third_party/miniaudio)
if(UNIX)
  target_link_libraries(audioqa_dsp PUBLIC pthread dl m)
endif()
if(WIN32)
  # miniaudio includes windows.h. Do not replace std::min / std::max with macros.
  target_compile_definitions(audioqa_dsp PRIVATE NOMINMAX)
  target_link_libraries(audioqa_dsp PUBLIC winmm ole32)
endif()

option(AUDIOQA_BUILD_PYTHON "Build pybind11 module" ON)
if(AUDIOQA_BUILD_PYTHON)
  find_package(Python3 COMPONENTS Interpreter Development.Module REQUIRED)
  execute_process(
    COMMAND "${Python3_EXECUTABLE}" -c "import pybind11; print(pybind11.get_include())"
    OUTPUT_VARIABLE PYBIND11_INCLUDE
    OUTPUT_STRIP_TRAILING_WHITESPACE
  )
  Python3_add_library(_native MODULE src/bindings/module.cpp)
  target_include_directories(_native PRIVATE include "${PYBIND11_INCLUDE}")
  target_link_libraries(_native PRIVATE audioqa_dsp)
  set_target_properties(_native PROPERTIES PREFIX "" OUTPUT_NAME "_native")
endif()

option(AUDIOQA_BUILD_TESTS "Build C++ tests" ON)
if(AUDIOQA_BUILD_TESTS)
  add_executable(audioqa_native_tests tests/test_engine.cpp)
  target_link_libraries(audioqa_native_tests PRIVATE audioqa_dsp)
  enable_testing()
  add_test(NAME audioqa_native_tests COMMAND audioqa_native_tests)
endif()
