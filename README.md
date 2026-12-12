 <div align="center">

<img src="assets/icons/brand.ico" width="120" alt="Vida Logo" />

# Vida

**Smart Media Downloader**

A modern and lightweight Windows application for downloading videos, extracting audio, and managing media downloads from supported online platforms.

![Platform](https://img.shields.io/badge/Platform-Windows-0078D4)
![Python](https://img.shields.io/badge/Python-PySide6-3776AB)
![Engine](https://img.shields.io/badge/Engine-yt--dlp-8A2BE2)
![Status](https://img.shields.io/badge/Status-Active_Development-orange)

</div>

[English](README.md) | [فارسی](README_FA.md)

---
## 🖥️ Screenshots

Explore Vida's modern interface and experience its simple download workflow.

<div align="center">
  <table>
    <tr>
      <td align="center" width="33%">
        <img src="assets/screenshots/home.png" width="100%" alt="Vida Home Screen" />
        <b>Home</b>
      </td>
      <td align="center" width="33%">
        <img src="assets/screenshots/preview.png" width="100%" alt="Vida Media Preview" />
        <b>Media Preview</b>
      </td>
      <td align="center" width="33%">
        <img src="assets/screenshots/download_complete.png" width="100%" alt="Vida Download Completed" />
        <b>Download Complete</b>
      </td>
    </tr>
  </table>
</div>
## What is Vida?

**Vida** is a modern media downloader designed for Windows 10 and Windows 11.

It provides a simple and intuitive interface for downloading online media without dealing with complicated command-line tools.

Simply paste a media URL, let Vida analyze the content, review the available download options, and choose the format and quality you want.

Vida uses **yt-dlp** as its primary media extraction and downloading engine.

## Why Vida?

Downloading online media should be straightforward.

Traditional download tools often require users to understand complicated options, formats, codecs, and command-line arguments.

Vida aims to simplify this experience through a modern graphical interface that handles media extraction and download configuration.

Its goal is simple:

> Find your media. Choose your quality. Download it.

## How Does It Work?

Vida follows a straightforward workflow:

```text
Paste a Media URL
        ↓
Fetch Media Information
        ↓
Analyze Media Content
        ↓
Display Available Options
        ↓
Choose Format and Quality
        ↓
Start Download
        ↓
Download Completed
```

## Key Features

### Video Downloads

Download videos from platforms supported by yt-dlp.

Depending on the source, available formats and qualities can include:

- Different video resolutions.
- Video with audio.
- Video without audio.
- Available format and codec information.
- Download metadata.

### Audio Extraction

Extract audio from supported video sources.

Vida provides an audio-only download mode, allowing users to download audio without keeping the video stream.

### Media Detection

Vida analyzes extracted metadata to identify the type of content associated with a URL.

Supported detection categories include:

| Media Type | Description |
|---|---|
| Video | Video content with available metadata |
| Image | Image-based content |
| Audio | Audio-only content |
| Mixed | Content containing multiple media types |
| Unknown | Content that cannot be identified with sufficient confidence |

The detection process considers information such as file extensions, codecs, metadata, and content structure.

For multi-entry content, Vida can recursively analyze individual entries rather than relying only on the parent URL.

Detection does not guarantee that every identified media type can currently be downloaded.

### Thumbnail Downloads

Save video thumbnails separately from the original video.

This is useful when you want to keep a preview image without downloading the entire video.

### Download Configuration

Depending on the source, users can configure available download options, including:

- Video quality.
- Audio-only downloads.
- Video with audio.
- Video without audio.
- Available formats.

The options presented depend on the information provided by the source platform.

## User Interface

Vida focuses on a clean, modern, and minimal interface.

The download experience is organized around three main stages:

### 1. Enter URL and Fetch Information

Paste a media URL and request its information.

Vida analyzes the URL and retrieves available media metadata.

### 2. Choose Download Options

Review the extracted information and select the desired download configuration.

### 3. Download Completed

View the result after the download finishes.

The interface is designed to make the process clear without overwhelming users with technical options.

## Technology Stack

Vida is built using:

- **Python** — Core application logic.
- **PySide6** — Graphical user interface.
- **yt-dlp** — Media extraction and downloading.
- **FFmpeg** — Media processing and stream handling where required.

## Supported Platforms

Vida uses yt-dlp to support media extraction from compatible websites and platforms.

The actual availability of content and download formats depends on the source platform, its restrictions, and the extraction capabilities of yt-dlp.

For the latest supported-site information, visit:

[yt-dlp Supported Sites](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md)

## Privacy

Vida is designed to process media URLs locally through its desktop application.

- No remote database is required for the core download workflow.
- Media extraction is performed through the configured downloading engine.
- Internet access is required to retrieve online media.
- Downloaded files are stored on the user's computer.

Network communication with source platforms is necessary for retrieving media information and downloading content.

## Architecture

Vida separates its graphical interface from its media-processing and downloading logic.

```text
                  Vida
                    |
          +---------+---------+
          |                   |
       GUI Layer          Core Layer
          |                   |
     Download Page      Media Detection
          |                   |
     User Options       Metadata Extraction
          |                   |
          +---------+---------+
                    |
               yt-dlp Engine
                    |
             Media Processing
                    |
              Local Storage
```

This structure provides a foundation for improving media detection, download management, and future integrations.

## Installation

### Option 1 — Download the Latest Release

The recommended way to install Vida is through the official GitHub Releases page.

**[Download Vida](https://github.com/PARSAMIRI/Vida/releases)**

### Option 2 — Run from Source

Clone the repository:

```bash
git clone https://github.com/PARSAMIRI/Vida.git
```

Navigate to the project directory:

```bash
cd Vida
```

Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install the project dependencies:

```bash
pip install -r requirements.txt
```

Run the application using the project's entry point.

> Note: The commands above assume that the repository includes a `requirements.txt` file and that the application entry point is configured accordingly.

## Roadmap

Vida is an evolving project. Planned improvements include:

- [ ] Improved media-type detection.
- [ ] Better support for image-based platforms.
- [ ] Original image downloading.
- [ ] Gallery and carousel downloads.
- [ ] More advanced video quality selection.
- [ ] Improved download management.
- [ ] Download history.
- [ ] Multiple simultaneous downloads.
- [ ] Better error handling and diagnostics.
- [ ] More supported platforms.
- [ ] Improved metadata extraction.
- [ ] More advanced media processing.
- [ ] Better user experience and interface refinements.

The roadmap may change as the project develops.

## Bug Reports

Found a problem? Please open a GitHub Issue and include:

- Vida version.
- Windows version.
- Source platform.
- Steps to reproduce the issue.
- Expected behavior.
- Actual behavior.
- Error messages or logs.
- Relevant screenshots.

## Feature Requests

Have an idea for Vida?

Open a Feature Request and describe:

```text
What should Vida do?

Why would this feature be useful?

How should the feature work?
```

Screenshots, examples, and use cases are welcome.

## License

Vida is distributed under the license specified in this repository.

See the [LICENSE](LICENSE) file for details.

## Author

**GitHub — [PARSA MIRI](https://github.com/PARSAMIRI)**

Developer and creator of **Vida**.

⭐ If you find Vida useful, consider giving the repository a star!

---

<div align="center">

**Vida — Your Media, Your Choice.**

Made with ❤️ by Parsa Miri

</div>
