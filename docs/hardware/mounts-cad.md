# Mounts and CAD

No mount is designed yet. The Pi 5 has booted on the bench (Stage 0). The chassis and case are not part of that record. Dimensions below that come from a listing or a datasheet are starting points. Confirm them on the received parts before a model is frozen. Hole coordinates are not copied onto this page.

## Constraints

**Case.** The ordered cooler is the Armor Fan Case (RPI5-ARC-FA), not the official Active Cooler. The fan case changes the top envelope and the way the 40-pin header is reached. Measure the case with the Pi installed — fan face and header face — before modeling a mast foot. Case envelope: **TBD**.

**Lidar plane.** The LD19 scan is one plane. Anything that stays in that plane (cable, case screw, track, sprocket) is a permanent return. Put the optical center above the tracks on a mast, with a full 360° clear. Published chassis envelope is 225 × 220 × 108 mm (ROB0128 listing). Optical-center height: **TBD**.

The order lists lidar pitch as 0–2°. A rigid mast with no shim will bake that tilt into `laser_frame`. Leave a shim or a slot. Shim thickness: **TBD**.

The lidar cable is fixed to the body. The optics spin inside. Route the cable so it never enters the scan plane. There is no slip ring to design.

Align the LD19 housing **0° forward arrow** with chassis `+X`. If the cable forces a rotated mount, record the counter-clockwise yaw in radians and pass `laser_yaw:=<rad>` at launch. Do not leave a silent 90° or 180° rotation for Stage 4 to discover.

**Driver.** MDD3A datasheet figure: board about 48.26 × 41.66 mm, four ø3 mm holes on a 43.18 × 36.58 mm pattern. Confirm that figure on the received board before it drives a print. Do not machine from this paragraph alone.

**Pi mounting holes.** Use the Raspberry Pi 5 mechanical drawing. This page does not repeat hole pitch.

## Material

Prints are PLA. Infill, perimeters, and layer height are **TBD**. No enclosure or driver-tab temperature has been measured. The heat sources next to a printed part are the Pi (inside the fan case) and the MDD3A. If either softens PLA once both are under load, the material changes. That measurement does not exist yet.

ROS URDF units are meters. A glTF exported in millimeters is 1000× large in a meter scene. Write the unit on the export. Do not leave it implicit.

## Measurements before CAD freeze

- [ ] Fan-case envelope recorded with the Pi installed, header side and fan side.
- [ ] LD19 cable exit direction recorded, and confirmed clear of the scan plane at the intended mast height.
- [ ] Optical-center height above the track tops chosen and written down.
- [ ] Shim or slot range recorded against the 0–2° vendor pitch.
- [ ] MDD3A hole pattern checked on the board against the datasheet figure.
- [ ] Export unit (mm or m) written next to the `.glb` file name.

## Interactive preview

No `.glb` is checked in. Drop exports in `docs/assets/models/`.

<div class="nomad-model-stage">
  <p>No <code>.glb</code> in the tree yet. Export a mount, put it in <code>docs/assets/models/</code>, and enable the template below.</p>
</div>

The block is the preview template. It stays commented so a missing file does not 404. `camera-controls` turns on orbit. `exposure` is a viewer default, not a measured material. `touch-action="pan-y"` keeps vertical page scroll.

This page is served as `/hardware/mounts-cad/`. From that URL the model is `../../assets/models/<name>.glb`. A root-absolute `/assets/...` path misses the `/nomad/` prefix on GitHub Pages. The `<model-viewer>` script is the Google-hosted 3.5.0 build and loads only after you uncomment it.

```html
<!--
  1. Export binary glTF into docs/assets/models/.
     Record millimeters vs meters. URDF is meters.
  2. Relative URL from /hardware/mounts-cad/ :
     ../../assets/models/<name>.glb
  3. Remove this comment so the elements are live.
-->
<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js"></script>
<model-viewer
  class="nomad-model-viewer"
  src="../../assets/models/ld19-mast.glb"
  alt="LD19 mast mount"
  camera-controls
  touch-action="pan-y"
  shadow-intensity="0.4"
  exposure="1"
  loading="lazy">
</model-viewer>
```
