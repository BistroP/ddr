// Arrow demo, Buckler side: a Bluetooth bridge between the laptop and the robot.
//
//   laptop --Bluetooth--> this Buckler --wire "GO L"--> robot
//   laptop <--Bluetooth-- this Buckler <--wire "AT L 2140"-- robot
//
// The Buckler advertises as "DDR-Robot1". The laptop connects to it, writes one command
// letter to the command characteristic (see msp432/drive/link.h for the letters), and gets
// the robot's replies as notifications on the status characteristic.
//
// Wiring: MSP432 P3.3 -> nRF P0.06 (replies), nRF P0.08 -> MSP432 P3.2 (commands).

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "app_error.h"
#include "nrf.h"
#include "nrf_delay.h"
#include "nrf_drv_spi.h"
#include "nrf_gpio.h"
#include "nrf_serial.h"

#include "buckler.h"
#include "display.h"
#include "simple_ble.h"

#define ROBOT_ID 2   // 1 or 2: the laptop picks a robot by this number
#define STR2(x) #x
#define STR(x) STR2(x)

#define LINK_RX_PIN NRF_GPIO_PIN_MAP(0, 6)  // from the robot
#define LINK_TX_PIN NRF_GPIO_PIN_MAP(0, 8)  // to the robot

// ---- Bluetooth -----------------------------------------------------------------------------

static simple_ble_config_t ble_config = {
  .platform_id       = 0x49,
  .device_id         = 0x0DD0 + ROBOT_ID,
  .adv_name          = "DDR-Robot" STR(ROBOT_ID),
  .adv_interval      = MSEC_TO_UNITS(100, UNIT_0_625_MS),
  .min_conn_interval = MSEC_TO_UNITS(15, UNIT_1_25_MS),  // short, so arrows arrive quickly
  .max_conn_interval = MSEC_TO_UNITS(30, UNIT_1_25_MS),
};

// Service 5f0a0001-7d2c-4b8e-9a31-c2d4e6f81a5b (bytes listed backwards).
static simple_ble_service_t service = {{
  .uuid128 = {0x5b, 0x1a, 0xf8, 0xe6, 0xd4, 0xc2, 0x31, 0x9a,
              0x8e, 0x4b, 0x2c, 0x7d, 0x01, 0x00, 0x0a, 0x5f}
}};
static simple_ble_char_t command_char = {.uuid16 = 0x0002};  // laptop writes here
static simple_ble_char_t status_char = {.uuid16 = 0x0003};   // robot replies appear here
static uint8_t command_value[1];
static uint8_t status_value[20];

static simple_ble_app_t *app;
static volatile char new_command;  // set in the Bluetooth interrupt, used in main

void ble_evt_write(ble_evt_t const *p_ble_evt) {
  if (simple_ble_is_char_event(p_ble_evt, &command_char)) {
    ble_gatts_evt_write_t const *write = &p_ble_evt->evt.gatts_evt.params.write;
    if (write->len == 1) {
      new_command = (char)write->data[0];
    }
  }
}

static void notify_laptop(const char *line) {
  size_t n = strlen(line);
  if (n > sizeof status_value) n = sizeof status_value;
  memcpy(status_value, line, n);
  simple_ble_update_char_len(&status_char, n);
  // "AT ..." and "PRESS ..." arrive back to back: wait until the radio has room.
  for (int tries = 0; tries < 50; tries++) {
    if (simple_ble_notify_char(&status_char) != NRF_ERROR_RESOURCES) break;
    nrf_delay_ms(2);
  }
}

// ---- Serial link to the robot --------------------------------------------------------------

NRF_SERIAL_DRV_UART_CONFIG_DEF(link_uart_cfg,
                               LINK_RX_PIN, LINK_TX_PIN,
                               0, 0,
                               NRF_UART_HWFC_DISABLED, NRF_UART_PARITY_EXCLUDED,
                               NRF_UART_BAUDRATE_115200,
                               UART_DEFAULT_CONFIG_IRQ_PRIORITY);
NRF_SERIAL_QUEUES_DEF(link_queues, 256, 256);
NRF_SERIAL_BUFFERS_DEF(link_buffs, 1, 1);
static void serial_event(struct nrf_serial_s const *p_serial, nrf_serial_event_t event);
NRF_SERIAL_CONFIG_DEF(link_config, NRF_SERIAL_MODE_DMA, &link_queues, &link_buffs,
                      serial_event, NULL);
