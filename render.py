"""Render a story to MP4: python render.py scripts/<story>.json [--output output/x.mp4] [--width ...]

The engine is the cartoon package (cartoon/scene/render.py has this command).
"""
from cartoon.scene.render import main

if __name__ == '__main__':
    main()
