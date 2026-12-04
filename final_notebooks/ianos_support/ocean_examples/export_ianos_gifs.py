"""Export compact looping GIF copies of Ianos or reference-month anomaly MP4s.

Default: 1280x720, 12fps, 18 seconds, 256-colour fixed palette per movie.
GIF delay quantization to hundredths of a second produces 80/90ms frames
at requested 12fps. Verify actual delays, duration and every decoded frame.
"""

import argparse
import json
import shutil
import subprocess
from collections import Counter

from PIL import Image

from animate_ianos_cl7 import ROOT, sha256
from download_and_plot import save_json


def export(mode, fps, width, reference_month=False):
    stem=(f"reference_month_pre_ianos_delta_{mode}_stride2_en" if reference_month else
          f"ianos_cl7_temperature_anomaly_{mode}_stride2_en")
    source=ROOT/f"{stem}.mp4"
    target=ROOT/f"{stem}.gif"
    palette=ROOT/f"video_frame_{stem}_gif_palette.png"
    common=[shutil.which("ffmpeg"),"-y","-loglevel","error"]
    spatial=f"fps={fps},scale={width}:-1:flags=lanczos"
    subprocess.run(common+["-i",str(source),"-vf",spatial+",palettegen=stats_mode=diff:max_colors=256",
                            "-frames:v","1",str(palette)],check=True)
    subprocess.run(common+["-i",str(source),"-i",str(palette),"-filter_complex",
                            f"[0:v]{spatial}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
                            "-gifflags","+offsetting+transdiff","-loop","0",str(target)],check=True)
    durations=[]
    with Image.open(target) as gif:
        frames=gif.n_frames;size=gif.size;loop=gif.info.get("loop")
        for i in range(frames):
            gif.seek(i);gif.load()
            durations.append(gif.info.get("duration",0))
            if i==frames//2:
                gif.convert("RGB").save(ROOT/f"video_frame_{stem}_gif_preview.png")
    assert all(value>0 for value in durations)
    # Enforce the user's <=24fps even at the shortest actual encoded delay.
    assert 1000/min(durations)<=24
    seconds=sum(durations)/1000
    assert abs(seconds-18)<=.1
    assert loop==0 and size[0]==width
    result={"gif_file":target.name,"bytes":target.stat().st_size,"width":size[0],"height":size[1],
            "frames":frames,"requested_fps":fps,"actual_average_fps":frames/seconds,"maximum_instantaneous_fps":1000/min(durations),
            "frame_delays_ms":dict(Counter(durations)),"duration_seconds":seconds,"loop":"infinite",
            "source_mp4":source.name,"source_mp4_sha256":sha256(source),
            "palette":"256-colour global palette; ordered Bayer dithering; GIF is a visual copy, quantitative data unchanged in source",
            "content":"Same UTC source-field clock, six depths and temperature scale as reference-month MP4; no cyclone overlays" if reference_month else "Same UTC frame clock, six depths, temperature scale and track phases as latest MP4",
            "target_usage":"Insert as an image into Google Slides/Docs; no external video host required"}
    save_json(ROOT/f"{stem}_gif_manifest.json",result)
    print(json.dumps(result,indent=2),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fps",type=int,default=12)
    parser.add_argument("--width",type=int,default=1280)
    parser.add_argument("--mode",choices=["daily","initial","both"],default="both")
    parser.add_argument("--reference-month",action="store_true",help="Export the reference-month videos instead of Ianos")
    args=parser.parse_args()
    # With centisecond timing, requested 24fps can create 30ms (>24fps)
    # frames; choose rates whose shortest quantized delay stays >=50ms.
    if not 1<=args.fps<=20:parser.error("GIF rate must be 1..20 fps to respect <=24fps with centisecond timing")
    if args.width<640 or args.width%2:parser.error("Choose an even width >=640")
    if not shutil.which("ffmpeg"):parser.error("ffmpeg is required")
    for mode in (["daily","initial"] if args.mode=="both" else [args.mode]):
        export(mode,args.fps,args.width,args.reference_month)


if __name__=="__main__":
    main()