NRF_SERIAL_UART_DEF(link_serial, 0);

// A corrupted byte (robot resetting, loose wire) makes the library stop receiving for good.
// Start it again.
static void serial_event(struct nrf_serial_s const *p_serial, nrf_serial_event_t event) {
  if (event == NRF_SERIAL_EVENT_DRV_ERR || event == NRF_SERIAL_EVENT_FIFO_ERR) {
    (void)nrf_drv_uart_rx(&p_serial->instance, link_buffs.p_rxb, link_buffs.rx_size);
  }
}

static void send_to_robot(char command) {
  char text[8];
  size_t written = 0;
  int n = snprintf(text, sizeof text, "GO %c\n", command);
  (void)nrf_serial_write(&link_serial, text, (size_t)n, &written, 10);
}

// ---- Main ----------------------------------------------------------------------------------

static void show(const char *text, int row) {
  char line[17];
  snprintf(line, sizeof line, "%s", text);
  display_write(line, row);
}

int main(void) {
  app = simple_ble_init(&ble_config);
  simple_ble_add_service(&service);
  simple_ble_add_characteristic(0, 1, 0, 0, sizeof command_value, command_value,
                                &service, &command_char);
  simple_ble_add_characteristic(1, 0, 1, 1, sizeof status_value, status_value,
                                &service, &status_char);
  simple_ble_adv_only_name();

  nrf_drv_spi_t spi_instance = NRF_DRV_SPI_INSTANCE(1);
  nrf_drv_spi_config_t spi_config = {
    .sck_pin = BUCKLER_LCD_SCLK,
    .mosi_pin = BUCKLER_LCD_MOSI,
    .miso_pin = BUCKLER_LCD_MISO,
    .ss_pin = BUCKLER_LCD_CS,
    .irq_priority = NRFX_SPI_DEFAULT_CONFIG_IRQ_PRIORITY,
    .orc = 0,
    .frequency = NRF_DRV_SPI_FREQ_4M,
    .mode = NRF_DRV_SPI_MODE_2,
    .bit_order = NRF_DRV_SPI_BIT_ORDER_MSB_FIRST
  };
  APP_ERROR_CHECK(nrf_drv_spi_init(&spi_instance, &spi_config, NULL, NULL));
  display_init(&spi_instance);
  APP_ERROR_CHECK(nrf_serial_init(&link_serial, &link_uart_cfg, &link_config));

  show("DDR-Robot" STR(ROBOT_ID), DISPLAY_LINE_0);
  show("robot: silent", DISPLAY_LINE_1);

  char line[48];
  size_t line_len = 0;
  unsigned idle = 0, positions = 0, hold = 0;
  bool was_connected = false;

  while (1) {
    char c;
    size_t got = 0;
    ret_code_t r = nrf_serial_read(&link_serial, &c, 1, &got, 10);

    if (new_command) {
      char command = new_command;
      new_command = 0;
      send_to_robot(command);
    }

    bool connected = app->conn_handle != BLE_CONN_HANDLE_INVALID;
    if (connected != was_connected) {
      was_connected = connected;
      show(connected ? "laptop linked" : "DDR-Robot" STR(ROBOT_ID), DISPLAY_LINE_0);
    }

    if (r == NRF_SUCCESS && got == 1) {
      if (c == '\n') {
        line[line_len] = '\0';
        if (strncmp(line, "POS ", 4) == 0) {
          if (hold > 0) {
            hold--;
          } else if (++positions % 5 == 0) {
            show(line, DISPLAY_LINE_1);  // twice a second is enough
          }
        } else if (strncmp(line, "PRESS ", 6) == 0) {
          show("PRESS!", DISPLAY_LINE_1);
          hold = 10;  // keep it up for the next 10 positions, about a second
          notify_laptop(line);
        } else if (line_len > 0) {
          show(line, DISPLAY_LINE_1);
          notify_laptop(line);
        }
        line_len = 0;
      } else if (c != '\r' && line_len < sizeof line - 1) {
        line[line_len++] = c;
      }
    } else if (++idle >= 200) {
      // The library stops advertising after 3 minutes; keep it going until a laptop connects.
      idle = 0;
      if (!connected) advertising_start();
    }
  }
}
