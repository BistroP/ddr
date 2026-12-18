// Arrow demo: the robot drives to whichever arrow the laptop asks for.
//
// The field is a plus shape. Start the robot on the CENTRE, facing the UP arrow:
//
//                   U (0, +ARROW_UP_MM)
//   L (-ARROW_X_MM, 0)      C (0, 0)      R (+ARROW_X_MM, 0)
//                   D (0, -ARROW_DOWN_MM)
//
// The pad's play area (31 wide x 32 tall, inches) is split into thirds, so an arrow's middle is a third of the pad
// from the centre. On arriving at an arrow it "presses" it by sending "PRESS x y".
//
// It drives from wherever it thinks it is to the requested arrow, going backwards when that
// saves turning (so UP and DOWN are straight forward and back). A new command interrupts the
// current move. Position comes from the wheel encoders, so it drifts after many moves: put
// the robot back on the centre and send Z.
//
// Commands and replies: see link.h. It also sends "POS x y heading" ten times a second.
// A chassis bump switch stops everything until reset.

#include <math.h>

#include "board.h"
#include "encoder.h"
#include "link.h"
#include "motor.h"
#include "odom.h"

#define ARROW_X_MM 262        // centre of the pad to the middle of LEFT or RIGHT
#define ARROW_UP_MM 271       // centre of the pad to the middle of UP
#define ARROW_DOWN_MM 271     // centre of the pad to the middle of DOWN
#define DRIVE_SPEED 25        // percent duty while driving straight
#define TURN_SPEED 20         // percent duty while turning in place
#define TURN_SLOW_SPEED 17    // ...and for the last TURN_SLOW_ZONE_DEG degrees
#define TURN_SLOW_ZONE_DEG 24
#define TURN_MARGIN_DEG 1     // stop this early; the robot coasts a little
#define MIN_TURN_DEG 5        // smaller heading errors are steered out while driving
#define BACKWARD_OVER_DEG 100 // needing to turn more than this: drive backwards instead
#define ARRIVE_MM 30          // this close counts as already there
#define STEER_GAIN 2.5f       // percent power difference per degree of heading error
#define STEER_MAX_PCT 6
#define CHECK_MS 800          // by now the robot must be visibly moving
#define MOVE_TIMEOUT_MS 10000 // safety net for one turn or one straight drive
#define ODOM_PERIOD_MS 20
#define POS_PERIOD_MS 100

#define RAD_TO_DEG 57.2957795f
#define DEG_TO_RAD 0.0174532925f

static unsigned ms_ticks;
static unsigned step_ms;           // time spent in the current turn or drive
static const char *fault;          // why the last step failed, or 0

static int turn_target, turn_start, turn_dir;  // turn_dir: +1 clockwise, -1 anticlockwise
static float from_x, from_y, along_x, along_y; // start of the drive and its direction
static float drive_mm;
static int drive_heading, drive_speed;         // drive_speed is negative when backing up

static int wrap180(int deg) {
  while (deg > 180) deg -= 360;
  while (deg <= -180) deg += 360;
  return deg;
}

static void send_pos(void) {
  link_puts("POS ");
  link_put_int(odom_x_mm());
  link_puts(" ");
  link_put_int(odom_y_mm());
  link_puts(" ");
  link_put_int(odom_heading_deg());
  link_puts("\n");
}

// Once per millisecond, moving or not.
static int service(void) {
  ms_ticks++;
  if (ms_ticks % ODOM_PERIOD_MS == 0) {
    odom_update();
  }
  if (ms_ticks % POS_PERIOD_MS == 0) {
    send_pos();
  }
  return 0;
}

static void brake(int ms) {
  motor_run_until(0, 0, ms, service);
}

static int turn_done(void) {
  service();
  step_ms++;
  if (link_has_command()) return 1;
  if (ms_ticks % ODOM_PERIOD_MS != 0) return 0;

  int remaining = wrap180(turn_target - odom_heading_deg()) * turn_dir;
  if (remaining <= TURN_MARGIN_DEG) return 1;
  int turned = wrap180(odom_heading_deg() - turn_start) * turn_dir;
  if (step_ms >= CHECK_MS && turned < MIN_TURN_DEG) {
    fault = "noturn";
    return 1;
  }
  if (remaining <= TURN_SLOW_ZONE_DEG) {
    motor_set(turn_dir * TURN_SLOW_SPEED, -turn_dir * TURN_SLOW_SPEED);
  }
  return 0;
}

