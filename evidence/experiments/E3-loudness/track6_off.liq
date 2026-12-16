s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/b775c28f9c0e.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track6_off.wav", fallible=true, on_stop=shutdown, s)