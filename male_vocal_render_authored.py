"""Male-vocal LoRA sweep — AUDIO ONLY, with hand-authored sparse lyrics.

The LLM lyric path was broken (qwopus key lost its @iq4_xs suffix -> every lyric
fell back to one identical stub). Per the user, Claude authors the lyrics directly,
each track UNIQUE, in the channel's regular-flow STRICT-SPARSE style:
  [inst] -> one 2-line verse -> [inst] -> one 2-line chorus -> [inst]
  (sung lines under ~8 words; vocals are sparse accents over an instrumental bed)
Chester profile = cathartic / raw; Pendulum profile = anthemic rock-infused DnB.

No LLM is touched (lyrics are baked in below), so nothing contends with ACE for the
16 GB card. ACE loads ONCE with the liquid-DnB LoRA; the scale is switched in-place
(set_lora_scale) per LoRA step. Random seeds.

  PYTHONUTF8=1 D:/ai-music/.venv-ace15/Scripts/python.exe male_vocal_render_authored.py \
      --out-root output/male_vocal_sweep/sweep4
"""
import argparse
import os
import random
import sys
from pathlib import Path

os.environ["ALLOW_VOCALS"] = "1"   # render sung vocals despite INSTRUMENTAL_ONLY

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))

from music_channel import ace15
from music_channel.profiles import load_genre, is_instrumental

SCALES = [0.35, 0.38, 0.41, 0.44, 0.47, 0.50, 0.53, 0.56, 0.59, 0.62, 0.65, 0.68, 0.70]
PROFILES = ["liquid_dnb_male_chester", "liquid_dnb_male_pendulum"]
TRACKS = 3


def lyric(v1, v2, c1, c2):
    return (f"[inst]\n[verse]\n{v1}\n{v2}\n[inst]\n[chorus]\n{c1}\n{c2}\n[inst]\n")


# 39 each (13 scales x 3 tracks). Distinct per track. Strict sparse / regular-flow.
CHESTER = [lyric(*x) for x in [
    ("Quiet in the wreckage I remain", "Every swallowed word turns to flame",
     "I'm breaking out of the silence", "Screaming till the dark answers back"),
    ("Numb hands reach for a pulse", "Cold rooms where the feeling died",
     "Don't let me go numb again", "Pull me back from the edge"),
    ("Standing still behind the glass", "Watching selves I couldn't save",
     "Tear these walls down let me breathe", "I am more than my scars"),
    ("Static hums beneath my skin", "Holding a light through the night",
     "Hold the line don't let go", "Morning always finds the broken"),
    ("Every promise cracked and bled", "Carried the weight til I fell",
     "Burn it down and start again", "I won't go quiet tonight"),
    ("Shadows wearing my own face", "Running from the man I fear",
     "Let it break let it burn", "Still alive I will not fade"),
    ("Hollow where the love once lived", "Trading pieces of myself away",
     "Scream so the numbness breaks", "Feel the fire come alive"),
    ("Drowning deep inside my head", "Fighting for a breath of air",
     "Pull me up before I sink", "I am still here tonight"),
    ("Ghosts of who I used to be", "Won't let me close my eyes",
     "Break the cycle break the chain", "Rise out of the wreckage"),
    ("Longest night I've ever known", "Holding embers in my hands",
     "One more sunrise past the pain", "Far side of the dark"),
    ("War between the man and fear", "Every battle leaves a mark",
     "I am done with the violence", "Burning bridges holding me trapped"),
    ("Letting go a hand not there", "Reaching through the empty dark",
     "Wake me shake me from the grey", "I won't fade away"),
    ("Scars become the armor now", "Carry them into the storm",
     "Standing when the storm said fall", "Stronger than before I rise"),
    ("Shouting at a silent sky", "Never gives an answer back",
     "Echoes of a goodbye lost", "Words I never got to say"),
    ("Everything cracked and the light", "Found its way through the seams",
     "Let the light get in tonight", "Broken open undone again"),
    ("Built a house out of my blame", "Fire I never dared to name",
     "Let it carry me back home", "More than alone tonight"),
    ("Cold pulse flickers back to life", "Where there was only frost",
     "Find a heartbeat in the cold", "Prove that I'm alive"),
    ("Sleepless static fills the room", "Turns to fight inside my chest",
     "Done with weight done with the dark", "Tearing every wall apart"),
    ("Fading light I cup my hands", "Through the longest coldest hour",
     "Hold on til the morning comes", "Fragile hope is all I have"),
    ("Edge of giving up again", "Clawing back to feel the ground",
     "Don't let me fall tonight", "Catch me before I break"),
    ("Silence after everyone leaves", "Echo of an empty room",
     "Fill the quiet with a scream", "I am still breathing here"),
    ("Burning down the lie I was", "Every mask I wore dissolves",
     "Let the false version die", "True self rising from ash"),
    ("Storm inside refuses calm", "Thunder rolling through my bones",
     "Break me open let it rain", "Wash the numbness all away"),
    ("Map of scars across my chest", "Every line a war survived",
     "I am marked but I remain", "Living proof I made it"),
    ("Static screaming in my ears", "Drowning out my own heart",
     "Turn it down or turn it loose", "Either way I'm still alive"),
    ("Walls I built to keep me safe", "Now the cage I can't escape",
     "Tear them down to feel the air", "Breathe again for the first time"),
    ("Cold light of another dawn", "War I have to win again",
     "Tearing at the dark for light", "Holding on with bleeding hands"),
    ("Promise I could never keep", "Heavy stone around my neck",
     "Cut it loose and let me rise", "Free of every broken vow"),
    ("Ghost that wears my tired face", "Follows me through every room",
     "Turn around and face it down", "I am not afraid tonight"),
    ("Fragile thread of fading hope", "Holding through the longest dark",
     "Morning always finds its way", "Light returns to broken hands"),
    ("Numbness creeping through my veins", "Steals the colour from the world",
     "Scream until I feel again", "Burn the grey to ash"),
    ("Standing in my own debris", "Pieces of the man I was",
     "Build me new from broken parts", "Rise above the wreckage now"),
    ("Voice cracked open raw and torn", "Every note a wound I bare",
     "Let it bleed into the song", "Truth inside the broken sound"),
    ("Long way down and longer back", "Climbing out of my own dark",
     "Don't let go I'm almost there", "Reaching for the morning light"),
    ("Echoes of the things I lost", "Haunting every empty hall",
     "Let them go and let them rest", "I am lighter without them"),
    ("Fire in my chest won't die", "Burning through the coldest night",
     "Feed the flame and let it roar", "Proof that I'm still alive"),
    ("Shadow self I keep inside", "Whispers all the things I fear",
     "Drag it out into the light", "Watch it crumble watch it fade"),
    ("Breaking free from what I was", "Every chain begins to snap",
     "Run into the open dark", "Faster than my fear can chase"),
    ("Last light fading from the sky", "Holding embers in my fist",
     "One more breath one more dawn", "I will not go quiet"),
]]

