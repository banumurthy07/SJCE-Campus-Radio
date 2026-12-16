# Mini Project 12 — Build the Campus Radio Channel with Liquidsoap

**Topics:** audio coding (MP3, AAC, Opus), loudness, streaming protocols (Icecast/ICY,
HLS), scheduling and playout automation, live contribution, broadcast operations
(dead air, logging, archiving). **Language:** Liquidsoap + Python. **Duration:**
2 weeks, teams of 3–4 (one "station engineer", one "programme manager", DJs).

## Problem statement

Launch an internet radio station for the college. It must play 24×7 without
supervision, run weekly shows, accept live DJs from anywhere on campus, take
listener requests, and be playable in a browser and on phones. Everything that
goes on air must be archived and logged. Use [Liquidsoap](https://www.liquidsoap.info/);
the reference tool `campusradio` generates the Liquidsoap script from a
`station.toml`. Your station must meet [INTERFACE.md](INTERFACE.md).

> Use music you are allowed to broadcast: your own recordings, college bands,
> Creative-Commons tracks (e.g. Free Music Archive, ccMixter) with attribution.

## Milestones

| # | Deliverable | Evidence |
|---|-------------|----------|
| M1 | Demo station runs (`make selftest`); explain every line of the generated `radio.liq` | annotated script |
| M2 | Real content: ≥ 2 h rotation, jingles, ≥ 3 shows in a weekly grid | `campusradio schedule` |
| M3 | Live DJ from another laptop with BUTT/Mixxx; automatic hand-back | screen recording |
| M4 | Web player (HLS) on a phone over campus Wi-Fi; Icecast in VLC | screenshots |
| M5 | 24-hour unattended run with archive + play log; uptime report | logs |
| M6 | Experiments + report | report |

## Experiments

1. **Latency.** Clap into the DJ microphone and measure the delay to (a) Icecast in
   VLC, (b) HLS in the browser, with `hls.segment_duration` 2, 4, 6 s. Explain each part.
2. **Codec listening test.** Encode the same 30 s of music as MP3 64/96/128k, AAC
   64/96k, Opus 32/48/64/96k (`ffmpeg`). Blind ABX with 5 listeners. At what bitrate does
   each codec become transparent? Relate to the psycho-acoustic model in the course.
3. **Loudness.** Measure integrated loudness (LUFS) of 10 tracks with
   `ffmpeg -af ebur128`. Compare the station output with `normalize` on/off. What does
   EBU R128 / the -16 LUFS streaming target recommend?
4. **Dead air.** Insert a track with 20 s of silence in the middle; connect a DJ who
   then goes silent. Show (with timestamps from the log) how the station recovers.
5. **Load.** How many simultaneous listeners can Icecast on a lab PC serve at 128 kbit/s?
   Test with 50–500 `curl` clients; watch CPU and network.

## Questions

1. Why does the live input interrupt immediately but requests wait for the end of a track?
   Which Liquidsoap parameter controls it?
2. What is ICY metadata and how does a player get the song title from an MP3 stream?
3. Why does Opus need 48 kHz? What does Liquidsoap do with our 44.1 kHz music?
4. HLS gives higher latency than Icecast. Why do large broadcasters still use it?
5. What would you need to add to make this a licensed broadcast (logs, royalties, IDs)?

## Stretch goals (pick one)

- A request web page (Liquidsoap `harbor.http.register` endpoint + HTML form) with rate limiting.
- Automatic hourly station ID using a time predicate.
- SRT input for an outside broadcast from the college fest (mini project 2/3 skills).
- Speech-to-text transcripts and searchable show archive (see mini project 8, Moonshine).
- Deploy AzuraCast and write a comparison with your Liquidsoap station.

## Grading

| Criterion | Weight |
|-----------|--------|
| Station works end-to-end (rotation, shows, live, requests, HLS, Icecast, archive) | 40% |
| Experiments and answers with evidence | 30% |
| Design/interface docs, reproducibility, 24 h run log | 20% |
| Stretch goal | 10% |
