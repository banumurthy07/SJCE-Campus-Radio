s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/8dfc299cf96a.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track3_off.wav", fallible=true, on_stop=shutdown, s)