static int drive_done(void) {
  service();
  step_ms++;
  if (link_has_command()) return 1;
  if (ms_ticks % ODOM_PERIOD_MS != 0) return 0;

  float progress = ((float)odom_x_mm() - from_x) * along_x +
                   ((float)odom_y_mm() - from_y) * along_y;
  if (progress >= drive_mm) return 1;
  if (step_ms >= CHECK_MS && progress < 10.0f) {
    fault = "stall";
    return 1;
  }
  int drift = wrap180(odom_heading_deg() - drive_heading);
  if (drift > 25 || drift < -25) {
    fault = "drift";
    return 1;
  }
  int correction = (int)lroundf(STEER_GAIN * (float)drift);
  if (correction > STEER_MAX_PCT) correction = STEER_MAX_PCT;
  if (correction < -STEER_MAX_PCT) correction = -STEER_MAX_PCT;
  // Drifted clockwise: less left, more right. The same holds when reversing.
  motor_set(drive_speed - correction, drive_speed + correction);
  return 0;
}

// Drive to (x, y). Returns early if a new command arrives or a check fails.
static void go_to(int x, int y) {
  fault = 0;
  float dx = (float)(x - odom_x_mm());
  float dy = (float)(y - odom_y_mm());
  if (sqrtf(dx * dx + dy * dy) <= ARRIVE_MM) return;

  int bearing = (int)lroundf(atan2f(dx, dy) * RAD_TO_DEG);  // clockwise from "up"
  int turn = wrap180(bearing - odom_heading_deg());
  int backwards = turn > BACKWARD_OVER_DEG || turn < -BACKWARD_OVER_DEG;
  drive_heading = backwards ? wrap180(bearing + 180) : bearing;

  turn = wrap180(drive_heading - odom_heading_deg());
  if (turn > MIN_TURN_DEG || turn < -MIN_TURN_DEG) {
    turn_target = drive_heading;
    turn_start = odom_heading_deg();
    turn_dir = turn > 0 ? 1 : -1;
    step_ms = 0;
    motor_run_until(turn_dir * TURN_SPEED, -turn_dir * TURN_SPEED, MOVE_TIMEOUT_MS, turn_done);
    brake(200);
    if (fault || link_has_command()) return;
  }

  from_x = (float)odom_x_mm();
  from_y = (float)odom_y_mm();
  dx = (float)x - from_x;  // aim again: turning can shift the estimate a little
  dy = (float)y - from_y;
  drive_mm = sqrtf(dx * dx + dy * dy);
  along_x = sinf((float)bearing * DEG_TO_RAD);
  along_y = cosf((float)bearing * DEG_TO_RAD);
  drive_speed = backwards ? -DRIVE_SPEED : DRIVE_SPEED;
  step_ms = 0;
  motor_run_until(drive_speed, drive_speed, MOVE_TIMEOUT_MS, drive_done);
  brake(100);
}

static void reply(const char *word, char arrow) {
  char text[2] = {arrow, '\0'};
  link_puts(word);
  link_puts(text);
  link_puts("\n");
}

static void run(char command) {
  int x = 0, y = 0;
  switch (command) {
    case 'U': y = ARROW_UP_MM; break;
    case 'D': y = -ARROW_DOWN_MM; break;
    case 'L': x = -ARROW_X_MM; break;
    case 'R': x = ARROW_X_MM; break;
    case 'C': break;
    case 'S': brake(1); link_puts("STOPPED\n"); return;
    case 'Z': odom_reset(); link_puts("ZEROED\n"); return;
    // Lower case: "you are sitting on this arrow, facing up" (for two robots).
    case 'l': odom_reset(); odom_set(-ARROW_X_MM, 0); link_puts("ZEROED\n"); return;
    case 'r': odom_reset(); odom_set(ARROW_X_MM, 0); link_puts("ZEROED\n"); return;
    case 'u': odom_reset(); odom_set(0, ARROW_UP_MM); link_puts("ZEROED\n"); return;
    case 'd': odom_reset(); odom_set(0, -ARROW_DOWN_MM); link_puts("ZEROED\n"); return;
    default:  link_puts("HELLO arrows\n"); return;
  }

  reply("GOING ", command);
  unsigned began = ms_ticks;
  go_to(x, y);
  if (link_has_command()) return;  // replaced by a newer command

  if (fault) {
    link_puts("ERR ");
    link_puts(fault);
    link_puts("\n");
  } else {
    // "AT L 2140": arrived at LEFT, 2140 ms after the command.
    char text[2] = {command, '\0'};
    link_puts("AT ");
    link_puts(text);
    link_puts(" ");
    link_put_int((int)(ms_ticks - began));
    link_puts("\n");
    if (command != 'C') {
      // Press the arrow, saying where the wheels think we are (mm from the pad's centre).
      link_puts("PRESS ");
      link_put_int(odom_x_mm());
      link_puts(" ");
      link_put_int(odom_y_mm());
      link_puts("\n");
    }
  }
}

int main(void) {
  board_init();
  motor_init();
  link_init();
  encoder_init();
  odom_reset();
  led(1);

  while (1) {
    char command = link_take_command();
    if (command) {
      run(command);
    } else {
      brake(1);
    }
  }
}
