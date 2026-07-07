"""matchering_master.py -- REFERENCE-MATCH mastering (the Mixea/LANDR-style approach).

Matches the target's spectrum + loudness to a real commercial master (matchering 2.x), then
loudnorm-finishes to our -14 LUFS delivery. This is the "intelligent mastering engine" path:
instead of measure->EQ-move, it imprints a real reference's tonal curve directly onto the take.
Grade the output with master_grade.py to compare against the loop/stem approaches.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY matchering_master.py TARGET.flac --ref REFERENCE.flac --out OUT.flac [--lufs -14]
"""
import os, sys, argparse, subprocess, tempfile
import matchering as mg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--ref", required=True, help="a real commercial master to match")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lufs", type=float, default=-14.0)
    a = ap.parse_args()

    mg.log(print)
    tmp = a.out + ".matched.wav"
    mg.process(target=a.target, reference=a.ref, results=[mg.pcm24(tmp)])  # spectrum+loudness match

    # matchering delivers at the reference's (hot) loudness; finish to our streaming target
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp,
                    "-af", f"loudnorm=I={a.lufs}:TP=-1:LRA=11", a.out], check=True)
    os.remove(tmp)
    print(f"matchering master -> {a.out}")


if __name__ == "__main__":
    main()
