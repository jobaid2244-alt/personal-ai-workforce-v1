import subprocess
from PIL import Image
p=Image.new("RGB",(1296,768))
for i,f in enumerate([0,32,64,94,110,128,143,152,164,185,211,225]):
 a=Image.frombytes("RGB",(288,512),subprocess.check_output(["v4/kai.exe","288",str(f)]))
 p.paste(a.resize((216,384)),(i%6*216,i//6*384))
p.save('proof4.jpg',quality=94)

