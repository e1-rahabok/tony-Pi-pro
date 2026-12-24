#!/usr/bin/env python3
"""Turn one recording of E2 into one greeting video for each person. Needs ffmpeg.

Usage:  python tools/greeting_videos.py RECORDING CLIPS_FOLDER OUTPUT_FOLDER [--beeps 3.2,21.5]

The recording holds the personal performance first and the LinkedIn performance second (tools/greeting_moves.py).
Each starts with a beep. The sound of the recording is replaced by the voice clips:
  t_hi_<name>.wav, t_behalf.wav, t_merry.wav        one video for each t_hi_ file
  t_linkedin_1.wav, t_linkedin_2.wav, t_linkedin_3.wav
The LinkedIn video also gets captions, because many people watch with the sound off."""
import glob, os, re, subprocess, sys, tempfile

from greeting_moves import END, PHRASES

SKIP = 0.35                # the beep itself is cut off the start
CAPTIONS = ("Hi, I'm E2, E1's little robot.", "Wishing you all the blessings of Christmas,", "and a well-deserved holiday!")


def find_beeps(video):
    """Start times of the 1200 Hz beeps."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", video, "-vn", "-af",
                          "bandpass=f=1200:width_type=h:w=60,bandpass=f=1200:width_type=h:w=60,silencedetect=n=-30dB:d=0.3",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    h, m, sec = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    last = int(h) * 3600 + int(m) * 60 + float(sec) - 1.0          # silence that lasts to the end also reports an "end"
    return [float(t) for t in re.findall(r"silence_end: ([\d.]+)", out) if float(t) < last]


def srt_time(t):
    ms = int(round(t * 1000))
    return "00:00:%02d,%03d" % (ms // 1000, ms % 1000)


def make(video, beep, kind, clips, target, captions=None):
    starts = [t - SKIP for t in PHRASES[kind]]
    length = END[kind] - SKIP + 0.8
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % (beep + SKIP), "-t", "%.3f" % length, "-i", os.path.abspath(video)]
    for c in clips:
        cmd += ["-i", os.path.abspath(c)]
    mix = ";".join("[%d:a]adelay=%d:all=1[a%d]" % (i + 1, int(starts[i] * 1000), i) for i in range(len(clips)))
    mix += ";" + "".join("[a%d]" % i for i in range(len(clips))) + "amix=inputs=%d:normalize=0,apad,aresample=48000[a]" % len(clips)
    with tempfile.TemporaryDirectory() as work:            # ffmpeg reads the captions from here: no Windows path to escape
        picture = "[0:v]format=yuv420p[v]"
        if captions:
            with open(os.path.join(work, "c.srt"), "w", encoding="utf-8") as f:
                for i, text in enumerate(captions):
                    end = starts[i + 1] if i + 1 < len(starts) else length
                    f.write("%d\n%s --> %s\n%s\n\n" % (i + 1, srt_time(starts[i]), srt_time(end), text))
            picture = "[0:v]format=yuv420p,subtitles=c.srt:force_style='FontSize=14,Outline=1,MarginV=40'[v]"
        cmd += ["-filter_complex", picture + ";" + mix, "-map", "[v]", "-map", "[a]", "-t", "%.3f" % length,
                "-c:v", "libx264", "-crf", "22", "-c:a", "aac", "-movflags", "+faststart", os.path.abspath(target)]
        subprocess.run(cmd, check=True, cwd=work)


def main(args):
    beeps = None
    if "--beeps" in args:
        i = args.index("--beeps")
        beeps = [float(t) for t in args[i + 1].split(",")]
        del args[i:i + 2]
    if len(args) != 3:
        print(__doc__)
        return 2
    video, folder, out = args
    beeps = beeps or find_beeps(video)
    if len(beeps) != 2:
        print("Expected 2 beeps, found %s. Give them with --beeps." % beeps)
        return 1
    os.makedirs(out, exist_ok=True)
    clip = lambda name: os.path.join(folder, "t_%s.wav" % name)
    for hi in sorted(glob.glob(clip("hi_*"))):
        name = os.path.basename(hi)[len("t_hi_"):-len(".wav")]
        make(video, beeps[0], "personal", [hi, clip("behalf"), clip("merry")], os.path.join(out, "Christmas-%s.mp4" % name))
        print("Christmas-%s.mp4" % name)
    make(video, beeps[1], "linkedin", [clip("linkedin_%d" % n) for n in (1, 2, 3)], os.path.join(out, "Christmas-LinkedIn.mp4"),
         CAPTIONS)
    print("Christmas-LinkedIn.mp4")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
