#make color wheel wrap around so red hue is 0-10 and 170-180 (current fix is bad)
#wait key repeats (style)
#arduino response wait timeout (safety)
import cv2
import serial
import time
import sys
import numpy as np
from collections import deque


#values found for specific lighting using calibrate_color.py
color_ranges = {
    "red": (np.array([0, 100, 80]), np.array([10, 255, 255])),
    "red2": (np.array([170, 100, 80]), np.array([179, 255, 255])),
    "green": (np.array([40, 100, 80]), np.array([80, 255, 255])),
    "blue": (np.array([100, 100, 80]), np.array([130, 255, 255])),
    "white": (np.array([0, 0, 200]), np.array([179, 30, 255]))
}

h_roi = 495
w_roi = 350


class Tracker:
    def __init__(self, size=30, ratio=0.75):
        self.ratio = ratio
        self.detections = deque(maxlen=size)

    def update(self, reading):
        self.detections.append(reading)
        if len(self.detections) < self.detections.maxlen:
            return False

        if sum(self.detections) / len(self.detections) >= self.ratio:
            self.detections.clear()
            return True
        return False


def setup_arduino(port='COM5', baud=9600):
    try:
        arduino = serial.Serial(port, baud, timeout=1)
    except serial.SerialException as e:
        sys.exit(f"couldn't open {port}: {e}")
    time.sleep(2)  #arduino resets
    return arduino


def setup_camera():
    cap = cv2.VideoCapture(1)
    if not cap.isOpened():
        sys.exit("couldn't open camera")
    return cap


def setup_aruco():
    aruco_dict = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    parameters = cv2.aruco.DetectorParameters()
    detector = cv2.aruco.ArucoDetector(aruco_dict, parameters)
    return detector


def get_hsv_roi(frame, corners, ids):
    top_left = corners[np.where(ids == 0)[0][0]][0][2]
    top_right = corners[np.where(ids == 1)[0][0]][0][3]
    bottom_left = corners[np.where(ids == 2)[0][0]][0][1]
    bottom_right = corners[np.where(ids == 3)[0][0]][0][0]

    src = np.array([top_left, top_right, bottom_left, bottom_right], dtype=np.float32)
    dst = np.array([[0, 0], [w_roi, 0], [0, h_roi], [w_roi, h_roi]], dtype=np.float32) #35.355 mm x 50 mm physical zone for vision
    M = cv2.getPerspectiveTransform(src, dst)
    roi = cv2.warpPerspective(frame, M, (w_roi, h_roi))
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    return roi, hsv


def get_color(hsv, min_area=500):
    color = "misc"
    best_area = min_area

    for color_name, (lower, upper) in color_ranges.items():
        mask = cv2.inRange(hsv, lower, upper)
        mask = cv2.erode(mask, None, iterations=2)
        mask = cv2.dilate(mask, None, iterations=2)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        largest = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(largest)
        if area > best_area:
            color = color_name
            best_area = area

    if color == "red2":
        color = "red"

    return color


def object_present(hsv, background, threshold=30, min_area=500):
    diff = cv2.absdiff(hsv, background)
    diff_gray = cv2.cvtColor(cv2.cvtColor(diff, cv2.COLOR_HSV2BGR), cv2.COLOR_BGR2GRAY)

    mask = diff_gray > threshold
    mask = mask.astype(np.uint8) * 255
    mask = cv2.erode(mask, None, iterations=2)
    mask = cv2.dilate(mask, None, iterations=2)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return False
    area = max(contours, key=cv2.contourArea)
    return cv2.contourArea(area) > min_area


def main():
    arduino = setup_arduino()
    cap = setup_camera()
    detector = setup_aruco()

    tracker = Tracker()
    
    old_frame_counter = 0
    hsv = None
    roi = None
    background = None
    object_detected = False

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Error: couldn't read frame")
                break

            corners, ids, _ = detector.detectMarkers(frame)

            if arduino.in_waiting:
                line = arduino.readline().strip()
                if line == b"CLOSED":
                    object_detected = False
            
            if ids is not None and set(ids.flatten()) == {0,1,2,3}: #check if not None first so len() doesn't crash if ids is None
                roi, hsv = get_hsv_roi(frame, corners, ids)
                old_frame_counter = 0

                if background is None:
                    background = hsv.copy()
                    print("Background auto captured")

                if not object_detected and tracker.update(object_present(hsv, background)):
                    object_detected = True
                    color = get_color(hsv)
                    arduino.write((color + "\n").encode())
                    print(color)
            else:
                old_frame_counter += 1
                if old_frame_counter >= 300:
                    print("Aruco marker malfunction for 300 frames")
                    break

                if hsv is None or roi is None:
                    cv2.imshow("Aruco Marker Undetected Camera Feed", frame)
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
                    continue
            
            cv2.imshow("Warped Camera Feed", roi)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'): #escape if 'q' pressed and wait 1 millisecond for frame to load and such
                break
            elif key == ord('c'): #capture background
                background = hsv.copy()
                print("Background captured")
    finally:
        cap.release()
        cv2.destroyAllWindows()

    
if __name__ == "__main__":
    main()