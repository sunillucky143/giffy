
import cv2
import numpy as np
import argparse
import sys
import time
import os

# ==========================================
# CHARACTER PALETTES
# ==========================================

PALETTE_2D = "  .,:;i1tfLCG08@"
PALETTE_3D = "  .,:;irsXA253hMHGS#9B&@"


# ==========================================
# 2D HALFTONE RENDERER
# ==========================================

def create_art(frame, width=140):

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    h, w = gray.shape
    height = max(1, int(h / w * width * 0.48))

    gray = cv2.resize(
        gray,
        (width, height),
        interpolation=cv2.INTER_AREA
    )

    gray = cv2.convertScaleAbs(
        gray,
        alpha=1.5,
        beta=-35
    )

    result = []

    for y in range(height):

        line = ""

        for x in range(width):

            brightness = int(gray[y, x])

            # Horizontal scanline effect
            if y % 2 == 1:
                brightness = int(brightness * 0.65)

            brightness = np.clip(brightness, 0, 255)

            index = int(
                brightness / 255 * (len(PALETTE_2D) - 1)
            )

            line += PALETTE_2D[index]

        result.append(line)

    return "\n".join(result)


# ==========================================
# 3D EMBOSSED HALFTONE RENDERER
# ==========================================

def create_3d_art(frame, width=140):

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    h, w = gray.shape
    height = max(1, int(h / w * width * 0.48))

    gray = cv2.resize(
        gray,
        (width, height),
        interpolation=cv2.INTER_AREA
    )

    # Normalize brightness into a depth map
    depth = gray.astype(np.float32) / 255.0

    # Calculate surface gradients
    dy, dx = np.gradient(depth)

    # Surface depth strength
    strength = 5.0

    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(depth)

    # Normalize surface normals
    length = np.sqrt(nx**2 + ny**2 + nz**2)

    nx /= length
    ny /= length
    nz /= length

    # Directional light
    light = np.array([-0.5, -0.6, 0.8])
    light /= np.linalg.norm(light)

    # Calculate diffuse lighting
    diffuse = (
        nx * light[0] +
        ny * light[1] +
        nz * light[2]
    )

    diffuse = np.clip(diffuse, 0, 1)

    # Ambient lighting and shadows
    shading = 0.25 + 0.85 * diffuse

    rendered = depth * shading
    rendered = np.clip(rendered, 0, 1)

    # Convert shaded pixels to characters
    indexes = (
        rendered * (len(PALETTE_3D) - 1)
    ).astype(int)

    result = []

    for y in range(height):

        line = ""

        for x in range(width):

            line += PALETTE_3D[indexes[y, x]]

        result.append(line)

    return "\n".join(result)


# ==========================================
# IMAGE MODE
# ==========================================

def image_mode(path, width, renderer):

    image = cv2.imread(path)

    if image is None:
        print("Error: Could not load image.")
        return

    art = renderer(image, width)

    print("\033[2J\033[H", end="")
    print(art)


# ==========================================
# VIDEO MODE
# ==========================================

def video_mode(path, width, renderer):

    video = cv2.VideoCapture(path)

    if not video.isOpened():
        print("Error: Could not open video.")
        return

    fps = video.get(cv2.CAP_PROP_FPS)

    if not fps or fps <= 0:
        fps = 24

    delay = 1 / fps

    # Clear screen and hide cursor
    print("\033[2J\033[?25l", end="")

    try:

        while True:

            start = time.perf_counter()

            success, frame = video.read()

            if not success:

                # Restart video for looping
                video.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            art = renderer(frame, width)

            # Move cursor to top-left
            sys.stdout.write("\033[H")

            # Render frame
            sys.stdout.write(art)

            sys.stdout.flush()

            elapsed = time.perf_counter() - start

            time.sleep(max(0, delay - elapsed))

    except KeyboardInterrupt:

        print("\nAnimation stopped.")

    finally:

        video.release()

        # Restore terminal cursor
        print("\033[?25h\033[0m")


# ==========================================
# MAIN PROGRAM
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="2D / 3D Terminal Halftone Art Generator"
    )

    parser.add_argument(
        "file",
        help="Input image or video file"
    )

    parser.add_argument(
        "--width",
        type=int,
        default=140,
        help="Terminal rendering width"
    )

    parser.add_argument(
        "--3d",
        dest="use_3d",
        action="store_true",
        help="Enable 3D embossed rendering"
    )

    args = parser.parse_args()

    if args.width < 10:
        parser.error("Width must be at least 10")

    if not os.path.isfile(args.file):
        parser.error("File does not exist")

    extension = os.path.splitext(args.file)[1].lower()

    video_formats = [
        ".mp4",
        ".mov",
        ".avi",
        ".mkv",
        ".webm"
    ]

    # Select renderer
    renderer = (
        create_3d_art if args.use_3d
        else create_art
    )

    print(
        "Rendering mode:",
        "3D" if args.use_3d else "2D"
    )

    if extension in video_formats:

        video_mode(
            args.file,
            args.width,
            renderer
        )

    else:

        image_mode(
            args.file,
            args.width,
            renderer
        )


if __name__ == "__main__":
    main()

