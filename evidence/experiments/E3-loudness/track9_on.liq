s = once(single("/home/nandan/projects/12-campus-radio/mystation/music/f86c155d463a.mp3"))
s = normalize(id="loudness", s)
clock.assign_new(sync="none", [s])
output.file(%wav, "/home/nandan/projects/12-campus-radio/evidence/experiments/E3-loudness/track9_on.wav", fallible=true, on_stop=shutdown, s)