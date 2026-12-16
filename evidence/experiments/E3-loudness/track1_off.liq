s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/148575c01f5d.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track1_off.wav", fallible=true, on_stop=shutdown, s)