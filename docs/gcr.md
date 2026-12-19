# Gizmondo build review

## Boot order for every Giz3D game

1. Show Gizmondo Games first. GCR draft 0.3 §4.5 requires at least two seconds before the user may skip it.
2. **Every game using Giz3D must display the Giz3D title card immediately after Gizmondo Games.** This is Giz3D project policy. Only the project owner can approve the artwork for inclusion in the repository.
3. Continue to subsequent publisher screens or the game front end.

Artwork approval is pending. The starter executables currently launch straight into gameplay and require both screens before release. No duration or skip rule has been set for the engine card.

## What happens at build time

The reference documents are the Gizmondo Certification Requirements draft 0.3 (25 May 2005) and the Gizmondo Developer’s Guide labelled V1.5 on its cover (internal footers say V1.4, 1 June 2005). The guide describes platform integration. The GCR specifies the user-facing checks. The review runs on the host by default and adds no ARM instructions.

A newly generated project has a gcr.json beside main.py. Edit that file before compiling. The following development example deliberately leaves the product code unassigned.

```json
{
  "title": "Cold Relay",
  "publisher": "Independent",
  "version": [0, 1, 0, 0],
  "product": null,
  "save_title": null,
  "strict_identity": false
}
```

- Title and publisher become FileDescription, ProductName and CompanyName where applicable. FileVersion uses all four integers. The game version is independent of the engine package version.
- Use stages 0.1, 0.2 and 0.3 for alpha, beta and master candidate respectively. Show the zero-padded build on the front end for alpha and beta, then in Options for a master candidate. The engine cannot verify visible text.
- Set product to your assigned code. The validator uses GZGA and six digits following the submission example. It cannot verify assignment. The configured code selects the optional data directory in both disk formats. A conflicting explicit directory fails the export.
- Set save_title to the short title used by FlashPair and pass the same product code when creating that pair. The checker looks for both full UTF-16 paths. It never writes a save or changes your existing storage scheme.
- Set strict_identity to true to reject an unassigned code, the default publisher and nonstandard development numbering before linking. Malformed fields always fail. Other findings remain warnings.

Game.compile, Game.build and scene.build accept profile=path. With no explicit path they read gcr.json from the process working directory when present. Without a file they preserve legacy metadata and report missing details. After linking, result[3]['gcr'] contains the review. A successful project.export of this result adds gcr-report.json next to layout.json. Failed validation raises an exception. Raw ce_image.link calls and arbitrary third-party PE files bypass the profile.

## Review boundaries

The linker compares the actual PE resource directory with the expected encoding. Assembly labels and named events provide evidence of hooks only. The packaging check compares SD and FAT16 contents. The report lists manual checks across all twelve GCR sections. Treat warnings about the stock scene as integration tasks, including when a project supplies its own UI.

| Topic | What remains to verify |
| --- | --- |
| GCR §§1, 4 and guide §2.3 | Time loading and progress UI. Boot from read-only SD. For external data, probe the EXE folder, its product subfolder, then the SD product folder. Provide the appropriate licensed graphics driver set in the system folder for distribution. The stock exporter omits it. |
| GCR §§2–5 and guide §§2.6–2.7 | Home opens pause with a confirmed return to menu. Power must finish rendering and switch to the shell power menu, including from the title. Alarm stays reserved. Volume needs OS master controls, a level display and hold-to-mute. Test brightness, text margins, all menus and five-hour soak cases on hardware. |
| GCR §6 and guide §2.2 | Use Flash Disk/MyGames with code and title in both directory and filenames. Check first boot, full disk, continuing without saving, cancelling and destructive confirmations. |
| GCR §§7–9 and guide §§2.3.2, 5 and 6.1 | Test unread notifications and the Inbox, SD removal and reinsertion, low and critical alerts, foreground restoration, glFinish before display power-down and idle prevention. |
| GCR §§10–12 | Test double consent before sending position and Bluetooth flight mode, cancellation and disconnects if used. Section 12 leaves GPRS undefined. |

This review covers Giz3D builds. A game with its own linker or a vendored earlier engine needs explicit integration. No build report constitutes certification.
