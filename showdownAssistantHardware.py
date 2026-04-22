from machine import Pin
import time
import sys
import select

#assigning the buttons, they use a pull down network so it active high
button1 = Pin(10, Pin.IN, Pin.PULL_DOWN)
button2 = Pin(11, Pin.IN, Pin.PULL_DOWN)
button3 = Pin(12, Pin.IN, Pin.PULL_DOWN)
button4 = Pin(13, Pin.IN, Pin.PULL_DOWN)

#assigning the leds, they will be output
led1 = Pin(21, Pin.OUT)
led2 = Pin(20, Pin.OUT)
led3 = Pin(19, Pin.OUT)
led4 = Pin(18, Pin.OUT)

#make a list for ease of use to iterate later
leds = [led1, led2, led3, led4]
buttons = [button1, button2, button3, button4]

last_heartbeat = time.ticks_ms()
#how long of inactivty before the leds auto turn off
timeout_ms = 1500

# Track previous button states to detect press (not hold)
prev_states = [0, 0, 0, 0]

while True:
    # check for data from PC using stdin
    if select.select([sys.stdin], [], [], 0)[0]:
        line = sys.stdin.readline().strip()
        if line:
            last_heartbeat = time.ticks_ms()
            try:
                #make sure that its actually a number between 1-4 for each move
                led_number = int(line)
                if 1 <= led_number <= 4:
                    for led in leds:
                        led.value(0)
                    leds[led_number - 1].value(1)
                else:
                    for led in leds:
                        led.value(0)
            except ValueError:
                pass

    #Turn the leds of if inactive for too long
    if time.ticks_diff(time.ticks_ms(), last_heartbeat) > timeout_ms:
        for led in leds:
            led.value(0)

    # send the index of the button press back to the pc to actually 
    for i, btn in enumerate(buttons):
        current = btn.value()
        if current == 1 and prev_states[i] == 0:
            sys.stdout.write(f"{i + 1}\n")  # send 1-4 to PC
            last_heartbeat = time.ticks_ms()
        prev_states[i] = current

    time.sleep(0.01)