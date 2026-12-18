# The arrow-controlled robot programs for the MSP432P401R.
#
#   source ../../buckler-blink/paths.txt     (once per terminal: compiler on PATH)
#   make flash                drive to the arrows   (APP=arrows, the default)
#   make APP=turn flash       only turn left / right
#
# The motor, encoder and position code is shared with ../drive and not changed here.

APP    ?= arrows
DRIVE   = ../drive
VENDOR  = ../vendor
BUILD   = build/$(APP)

CC      = arm-none-eabi-gcc
OBJCOPY = arm-none-eabi-objcopy
SIZE    = arm-none-eabi-size

CPU     = -mcpu=cortex-m4 -mthumb -mfloat-abi=soft

CFLAGS  = $(CPU) -Os -g -Wall -Wextra -ffunction-sections -fdata-sections \
          -D__MSP432P401R__ $(EXTRA) -I$(DRIVE) -I$(VENDOR)/CMSIS -I$(VENDOR)/TI
LDFLAGS = $(CPU) -T$(VENDOR)/msp432p401r.ld -nostartfiles \
          --specs=nano.specs --specs=nosys.specs \
          -Wl,--gc-sections -Wl,-Map=$(BUILD)/$(APP).map -lm

SRCS_C  = $(APP).c link.c board.c motor.c uart.c encoder.c odom.c stubs.c system_msp432p401r.c
SRCS_S  = startup_msp432p401r_gcc.S
OBJS    = $(addprefix $(BUILD)/,$(SRCS_C:.c=.o) $(SRCS_S:.S=.o))

vpath %.c $(DRIVE) $(VENDOR)
vpath %.S $(VENDOR)

all: $(BUILD)/$(APP).elf $(BUILD)/$(APP).hex
	$(SIZE) $(BUILD)/$(APP).elf

$(BUILD):
	mkdir -p $@

$(BUILD)/%.o: %.c | $(BUILD)
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

$(BUILD)/%.o: %.S | $(BUILD)
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

$(BUILD)/$(APP).elf: $(OBJS)
	$(CC) $(OBJS) $(LDFLAGS) -o $@

$(BUILD)/$(APP).hex: $(BUILD)/$(APP).elf
	$(OBJCOPY) -O ihex $< $@

flash: $(BUILD)/$(APP).elf
	openocd -f board/ti_msp432_launchpad.cfg \
	        -c "program $(BUILD)/$(APP).elf verify reset exit"

clean:
	rm -rf build

-include $(OBJS:.o=.d)

.PHONY: all flash clean