PENDULUM = [lyric(*x) for x in [
    ("Engine roaring through the night", "Neon bleeding down the lane",
     "We are the sound that won't fall", "Riding lightning into dawn"),
    ("Bass drops like a falling sky", "City lights become a blur",
     "Turn it up and let it ride", "Anthem for the restless ones"),
    ("Speakers shaking through the dark", "Heartbeat locked into the break",
     "Rise up rise up never fall", "Stadium of stars tonight"),
    ("Static charge across my skin", "Pulse alive beneath the strobe",
     "We were built to burn this bright", "Crash the night and never stop"),
    ("Highway swallowing the dawn", "Headlights cut the falling rain",
     "Faster than the world can hold", "Breaking through the speed of sound"),
    ("Reese bass growling through the floor", "Lightning splits the open sky",
     "We are alive and we are loud", "Screaming into the machine"),
    ("Concrete trembling with the kick", "Crowd alive and reaching up",
     "Lift us higher than the storm", "Anthem rising from the dark"),
    ("Wired into the electric night", "Pulse synced to the breaking beat",
     "Tonight we own the falling sky", "Nothing left to lose tonight"),
    ("Sirens fading in the dark", "Engine screaming down the road",
     "We don't slow and we don't stop", "Born to ride the breaking storm"),
    ("Strobe light cutting through the haze", "Bodies moving like a wave",
     "Rise and fall and rise again", "We are the pulse tonight"),
    ("Voltage running through the crowd", "Bass line shaking through my chest",
     "Stand up tall and own the night", "Anthem for the wide awake"),
    ("Skyline burning electric blue", "Speed and sound become as one",
     "Faster harder never tame", "Crashing through the edge of dawn"),
    ("Thunder rolling through the bass", "Lightning in the synthline scream",
     "We are loud and we are free", "Riding chaos into light"),
    ("Midnight engine fully loud", "Tearing down the empty road",
     "We were made to chase the storm", "Outrun every fading star"),
    ("Drop hits like a tidal wave", "Floor erupts into the dark",
     "Higher higher take us up", "Anthem of the breaking dawn"),
    ("Reverb screaming through the night", "Crowd a thousand voices loud",
     "Stand and roar against the dark", "We will not be silenced now"),
    ("Neon rivers down the street", "Bass and rain become as one",
     "Ride the storm into the light", "Faster than the breaking day"),
    ("Electric pulse beneath the skin", "Beat that won't let go tonight",
     "We are alive and we are loud", "Burning brighter than the sun"),
    ("Speakers blown and still we ride", "Night alive with breaking sound",
     "Lift us up above the noise", "Anthem for the never tame"),
    ("Headlight beams across the storm", "Engine screaming for the dawn",
     "We don't stop we don't slow", "Crash into the morning light"),
    ("Synth lead soaring through the dark", "Lightning chasing down the bass",
     "Rise above and never fall", "We are louder than the storm"),
    ("Crowd alive electric bright", "Bass line shaking through the floor",
     "Tonight we burn against the night", "Anthem rising loud and free"),
    ("Strobe and thunder in the air", "Speed and sound and breaking light",
     "Higher than the falling sky", "We will ride this storm tonight"),
    ("Concrete pulse beneath our feet", "Voices roaring through the dark",
     "Stand and rise and never break", "Anthem for the wide awake"),
    ("Rain on glass and engine roar", "Neon streaking through the night",
     "Faster than the world can chase", "Burning bright until the dawn"),
    ("Bass drop shaking through my bones", "Sky alight with breaking sound",
     "We are alive we are the storm", "Riding lightning through the night"),
    ("Voltage screaming through the floor", "Crowd a wave of breaking light",
     "Lift us up and never down", "Anthem for the restless heart"),
    ("Engine howling down the lane", "Strobe light cutting through the dark",
     "We were born to chase the storm", "Outrun every dying star"),
    ("Reese bass tearing through the night", "Lightning in the synthline cry",
     "Rise and roar against the dark", "Louder than the breaking day"),
    ("Speed and thunder in the blood", "City burning electric bright",
     "We don't stop and we don't fall", "Crashing through the edge of night"),
    ("Floor alive with breaking bass", "Sky on fire with neon light",
     "Higher take us to the storm", "Anthem rising from the dark"),
    ("Headlights tearing through the rain", "Engine screaming for the dawn",
     "We are loud and we are free", "Riding chaos into light"),
    ("Synth scream soaring through the haze", "Bass line shaking through the crowd",
     "Stand and rise and never break", "We are the pulse tonight"),
    ("Thunder cracking through the beat", "Strobe light flooding through the dark",
     "Lift us higher than the storm", "Anthem of the wide awake"),
    ("Neon bleeding down the street", "Speed and sound become as one",
     "Faster than the breaking dawn", "We will ride this storm tonight"),
    ("Bass drop like a falling sky", "Crowd erupting into light",
     "Rise up rise up never fall", "Burning brighter than the sun"),
    ("Electric storm beneath the skin", "Pulse alive and breaking loud",
     "We were built to burn this bright", "Crash the night and never stop"),
    ("Engine roaring into dawn", "Lightning splitting through the dark",
     "We don't slow and we don't break", "Riding thunder into light"),
    ("Last drop hits and shakes the floor", "Sky alight with breaking sound",
     "Higher higher never down", "Anthem for the breaking dawn"),
]]

