# VoxLingo AI Website v2

## Deploy
GitHub Pages cannot run Python APIs. Deploy this whole repository as a Docker Web Service on Render (or another Python/Docker host):
1. Upload all files and the `static` folder to the GitHub repository root.
2. Create a Render Web Service connected to this repository.
3. Choose Docker runtime and deploy.
4. Open the Render service URL, not the GitHub Pages URL.

## Local run
Install Python 3.11+ and FFmpeg, then run:
`pip install -r requirements.txt`
`uvicorn app:app --host 0.0.0.0 --port 8000`
Open http://127.0.0.1:8000.

## Limitations
This prototype replaces original audio with a single translated narration. It does not yet provide speaker cloning, perfect lip-sync, word-level timing, or subtitles. First run downloads the speech model; CPU processing may be slow. Jobs are held in memory and files on local disk, so production needs a persistent job queue, object storage, authentication, rate limits, cleanup and monitoring. Review third-party translation/TTS terms before commercial use.
