import asyncio, pathlib, subprocess, urllib.request, json, re


rows=[
('cc62963e-3db5-4c86-99f8-a52e4bbcd41f/0-15f8e8e96cac.png','Kai','Everyone in my world gets a power when they turn sixteen. Today was my turn. I thought my life was finally about to change.'),
('6d06a29c-3280-4ff7-986f-18782079c478/0-d95664203f6d.png','Announcer','Mia. Healing ability. Power level: seven hundred and twenty. Rank D.'),
('654fa3ba-94e1-4695-8f30-87d0797a0c5b/0-57b52f610b3c.png','Announcer','Axel. Lightning ability. Power level: nine thousand eight hundred. Rank A.'),
('f8d7714c-0ec7-4daa-9d40-3f3d5eafc324/0-4ca794cf10da.png','Kai','Then they called my name. My hands were shaking. Please, just give me something.'),
('265a3faf-51c3-4dc5-bc81-b14f0fc34819/0-94da65e99b32.png','Announcer','Kai. Power level: zero. No ability detected.'),
('1e240ff3-cf4d-40f8-b15c-f17706b4f2f9/0-7adb6eab047c.png','Axel','Zero? Even a little kid has more power than you!'),
('cc62963e-3db5-4c86-99f8-a52e4bbcd41f/0-15f8e8e96cac.png','Mia','Kai, forget what they said. A number does not decide who you are.'),
('2bff2fa5-d8ce-46f7-b49a-e368e9d6b3a6/0-9b033fea1089.png','Kai','That night, I woke up at midnight. Something was wrong. My reflection was staring at me.'),
('VIDEO','Kai','I stood completely still. But my reflection moved. What are you?'),
('2eca662b-a065-4139-a69c-3ebf16765930/0-bdf6bbb1ebab.png','Reflection','You really think you have zero power? The scanner could not measure what you are.'),
('3ed9c768-f922-4c35-8cd0-47d3c68db4a6/0-e2b221ded57f.png','Reflection','Fire. Lightning. Shadow. Your power has no rank. But they already know you exist.'),
('24d74741-0119-432b-a9a0-c7076574ff87/0-ee907a9857e1.png','Hunter','After sixteen years, we finally found you.'),
('24d74741-0119-432b-a9a0-c7076574ff87/0-ee907a9857e1.png','Reflection','Kai! RUN!')]
voices={'Kai':'en-US-GuyNeural','Announcer':'en-US-DavisNeural','Mia':'en-US-JennyNeural','Axel':'en-US-ChristopherNeural','Reflection':'en-US-TonyNeural','Hunter':'en-US-DavisNeural'}
