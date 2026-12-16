// Command link for the arrow demo. A command is one text line, "GO x", where x is
//   L R U D  drive to that arrow        C  back to the centre
//   S        stop                       Z  "I am at the centre facing up now"
//   ?        are you there?
// It can arrive from the Buckler (P3.2, which got it over Bluetooth) or from the laptop over
// the LaunchPad's own USB cable. Replies go out on both.
#pragma once

void link_init(void);            // call instead of uart_init()
int  link_has_command(void);     // nonzero if a command is waiting
char link_take_command(void);    // the newest command letter, or 0 if none
void link_puts(const char *s);
void link_put_int(int value);
