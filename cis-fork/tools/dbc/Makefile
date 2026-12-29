# make [cli|gui] [OUT=...] [MINGW=i686-w64-mingw32-]
OUT ?= ../../../dist/dbc
COMMON = $(OUT)/dbc.o $(OUT)/files.o
FLAGS = -std=c11 -Os -Wall -Wextra -Werror -ffunction-sections -fdata-sections
LINK = -Wl,--gc-sections
ifneq ($(MINGW),)
CC = $(MINGW)gcc
EXT = .exe
XML = ../../../third_party/expat
COMMON += $(addprefix $(OUT)/,xmlparse.o xmltok.o xmlrole.o xcs.o random_rand_s.o)
ifneq ($(filter %aarch64-w64-mingw32-,$(MINGW)),)
# Target Windows 10 APIs but keep the LLVM-MinGW PE defaults on ARM64.
# Explicit subsystem 10.0 fails in the native loader (llvm-mingw #511).
WIN_TARGET = 0x0A00
PE_VERSION =
else
MINOR = $(if $(findstring i686,$(MINGW)),1,2)
WIN_TARGET = 0x050$(MINOR)
PE_VERSION = ,--major-os-version,5,--minor-os-version,$(MINOR),--major-subsystem-version,5,--minor-subsystem-version,$(MINOR)
endif
FLAGS += -D_WIN32_WINNT=$(WIN_TARGET) -DWINVER=$(WIN_TARGET) -DUNICODE -D_UNICODE -DXML_STATIC -I. -I$(XML)
LINK += -municode -static -s -Wl,--no-insert-timestamp$(PE_VERSION)
GUI = $(OUT)/win32.o $(OUT)/dialog.o
GUI_LIBS = -mwindows -lcomctl32 -lcomdlg32 -lshell32
else
FLAGS += -D_POSIX_C_SOURCE=200809L $(shell pkg-config --cflags expat)
LIBS = $(shell pkg-config --libs expat)
GUI = $(OUT)/gtk.o
GUI_LIBS = $(shell pkg-config --libs gtk+-3.0)
endif

.PHONY: all cli gui
all: cli gui
cli: $(OUT)/cis-dbc$(EXT)
gui: $(OUT)/cis-dbc-gui$(EXT)

$(OUT):
	mkdir -p "$@"
$(OUT)/%.o: %.c dbc.h Makefile | $(OUT)
	$(CC) $(FLAGS) $(CFLAGS) -c $< -o $@
$(OUT)/gtk.o: FLAGS += $(shell pkg-config --cflags gtk+-3.0)
ifneq ($(MINGW),)
$(OUT)/dbc.o: $(XML)/expat.h $(XML)/expat_external.h
$(OUT)/%.o: $(XML)/%.c expat_config.h $(wildcard $(XML)/*.h) Makefile | $(OUT)
	$(CC) $(FLAGS) -c $< -o $@
$(OUT)/xmltok.o: $(XML)/xmltok_impl.c $(XML)/xmltok_ns.c
$(OUT)/win32.o: FLAGS += -DCIS_PACKAGE_VERSION='"$(or $(CIS_BUILD_VERSION),$(shell cat ../../VERSION))"'
$(OUT)/win32.o: controls.h ../../VERSION ../../../sqliteodbc-0.99991/cis_dialog.h ../../../sqliteodbc-0.99991/cis_strings.inc
$(OUT)/dialog.o: dialog.rc controls.h gui.manifest | $(OUT)
	$(MINGW)windres -c 65001 -i $< -o $@
endif
$(OUT)/cis-dbc$(EXT): $(COMMON) $(OUT)/cli.o
	$(CC) $(LINK) $(LDFLAGS) -o $@ $^ $(LIBS)
$(OUT)/cis-dbc-gui$(EXT): $(COMMON) $(GUI)
	$(CC) $(LINK) $(LDFLAGS) -o $@ $^ $(GUI_LIBS) $(LIBS)
