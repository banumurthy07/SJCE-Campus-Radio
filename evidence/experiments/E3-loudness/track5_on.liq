s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/a21bc10de14f.mp3"))
s = normalize(id="loudness", s)
clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track5_on.wav", fallible=true, on_stop=shutdown, s)