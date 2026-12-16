s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/demo_song_01.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track10_off.wav", fallible=true, on_stop=shutdown, s)