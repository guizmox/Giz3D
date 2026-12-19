# Shipping a WART3.00 HOG

Install **one game per card**. Extract the entire SD ZIP to the root. The root contains AUTORUN.EXE and a single product directory. The only other file is the HOG inside that directory. PocketHLE images use the same structure.

| Template | Product | Relative archive path |
| --- | --- | --- |
| tactical | GZGA200070 | GZGA200070/RELAY.HOG |
| derby | GZGA200071 | GZGA200071/IRON.HOG |

To assign your own project code at creation, replace the example value with your assigned code.

```sh
python -m giz3d init out/patrol --template tactical --product GZGA211123
python out/patrol/main.py
```

For an existing project edit product in gcr.json, then rebuild. The profile overrides the Game.product default. Codes have the form GZGA followed by six digits. Game(hog="LEVEL.HOG", product="GZGA211123") also works without a profile. Choose an uppercase 8.3 archive name. Leaving hog unset retains the embedded path. Use the generated SD ZIP or VHD. The output folder also contains development reports that do not belong on the card.

Game.build exports the linked archive automatically. Game.compile returns the raw files in result[3]['files'] and the card-relative mapping in result[3]['card']. Pass that mapping as files to preview_ce.run. For extension assets call giz3d.hog.asset(image, kind, data) for immutable bytes. Continue to allocate mutable state through image.add. Names receive a sequence number and data is padded to a four-byte boundary.

The packer uses uncompressed WART3.00 records with per-entry CRC checks during packaging. The player reads the ordered packed data into the zero-filled tail of the PE data section once at launch. DataFiles probes next to the executable, then its product subdirectory, then the SD product directory. A short header check, exact read count and two rolling payload sums detect mismatches before use. Missing or damaged media causes a clean exit. Keep each EXE paired with its own HOG. These banks use compiled offsets and are not hot-swappable.

The HOG contains game geometry, textures, fonts, lighting, pose tables, animations, collision maps, music and effect samples. The EXE retains runtime state, UI strings, code, platform resources and lookup tables. This reduces executable size while retaining resident asset memory. The loader does no per-frame streaming. The desktop test verifies card layout, frame rendering, audio output and the absence of gameplay file reads. Validate boot latency and memory use with a real card.

The packer reuses identical pose tables, shell and model indices, and lighting meshes. Each deformable shell has its own writable vertices. A hit on one car cannot change a different car that uses the same model. Keep the table and channel caches separate as described in [staged geometry](deform.md).
