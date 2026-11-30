# Object Sorting Robot

A camera-guided sorting robot. A Python/OpenCV program watches a small vision zone, decides what colour an object is, and sends the colour to an Arduino over serial so a servo gate can drop the object into the right bin.

> Status: work in progress. The vision pipeline runs end to end. The Arduino firmware has the gate servo and stepper set up, but command parsing and bin selection are still to be written (see TODOs).

## How it works

```
camera -> ArUco corners -> perspective warp -> background diff -> HSV colour -> serial -> Arduino -> gate / bins
```

1. **Vision zone.** Four ArUco markers (DICT_4X4_50, ids 0-3) mark the corners. A perspective transform warps that region into a fixed 350 x 495 px top-down view, so colour thresholds do not depend on camera angle.
2. **Object detection.** The first frame becomes the background (press `c` to recapture). An object counts as present when background subtraction finds a large enough blob in at least 75% of the last 30 frames, which filters out flicker.
3. **Colour classification.** HSV masks for red (which wraps the hue wheel), green, blue and white. The largest matching area wins, otherwise the object is `misc`.
4. **Serial.** The colour name is sent as a line of text at 9600 baud. The Arduino replies `CLOSED` when the gate has finished, which re-arms detection.

## Files

| Path | What it is |
|---|---|
| `vision/camera.py` | main vision loop and serial link |
| `vision/calibrate_color.py` | measures HSV ranges under your lighting (press `c` on a sample and it prints lower and upper bounds) |
| `sorting_robot/sorting_robot.ino` | Arduino entry point |
| `sorting_robot/gate.cpp` | servo gate (pin 7) |
| `sorting_robot/stepper_pot.cpp` | stepper (2038 steps per revolution) for the bin disc |

The mechanism (chute, rotary disc and three bins) was modelled in Fusion.

## Run

```sh
pip install opencv-contrib-python numpy pyserial
python vision/calibrate_color.py   # tune colour ranges for your lighting first
python vision/camera.py            # q to quit, c to recapture the background
```

Edit the serial port (`COM5`) and camera index (`1`) in `vision/camera.py` for your setup. The colour ranges in `camera.py` were measured for one lighting setup, so recalibrate when lighting changes.

## TODOs

- Parse the colour command on the Arduino and rotate the disc to the matching bin.
- Wrap the red hue range cleanly instead of using a second `red2` range.
- Add a timeout when waiting for the Arduino reply.