POOLS = {"liquid_dnb_male_chester": CHESTER, "liquid_dnb_male_pendulum": PENDULUM}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", required=True)
    ap.add_argument("--seed", type=int, default=20260621)
    args = ap.parse_args()

    out_root = Path(args.out_root)
    lyr_dir = out_root / "_lyrics"
    lyr_dir.mkdir(parents=True, exist_ok=True)

    genres = {}
    for p in PROFILES:
        g = load_genre(p)
        assert not is_instrumental(g), f"{p}: vocals not enabled (ALLOW_VOCALS missing?)"
        assert len(POOLS[p]) >= len(SCALES) * TRACKS, f"{p}: not enough authored lyrics"
        genres[p] = g

    # Slots in the same nested order as the sweep: profile -> scale -> track.
    # Each profile draws its own unique lyric per track index.
    slots = []
    for prof in PROFILES:
        idx = 0
        for scale in SCALES:
            for t in range(TRACKS):
                slots.append((prof, scale, t, POOLS[prof][idx]))
                idx += 1
    total = len(slots)
    print(f"[authored] profiles={PROFILES} scales={SCALES} tracks={TRACKS} TOTAL={total}",
          flush=True)

    # Persist every lyric to disk for the record.
    for prof, scale, t, lyr in slots:
        tag = f"s{scale:.2f}".replace(".", "p")
        (lyr_dir / f"{prof}_{tag}_t{t}.txt").write_text(lyr, encoding="utf-8")

    # ---- Render (ACE loaded once, DnB LoRA mounted, scale switched in-place) ----
    print(f"[authored] loading ACE + DnB LoRA ({ace15.DEFAULT_LORA}) @ {SCALES[0]}",
          flush=True)
    dit, llm = ace15.init_models(lora_path=ace15.DEFAULT_LORA, lora_scale=SCALES[0])
    rng = random.Random(args.seed)
    done = 0
    cur_scale = None
    for prof, scale, t, lyr in slots:
        if scale != cur_scale:
            print(f"[authored] set_lora_scale({scale}): {dit.set_lora_scale(scale)}",
                  flush=True)
            cur_scale = scale
        tag = f"s{scale:.2f}".replace(".", "p")
        out_dir = out_root / prof / tag
        out_dir.mkdir(parents=True, exist_ok=True)
        seed = rng.randint(0, 2**31 - 1)
        done += 1
        print(f"[authored] [{done}/{total}] {prof} {tag} t{t} seed={seed}", flush=True)
        dst = ace15.generate_one(dit, llm, genres[prof], lyr, out_dir, seed)
        print(f"Wrote {dst}", flush=True)

    print(f"[authored] DONE -> {out_root}", flush=True)


if __name__ == "__main__":
    main()
