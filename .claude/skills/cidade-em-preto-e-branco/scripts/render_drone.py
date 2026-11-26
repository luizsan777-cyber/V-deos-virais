#!/usr/bin/env python3
import argparse
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = (1280, 720)
FPS = 24
SECONDS = 5
INK = '#1d1d1d'
ASSETS = Path(__file__).resolve().parent.parent / 'assets'


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    return t * t * (3 - 2 * t)


def ankle(offset, time, speed):
    cycle = 0.84
    stance = 0.58
    position = (time + offset) / cycle
    phase = position % 1
    travel = cycle * speed
    reach = travel * stance / 2
    if phase < stance:
        return reach - travel * phase, 0
    flight = (phase - stance) / (1 - stance)
    return lerp(-reach, reach, ease(flight)), 17 * math.sin(math.pi * flight)


def portrait(t, speed):
    # Work at double size to keep drawing edges clean through the camera move.
    art = Image.new('RGBA', (208, 352))
    d = ImageDraw.Draw(art)
    phase = 2 * math.pi * t / 0.84
    bob = 2.0 * math.cos(phase * 2)

    def px(points):
        return [(round(x * 2), round(y * 2)) for x, y in points]

    def polygon(points, color, width=1):
        p = px(points)
        d.polygon(p, fill=color)
        d.line(p + [p[0]], fill=INK, width=2 * width, joint='curve')

    def line(points, color, width=1):
        d.line(px(points), fill=color, width=round(2 * width), joint='curve')

    def oval(bbox, color, width=1):
        a, b, c, e = bbox
        d.ellipse((round(a*2), round(b*2), round(c*2), round(e*2)), fill=color, outline=INK, width=2*width)

    def limb(points, color, width):
        line(points, INK, width + 3)
        line(points, color, width)

    def leg(offset, shade):
        dx, lift = ankle(offset, t, speed)
        hip = (52, 102 + bob)
        foot = (52 + dx, 160 - lift)
        knee = ((hip[0] + foot[0]) / 2 + 5 + lift * 0.35, (hip[1] + foot[1]) / 2 - 1)
        limb([hip, knee, foot], shade, 10)
        x, y = foot
        polygon([(x-6,y-4),(x+4,y-4),(x+7,y+1),(x+14,y+2),(x+15,y+6),(x-6,y+6)], '#373737')

    def arm(offset, color):
        swing = -math.sin(phase + offset)
        shoulder = (55, 65 + bob)
        elbow = (54 + 14*swing, 84 + bob)
        wrist = (57 + 27*swing, 99 + bob - 6*max(swing,0))
        limb([shoulder, elbow, wrist], color, 8)
        x, y = wrist
        oval((x-4,y-2,x+4,y+7), '#d6d6d6')

    leg(.42, '#606060')
    arm(math.pi, '#626262')
    leg(0, '#969696')
    polygon([(43,51+bob),(60,52+bob),(66,69+bob),(64,86+bob),(67,108+bob),
             (49,111+bob),(39,106+bob),(42,89+bob),(37,71+bob)], '#777777')
    polygon([(41,58+bob),(32,61+bob),(29,74+bob),(32,96+bob),(42,98+bob),(46,89+bob),(44,65+bob)], '#414141')
    line([(36,66+bob),(35,89+bob)], '#ababab', 1)
    oval((41,18+bob,70,52+bob), '#e6e6e6')
    polygon([(62,33+bob),(73,40+bob),(65,43+bob),(57,40+bob)], '#e6e6e6')
    polygon([(44,50+bob),(42,45+bob),(36,39+bob),(37,27+bob),(41,18+bob),
             (53,14+bob),(64,16+bob),(70,21+bob),(70,28+bob),(61,27+bob),
             (52,29+bob),(50,43+bob),(48,50+bob)], '#323232')
    line([(61,35+bob),(64,35+bob)], INK, 1.2)
    line([(62,46+bob),(66,46+bob)], INK, 0.9)
    arm(0, '#858585')
    line([(48,101+bob),(62,101+bob)], '#b7b7b7', 1)
    return art.resize((104, 176), Image.Resampling.LANCZOS)


def ffmpeg_executable():
    installed = shutil.which('ffmpeg')
    if installed:
        return installed
    try:
        import imageio_ffmpeg
    except ImportError as error:
        raise SystemExit('FFmpeg indisponível. Use FFmpeg no PATH ou imageio-ffmpeg.') from error
    return imageio_ffmpeg.get_ffmpeg_exe()


def camera(t, x):
    wide = ease(t / (SECONDS - 1 / FPS))
    zoom = lerp(1.92, 1.0, wide)
    width = round(SIZE[0] / zoom)
    height = round(SIZE[1] / zoom)
    center_x = lerp(x + 91, SIZE[0] / 2, wide)
    center_y = lerp(516, SIZE[1] / 2, wide)
    left = min(SIZE[0] - width, max(0, round(center_x - width / 2)))
    top = min(SIZE[1] - height, max(0, round(center_y - height / 2)))
    return left, top, left + width, top + height


def render(output):
    output.parent.mkdir(parents=True, exist_ok=True)
    background = Image.open(ASSETS / 'rua-do-teste.jpg').convert('RGBA')
    args = [ffmpeg_executable(), '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt',
            'rgb24', '-s', '1280x720', '-r', str(FPS), '-i', 'pipe:0', '-an', '-c:v',
            'libx264', '-preset', 'fast', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags',
            '+faststart', str(output)]
    speed = 89
    with subprocess.Popen(args, stdin=subprocess.PIPE) as encoder:
        for index in range(FPS * SECONDS):
            t = index / FPS
            x = 353 + speed * t
            floor = 679
            scene = background.copy()
            shadow = Image.new('RGBA', SIZE)
            ImageDraw.Draw(shadow).ellipse((x-36,floor-3,x+36,floor+4), fill=(10,10,10,62))
            scene.alpha_composite(shadow)
            scene.alpha_composite(portrait(t, speed), (round(x - 52), floor - 166))
            frame = scene.crop(camera(t, x)).resize(SIZE, Image.Resampling.BICUBIC).convert('RGB')
            encoder.stdin.write(frame.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise SystemExit('O FFmpeg não conseguiu gravar o MP4.')
    print(output.resolve())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Caminhada 2D em plano ascendente de cinco segundos')
    parser.add_argument('--output', default='Teste_Drone_2D_5s.mp4', type=Path)
    render(parser.parse_args().output)
