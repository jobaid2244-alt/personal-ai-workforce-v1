# Mirror Awakening • V4 prototype

This Windows build renders 240 frames at 720 × 1280 and 24 fps. The standalone C# renderer uses the CPU to draw a procedural 3D bedroom, articulated character and a separate reflection pass. It needs no game installation, cloud account, asset download or API key. All paths below are relative to the repository root.

## Requirements

- Windows x64 with the .NET Framework C# compiler and Python 3.10 or newer with NumPy and Pillow. Streamlit is optional for the review page.
- The approved private narration at `voice/8.wav` for the sound mix. This file is excluded from the public source. Use the original 4.70–4.80 second mono 44.1 kHz, 16-bit PCM recording. The script splits it at fixed phrase boundaries.
- A local MP4 encoder for the final export. The production run used the existing Windows Media Foundation helper at `encode/mux709.exe`, which is not bundled in this source release. Without that helper, the exporter calls `ffmpeg` on PATH with libx264 and AAC. This fallback has not been verified in the production environment.

## Compile and check the visuals

Run these commands in PowerShell. The visual proof works independently of the audio file and video encoder.

```powershell
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $compiler /nologo /optimize+ /out:v4\kai.exe v4\Kai.cs
if ($LASTEXITCODE -ne 0) { throw 'Renderer compilation failed' }
python v4/check.py
```

Inspect `proof4.jpg` for the mirrored walk, independent hand movement, purple eyes and retreat. This sheet samples twelve frames directly from the renderer. It does not test the encoded movie.

## Mix and export

These commands overwrite previous generated files of the same names. Keep the recording and generated media local.

```powershell
python v4/sound.py
if ($LASTEXITCODE -ne 0) { throw 'Audio generation failed' }
python v4/export.py
```

The mixer writes `mirror.wav` and `Mirror.srt`. The exporter draws captions into `Mirror_Awakening_V4.mp4`. If Segoe UI Black is unavailable, point the `MIRROR_FONT` environment variable at a local TrueType font before export. Check the decoded video for 240 frames, 10 seconds of playback and three clearly audible lines.

## Optional local review

Run `streamlit run v4/preview.py --server.address 127.0.0.1` with the existing `APP_PASSWORD` secret or environment variable. This separate password-protected page plays a selected MP4 and displays its metadata. It does not launch rendering, modify the original dashboard or publish media.
