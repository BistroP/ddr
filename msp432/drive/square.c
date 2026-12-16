// Drive in a square: forward, spin right 450 degrees (one full turn plus a corner), four times.
//
// The straight sides are timed (open loop). The turns use the wheel encoders: the robot keeps
// spinning until the estimated heading change reaches TURN_DEG.
//
// Run wheeltest first to check wheel directions. Then calibrate on the floor:
//   SIDE_MS - how long to drive straight for one side of the square
// The turns depend on COUNTS_PER_REV in odom.c, which differs from robot to robot.
// A chassis bump switch stops everything immediately. Use a large, clear, flat area.

#include "board.h"
#include "encoder.h"
#include "motor.h"
#include "odom.h"

#define SPEED 60              // percent duty for driving straight
#define SIDE_MS 500         // CALIBRATE: time per side
#define TURN_SPEED 50         // percent duty while turning
#define TURN_DEG 450          // degrees to spin at each corner
#define TURN_SLOW_ZONE_DEG 60 // for the last this many degrees, slow down to...
#define TURN_SLOW_SPEED 20    // ...this duty, so the robot does not coast past the target
#define TURN_TIMEOUT_MS 10000 // safety net in case the encoders report nothing
#define PAUSE_MS 400          // stand still between moves so the robot settles
#define ODOM_PERIOD_MS 20

static int turned_deg;    // degrees turned so far in this turn; keeps counting past 360
static int last_heading;
static int turn_ms;

// Runs once per millisecond during a turn. Returns nonzero when the turn is complete.
static int turn_done(void) {
  if (++turn_ms % ODOM_PERIOD_MS != 0) {
    return 0;
  }
  odom_update();

  // The odometry heading wraps around at 180, so add up the small changes instead.
  int heading = odom_heading_deg();
  int change = heading - last_heading;
  if (change > 180) change -= 360;
  if (change < -180) change += 360;
  turned_deg += change;
  last_heading = heading;

  if (TURN_DEG - turned_deg <= TURN_SLOW_ZONE_DEG) {
    motor_set(TURN_SLOW_SPEED, -TURN_SLOW_SPEED);
  }
  return turned_deg >= TURN_DEG;
}

static void turn_right(void) {
  odom_reset();  // heading counts from 0 for this turn
  turned_deg = 0;
  last_heading = 0;
  turn_ms = 0;
  // Right turn: left wheel forward, right wheel back.
  motor_run_until(TURN_SPEED, -TURN_SPEED, TURN_TIMEOUT_MS, turn_done);
}

int main(void) {
  board_init();
  motor_init();
  encoder_init();
  countdown(5);

  for (int side = 0; side < 4; side++) {
    motor_run_ms(SPEED, SPEED, SIDE_MS);
    motor_run_ms(0, 0, PAUSE_MS);
    turn_right();
    motor_run_ms(0, 0, PAUSE_MS);
  }
  motor_off();

  while (1) {
    led_toggle();
    delay_ms(500);
  }
}
