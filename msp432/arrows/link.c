#include "link.h"

#include <string.h>

#include "msp.h"
#include "uart.h"

// Receive is interrupt driven: bytes arrive every 87 microseconds, far too fast to poll from
// the once-a-millisecond driving loop.
static volatile char pending;

typedef struct {
  char text[8];
  unsigned len;
} line_t;

static line_t from_buckler, from_usb;

static void feed(line_t *line, char c) {
  if (c == '\n' || c == '\r') {
    // Accept only exactly "GO x", so noise on an unconnected wire cannot move the robot.
    if (line->len == 4 && memcmp(line->text, "GO ", 3) == 0 && line->text[3] != '\0' &&
        strchr("LRUDCSZ?lrud", line->text[3])) {
      pending = line->text[3];
    }
    line->len = 0;
  } else if (line->len < sizeof line->text) {
    line->text[line->len++] = c;
  }
}

void EUSCIA2_IRQHandler(void) {  // from the Buckler
  if (EUSCI_A2->IFG & EUSCI_A_IFG_RXIFG) {
    feed(&from_buckler, (char)EUSCI_A2->RXBUF);
  }
}

void EUSCIA0_IRQHandler(void) {  // from the laptop (the LaunchPad's USB serial port)
  if (EUSCI_A0->IFG & EUSCI_A_IFG_RXIFG) {
    feed(&from_usb, (char)EUSCI_A0->RXBUF);
  }
}

void link_init(void) {
  uart_init();                 // eUSCI_A2: P3.2 receive, P3.3 transmit
  P3->REN |= BIT2;             // pull the receive pin high so it is quiet with no wire on it
  P3->OUT |= BIT2;

  // eUSCI_A0: P1.2 receive, P1.3 transmit, wired on the LaunchPad to its USB chip.
  // Same settings as A2: 115200 8N1 from the 3 MHz SMCLK.
  P1->SEL0 |= BIT2 | BIT3;
  P1->SEL1 &= ~(BIT2 | BIT3);
  EUSCI_A0->CTLW0 = EUSCI_A_CTLW0_SWRST | EUSCI_A_CTLW0_SSEL__SMCLK;
  EUSCI_A0->BRW = 1;
  EUSCI_A0->MCTLW = (0u << 8) | (10u << 4) | EUSCI_A_MCTLW_OS16;
  EUSCI_A0->CTLW0 &= ~EUSCI_A_CTLW0_SWRST;

  EUSCI_A0->IE |= EUSCI_A_IE_RXIE;
  EUSCI_A2->IE |= EUSCI_A_IE_RXIE;
  NVIC_EnableIRQ(EUSCIA0_IRQn);
  NVIC_EnableIRQ(EUSCIA2_IRQn);
}

int link_has_command(void) {
  return pending != 0;
}

char link_take_command(void) {
  __disable_irq();
  char c = pending;
  pending = 0;
  __enable_irq();
  return c;
}

static void put_both(char c) {
  uart_putc(c);
  while (!(EUSCI_A0->IFG & EUSCI_A_IFG_TXIFG)) {
  }
  EUSCI_A0->TXBUF = (uint8_t)c;
}

void link_puts(const char *s) {
  while (*s) {
    put_both(*s++);
  }
}

void link_put_int(int value) {
  char digits[12];
  int n = 0;
  unsigned u = value < 0 ? 0u - (unsigned)value : (unsigned)value;
  do {
    digits[n++] = (char)('0' + u % 10);
    u /= 10;
  } while (u);
  if (value < 0) {
    put_both('-');
  }
  while (n) {
    put_both(digits[--n]);
  }
}
