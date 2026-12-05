# nRF application makefile for the coordinate display (Buckler side).
PROJECT_NAME = $(shell basename "$(realpath ./)")

# Configurations
NRF_IC = nrf52832
SDK_VERSION = 15
SOFTDEVICE_MODEL = s132

# Source and header files
APP_HEADER_PATHS += .
APP_HEADER_PATHS += ../common
APP_SOURCE_PATHS += .
APP_SOURCES = $(notdir $(wildcard ./*.c))

# The course code and SDK, kept in this repo (buckler/software)
BUCKLER_SW = ../software

# Path to base of nRF52-base repo
NRF_BASE_DIR = $(BUCKLER_SW)/nrf52x-base/

# Include board Makefile (if any)
include $(BUCKLER_SW)/boards/buckler_revC/Board.mk

# Include main Makefile
include $(NRF_BASE_DIR)make/AppMakefile.mk
