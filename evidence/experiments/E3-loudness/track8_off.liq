s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/ee4b779d806b.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track8_off.wav", fallible=true, on_stop=shutdown, s)