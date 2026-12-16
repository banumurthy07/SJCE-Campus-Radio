import math
import random
import subprocess
import csv
from array import array
from pathlib import Path
from functools import lru_cache

OUT = Path("../generated-music")
OUT.mkdir(exist_ok=True)

RATE = 22050
COUNT = 18

titles = [
    "Morning Horizon",
    "Campus Sunrise",
    "Quiet Library",
    "Evening Reflections",
    "Open Skies",
    "Garden Walk",
    "Golden Hour",
    "Midnight Thoughts",
    "Gentle Rain",
    "New Beginnings",
    "Peaceful Journey",
    "Ocean Breeze",
    "Starlight",
    "Autumn Leaves",
    "Dreamscape",
    "Silent Valley",
    "Beyond Tomorrow",
    "Homeward Bound"
]

records = []

for index, title in enumerate(titles):
    rng = random.Random(20261211 + index)
    bpm = rng.randint(75, 115)
    root = 48 + rng.randint(0, 11)

    scale = rng.choice([
        [0, 2, 4, 5, 7, 9, 11],
        [0, 2, 3, 5, 7, 8, 10]
    ])

    progressions = [
        [0, 4, 5, 3],
        [0, 5, 3, 4],
        [0, 3, 1, 4],
        [0, 3, 5, 4]
    ]

    progression = rng.choice(progressions)
    samples = round(RATE * 30 / bpm)
    bars = math.ceil(300 * bpm / 240)
    duration = bars * 8 * samples / RATE

    output = OUT / f"original_{index+1:02d}.mp3"

    def pitch(degree, octave=0):
        return (
            root + scale[degree % 7]
            + 12 * (degree // 7 + octave)
        )

    @lru_cache(maxsize=128)
    def tone(note, voice):
        if note is None:
            return [0.0] * samples

        freq = 440 * 2 ** ((note - 69) / 12)
        result = []

        for i in range(samples):
            t = i / RATE
            attack = min(1, t / 0.025)
            release = min(
                1, (samples-i) / (RATE*0.04)
            )

            phase = 2 * math.pi * freq * t

            if voice == 0:
                sound = (
                    math.sin(phase)
                    + 0.2 * math.sin(2 * phase)
                ) / 1.2

            elif voice == 1:
                sound = math.sin(phase)

            else:
                sound = (
                    math.sin(phase)
                    + 0.3 * math.sin(3 * phase)
                ) / 1.3

            result.append(
                sound * attack * release
            )

        return result

    @lru_cache(maxsize=512)
    def mix(melody, bass, harmony):
        a = tone(melody, 0)
        b = tone(bass, 1)
        c = tone(harmony, 2)

        return array("h", (
            int(7000*x + 5000*y + 3000*z)
            for x, y, z in zip(a, b, c)
        )).tobytes()

    if not output.exists():
        temp = OUT / f"original_{index+1:02d}.part.mp3"

        print(
            f"Generating {index+1}/{COUNT}: {title}",
            flush=True
        )

        process = subprocess.Popen([
            "ffmpeg", "-y", "-v", "error",
            "-f", "s16le",
            "-ar", str(RATE),
            "-ac", "1",
            "-i", "pipe:0",
            "-af",
            f"afade=t=in:d=2,"
            f"afade=t=out:st={duration-3}:d=3",
            "-c:a", "libmp3lame",
            "-b:a", "64k",
            "-metadata", "title=" + title,
            "-metadata",
            "artist=SJCE Campus Radio",
            "-metadata",
            "album=Original Procedural Instrumentals",
            "-metadata",
            "comment=Locally synthesized music; no external samples",
            str(temp)
        ], stdin=subprocess.PIPE)

        motif = [0, 2, 4, 2, 1, 4, 5, 2]

        for bar in range(bars):
            if bar % 8 == 0:
                motif = [
                    rng.choice([0, 1, 2, 4, 5, 7])
                    for _ in range(8)
                ]

            chord = progression[bar % 4]

            if (bar // 16) % 2:
                chord = progression[(bar+1) % 4]

            for step in range(8):
                melody = (
                    pitch(chord+motif[step], 1)
                    if rng.random() > 0.18
                    else None
                )

                bass = (
                    pitch(chord, -1)
                    if step % 4 == 0
                    else pitch(chord+4, -1)
                    if step % 4 == 2
                    else None
                )

                harmony = pitch(
                    chord + 2*(step % 3)
                )

                process.stdin.write(
                    mix(melody, bass, harmony)
                )

        process.stdin.close()

        if process.wait() != 0:
            temp.unlink(missing_ok=True)
            raise RuntimeError("FFmpeg failed")

        temp.rename(output)

    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1",
        str(output)
    ]))

    records.append({
        "filename": output.name,
        "title": title,
        "artist": "SJCE Campus Radio",
        "source": "Local procedural synthesis",
        "duration_seconds": round(duration, 2),
        "permission": "Team authorization required"
    })

    with (OUT / "manifest.csv").open(
        "w", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=records[0].keys()
        )
        writer.writeheader()
        writer.writerows(records)

    print(
        f"COMPLETED: {title} | "
        f"{duration/60:.2f} min | "
        f"Total: "
        f"{sum(r['duration_seconds'] for r in records)/60:.2f} min",
        flush=True
    )

    tone.cache_clear()
    mix.cache_clear()

print("\n===== GENERATION COMPLETE =====")
print("Tracks:", len(records))
print("Total generated minutes:",
      round(sum(r["duration_seconds"]
                for r in records)/60, 2))
