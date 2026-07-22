<img width="320" height="180" alt="lrfToMp4Switcher_Logo" src="https://github.com/user-attachments/assets/6b064ee3-280c-4ff8-9a0d-753bc63038be" />


# DJI Proxy Switcher

A Blender add-on for the **Video Sequence Editor (VSE)** — Blender's video editing workspace.

Download it from Blender Extensions over here : https://extensions.blender.org/add-ons/dji-proxy-switcher/

DJI Proxy Switcher automates the tedious process of swapping proxy footage for high-resolution masters in the VSE.

DJI cameras record a lightweight LRF proxy alongside a full-res MP4. Edit with the proxy, then switch to the master for export — one click, no manual rescaling, no broken keyframes.

## Features

* **One-click**: swap between proxy and high-res clips instantly (LRF ↔ MP4 by default)
* **Flexible**: configure any file extensions in Add-on Preferences — not limited to LRF/MP4
* **Accurate**: dynamic resolution detection reads each file's real resolution, no fixed 720p/4K assumption
* **Consistent**: automatically corrects scale, position, and crop — including keyframed animation
* **Selective**: works on all clips or only the ones you select
* **Visible**: live clip counter right in the panel
* **Bilingual**: English and French interface

## Requirements

* Proxy and high-res files must be located in the same folder, sharing the same filename (differing only by extension)

## How to Use

1. Open the Video Sequence Editor
2. Press N to open the sidebar
3. Go to the DJI Tools tab
4. (Optional) In Add-on Preferences, set your proxy/high-res extensions if not using LRF/MP4
5. (Optional) Enable Selected only to process specific clips
6. Click Proxy → High res to switch to full resolution before export
7. Click High res → Proxy to revert to proxies for continued editing

## Workflow

Edit with proxies → lock your cut → switch to high-res → export.
