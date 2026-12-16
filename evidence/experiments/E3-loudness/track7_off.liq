s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/dbf81e75acd1.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track7_off.wav", fallible=true, on_stop=shutdown, s)