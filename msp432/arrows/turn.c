// Turn demo: the robot stays put and turns on the spot, LEFT or RIGHT.
//
// Takes the same commands and sends the same replies as arrows.c (see link.h), so
// laptop/arrows.py and the Buckler bridge work unchanged. UP and DOWN do nothing.
// A chassis bump switch stops everything until reset.

#include "board.h"
#include "encoder.h"
#include "link.h"
#include "motor.h"
#include "odom.h"

#define TURN_DEG 90            // how far one arrow key turns it
#define TURN_SPEED 20          // percent duty
#define TURN_SLOW_SPEED 17     // ...and for the last TURN_SLOW_ZONE_DEG degrees
#define TURN_SLOW_ZONE_DEG 24
#define TURN_MARGIN_DEG 1      // stop this early; the robot coasts a little
#define CHECK_MS 800           // by now it must be visibly turning
#define TIMEOUT_MS 10000
#define ODOM_PERIOD_MS 20

static unsigned ms;            // time spent in this turn
static int start, target, dir; // degrees; dir is +1 clockwise (right), -1 anticlockwise
static int stuck;

static int wrap180(int deg) {
  while (deg > 180) deg -= 360;
  while (deg <= -180) deg += 360;
  return deg;
}

// Runs once per millisecond while turning; nonzero ends the turn.
static int turn_done(void) {
  if (link_has_command()) return 1;
  if (++ms % ODOM_PERIOD_MS != 0) return 0;

  odom_update();
  int remaining = wrap180(target - odom_heading_deg()) * dir;
  if (remaining <= TURN_MARGIN_DEG) return 1;
  if (ms >= CHECK_MS && wrap180(odom_heading_deg() - start) * dir < 5) {
    stuck = 1;
    return 1;
  }
  if (remaining <= TURN_SLOW_ZONE_DEG) {
    motor_set(dir * TURN_SLOW_SPEED, -dir * TURN_SLOW_SPEED);
  }
  return 0;
}

static void turn(char command) {
  dir = command == 'R' ? 1 : -1;
  odom_update();
  start = odom_heading_deg();
  target = wrap180(start + dir * TURN_DEG);
  ms = 0;
  stuck = 0;

  char name[2] = {command, '\0'};
  link_puts("GOING ");
  link_puts(name);
  link_puts("\n");

  motor_run_until(dir * TURN_SPEED, -dir * TURN_SPEED, TIMEOUT_MS, turn_done);
  motor_run_ms(0, 0, 200);
  if (link_has_command()) return;  // replaced by a newer command

  if (stuck) {
    link_puts("ERR noturn\n");
  } else {
    link_puts("AT ");
    link_puts(name);
    link_puts(" ");
    link_put_int((int)ms);
    link_puts("\n");
  }
}

// Ten times a second while idle, so the Buckler shows at once that it can hear the robot.
static void send_pos(void) {
  link_puts("POS ");
  link_put_int(odom_x_mm());
  link_puts(" ");
  link_put_int(odom_y_mm());
  link_puts(" ");
  link_put_int(odom_heading_deg());
  link_puts("\n");
}

int main(void) {
  unsigned idle_ms = 0;

  board_init();
  motor_init();
  link_init();
  encoder_init();
  odom_reset();
  led(1);

  while (1) {
    char command = link_take_command();
    if (command == 'L' || command == 'R') {
      turn(command);
    } else if (command == 'S') {
      link_puts("STOPPED\n");
    } else if (command == '?') {
      link_puts("HELLO arrows\n");
    }
    motor_run_ms(0, 0, 1);
    if (++idle_ms % 100 == 0) {
      odom_update();
      send_pos();
    }
  }
}
