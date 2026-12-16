s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/30a6280a208a.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track2_off.wav", fallible=true, on_stop=shutdown, s)