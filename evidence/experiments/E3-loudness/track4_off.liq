s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/9af85d0f23c1.mp3"))

clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track4_off.wav", fallible=true, on_stop=shutdown, s)