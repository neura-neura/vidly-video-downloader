<div align="center">
  <img src="./assets/img/icon.png" alt="Vidly - Video Downloader" width="256">
</div>
<h1 align="center">Vidly - Video Downloader</h1>
<div align="center">
  Vidly is a Python-based GUI application designed for personal use to download videos from YouTube and Bilibili (with embedded subtitles in English, Spanish and Simplified Chinese for YouTube videos). It fetches video metadata, displays thumbnails, and supports downloading high-quality videos (up to 1080p for Bilibili) by default. The tool integrates yt-dlp for downloading and ffmpeg for merging, with options for cookies to access restricted content.

  This tool is built for personal video archiving needs, such as saving educational or entertainment content from YouTube and Bilibili.
  
  ⚠️ **NOTE** : This application is currently in BETA version. Although the main functionality is stable, there may be some issues or limitations.
</div>
<br>
<div align="center">
  <img src="./assets/img/screenshot.png" alt="Vidly - Video Downloader GUI screenshot" width="550">
</div>

## Features
- Simple interface: Enter a YouTube or Bilibili video URL to fetch metadata, including title, channel, duration, and thumbnail with fade-in effect.
- Automatic subtitle embedding for YouTube videos: Downloads and embeds subtitles (e.g., auto-generated or available languages) into the video file.
- Platform-specific support: Best video/audio formats for YouTube (MP4) and Bilibili (up to 1080p MP4) by default, with cookies for age-restricted or private content.
- Advanced options: Custom output directory, load cookies files for YouTube/Bilibili, and update yt-dlp directly from the app.
- Progress logging: Real-time console output for download progress, errors, and status updates.
- Theme-aware: Adapts to system light/dark mode with modern styling.
- Settings persistence: Remembers output directory, cookies paths, and UI preferences (show advanced/console).
## Installation
> If you are using the compiled version in [releases](https://github.com/neura-neura/vidly-video-downloader/releases), jump to step 3.
1. Install Python (version 3.8 or higher recommended).
2. Install the necessary libraries via pip:
   ```
   pip install pyqt6
   ```
3. Install yt-dlp and ffmpeg, and ensure they are added to your system's PATH (required for downloading and merging videos).
## Usage
1. Run the program:
   ```
   python script.py
   ```
    Or use the compiled .exe in [releases](https://github.com/neura-neura/vidly-video-downloader).

2. Enter a YouTube or Bilibili video URL in the input field and wait, click "Fetch" (or press Enter) to load metadata.
3. (Optional) In Advanced Options, set output directory, load cookies files for restricted content, or update yt-dlp.
4. Click "Download Video" to start the download process.
5. Monitor progress in the console and open the output directory once complete.

## Notes
- This program is intended for personal use only.
- It supports downloading with subtitles where available, but subtitle availability depends on the video source (only for YouTube videos).
- It embeds English, Spanish and Simplified Chinese subtitles into YouTube videos for personal convenience.
- Cookies files are required for age-restricted YouTube videos or certain Bilibili content; export them from your browser.
- The application handles temporary subtitle files automatically and cleans them up post-download.
- Optimized for YouTube and Bilibili; other platforms are not supported.
## License
This project is for personal use and not licensed for commercial distribution. Feel free to modify for your own needs.