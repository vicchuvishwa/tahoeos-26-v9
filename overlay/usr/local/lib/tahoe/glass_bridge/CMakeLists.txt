cmake_minimum_required(VERSION 3.16)
project(tahoe_glass LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC OFF)

find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets)
find_package(KF6WindowSystem REQUIRED)
find_package(LayerShellQt QUIET)

add_library(tahoe_glass SHARED tahoe_glass.cpp)
target_link_libraries(tahoe_glass PRIVATE Qt6::Core Qt6::Gui Qt6::Widgets KF6::WindowSystem)

if(LayerShellQt_FOUND)
    target_link_libraries(tahoe_glass PRIVATE LayerShellQt::Interface)
    target_compile_definitions(tahoe_glass PRIVATE HAVE_LAYER_SHELL_QT=1)
endif()

install(TARGETS tahoe_glass LIBRARY DESTINATION /usr/local/lib/tahoe)
