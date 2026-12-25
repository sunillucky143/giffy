
import cv2
import numpy as np
import argparse
import sys
import time
import os

# Dense typography / halftone character palette
PALETTE = "  .,:;i1tfLCG08@"

def create_art(frame, width=140):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    h, w = gray.shape
    height = max(1, int(h / w * width * 0.48))

    gray = cv2.resize(
        gray,
        (width, height),
        interpolation=cv2.INTER_AREA
    )

    # Increase contrast
    gray = cv2.convertScaleAbs(
        gray, alpha=1.5, beta=-35
    )

    # Generate horizontal scanlines
    result = []

    for y in range(height):
        line = ""

        for x in range(width):
            brightness = int(gray[y, x])

            # Horizontal stripe modulation
            if y % 2 == 1:
                brightness = int(brightness * 0.65)

            # Organic horizontal distortion
            noise = np.random.randint(-12, 13)
            brightness = np.clip(
                brightness + noise, 0, 255
            )

            # Convert brightness into character
            index = int(
                brightness / 255 * (len(PALETTE) - 1)
            )

            char = PALETTE[index]

            # Occasional broken scanline texture
            if y % 4 == 0 and x % 17 == 0:
                char = " "

            line += char

        result.append(line)

    return "\n".join(result)


def image_mode(path, width):
    image = cv2.imread(path)

    if image is None:
        print("Image could not be loaded.")
        return

    print(create_art(image, width))


def video_mode(path, width):
    video = cv2.VideoCapture(path)

    if not video.isOpened():
        print("Video could not be loaded.")
        return

    fps = video.get(cv2.CAP_PROP_FPS)

    if not fps or fps <= 0:
        fps = 24

    delay = 1 / fps

    # Hide cursor and clear screen
    print("\033[2J\033[?25l", end="")

    try:
        while True:
            start = time.perf_counter()

            success, frame = video.read()

            if not success:
                # Restart video
                video.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            art = create_art(frame, width)

            # Update existing terminal frame
            sys.stdout.write("\033[H" + art)
            sys.stdout.flush()

            elapsed = time.perf_counter() - start
            time.sleep(max(0, delay - elapsed))

    except KeyboardInterrupt:
        pass

    finally:
        video.release()
        print("\033[?25h\033[0m\n")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("file")
    parser.add_argument("--width", type=int, default=140)

    args = parser.parse_args()

    extension = os.path.splitext(args.file)[1].lower()

    videos = [
        ".mp4", ".mov", ".avi", ".mkv", ".webm"
    ]

    if extension in videos:
        video_mode(args.file, args.width)
    else:
        image_mode(args.file, args.width)


if __name__ == "__main__":
    main()

