# Aster OS 6.12 for the HY300 T08

## Install on this Mac

Keep the Aster folder and its sibling work directory in their original project. The signed update uses the Aster 4.2 package and signing key. On the same trusted Wi-Fi, turn on the HY300, open Aster Home and finish any calibration in progress. Double-click **Install Aster OS.command**. It expects the authorized HY300 at 192.168.1.212. It checks the device, records eight offsets, installs in place, checks them again and restarts the Mac remote helper. Refresh the paired phone page afterward.

Aster OS is a launcher and control interface over the existing Android firmware. Android handles joining networks, pairing Bluetooth devices, input method consent, some volume and power overlays, and the boot sequence. The original settings and launcher are retained.

## Seat offset

After saving a ceiling seam calibration, open Alignment → Advanced controls → Adjust. The slider blends the wall normal at 0% with the sightline through the chart centre at 100%. Aster normalizes the blended direction and uses gravity to construct perpendicular horizontal and vertical axes. The percentage controls correction strength, not a physical distance. Horizontal and vertical offsets move the centre in 1280 × 720 projector pixels. Aster fits the largest 16:9 rectangle with a ten-pixel margin and maps the result back to the panel.

Reset returns the sliders to the last saved values. In Home-only mode Save for Aster stores the geometry on the projector. On this calibrated T08, **Apply to all apps** maps the seat frame through the saved factory geometry in **Before all apps**. Aster drives the manual menu and verifies all eight offsets. Keep the projector still and avoid the remote until the grid returns. The hardware correction applies to Android apps. Aster skips its own saved transform while this profile is active. HDMI and protected playback need separate checks. Select **Before all apps** under Saved positions to restore the previous offsets and Home transform.

This mode depends on the paired Mac helper and its calibrated profile pair. With no matching profiles, release previews the Home-only correction. Recalibrate after moving the projector or changing factory geometry.

## Phone controls in 6.12

Tap the red power icon in the paired phone remote and confirm **Power off**. The Mac helper requests Android shutdown, including while another app is open. The phone confirms dispatch only. Use the physical button to turn the projector back on. The helper rejects power requests during calibration.

These additions need the paired Mac helper. Tested with simulated responses only. Use a trusted private network. The remote uses plain HTTP. Keep passwords and codes out of both typing modes.

- Picture reads six settings from the T08 QZ vendor service. Release a slider to apply it. Undo restores the previous verified value during this page session. If verification fails, read again before retrying. Hardware compatibility and channel mapping need a live check.
- Zoom reads the reported overscan percentage. Open Aster Home before using the factory settings shortcut. Record the starting value before adjusting.
- Fast keys tries a persistent Android virtual input device. Ordinary buttons can fall back to standard key events. Trackpad and live typing require virtual input support. Tap to click and use two fingers to scroll. Live typing supports printable US ASCII. The helper closes idle virtual input after 90 seconds.

Design references include [FastProjector](https://github.com/shaaz1000/fastprojector) and [HY300 projector research](https://github.com/carlosbrito92/hy300-projector-re). This update leaves firmware, system apps and sleep settings in place.

## SmartFit for a smaller room

Choose **Alignment → SmartFit**, or refresh the phone remote and open **Calibrate → SmartFit** with Aster in front. When the saved Aster scale is 100%, the preview aims for about 90% combined width if the factory zoom is available. For example, 90% factory zoom and 100% Aster scale give an estimated 90% width. Aster cannot enlarge the picture beyond the factory setting. With unknown zoom the default preview uses 90% of the current picture. Left and Right adjust the preview from 85% to 100%. OK saves the size for Aster. Back cancels. Select 100% and save to reset. The full-size measurement grid, calibration chart and manual edge preview remain unscaled so that measurements are consistent. SmartFit is separate from saved corner profiles. Text sharpening follows the scaled position within Aster. This cannot refocus a lens or change other apps.

New positions include any reported factory zoom, aspect, projection mode, automatic keystone state and firmware ID. Restore stops if a recorded value changes or becomes unavailable. Return to the original settings or make a new profile. Legacy profiles lack these checks. Keep the Mac helper up to date alongside the APK and refresh the phone page after updating.

Press Menu on the SmartFit preview or tap **Play a local video at this size**. Choose a file in the projector's Android file picker. Playback depends on a compatible picker and decoder. Up and Down resize this playback session. OK toggles pause, Left and Right seek ten seconds and Back closes. Videos retain their aspect ratio. Black margins and digital resizing can reduce usable resolution. Compare actual fine details from the same seat.

For YouTube, CastBay or HDMI, use the phone shortcut to open the factory projection settings and look for Screen Zoom. Record the starting setting first. Use 100% in Aster to avoid double scaling. Verify each source separately. Factory zoom support and real-world optical improvement are unverified. SmartFit never writes keystone settings.

## Use the projector remote

* **Alignment → Fine-tune by eye** previews the four edge changes on the grid. Choose the visually longer edge. Right or OK shortens it. Left expands it within the available travel. Choose Step to switch between 2 and 6 units. Apply and press OK again to confirm, or use Back to cancel. The preview is approximate. The Mac helper reads the settings, drives the blue factory screen and checks the result. Wait until the grid returns before using the remote. If interrupted, open the phone remote to check status and Undo.
* **Alignment → Saved positions** reads your Mac profiles. Choose a position and press OK twice to restore it. The phone can save and remove named profiles. The last session's Main seat and Before top trim profiles are on the Mac.
* **Control center → Keyboard** lets you preview an English keyboard before enabling it. The preview clears on close. To use it in Android, enable Aster Keyboard in system settings and choose it from the input method picker. To switch back, pick the previous keyboard. Some apps have their own input screen.
* **Control center → Power** sends Android's standby request through the Mac after confirmation. Standby support depends on the firmware. Use the physical remote for reliable power control.
* **Control center → System → Recovery** toggles an optional Mac check, off by default. While enabled the helper checks the foreground window every seven seconds. If the original launcher stays in front and Aster remains the default, it attempts to return to Aster at most once a minute. Choosing Original home from Aster allows that visit. Turning recovery off or stopping the helper stops the check.
* **Control center → System** also includes Android settings and access to the factory controls. Restore Home.command on this Mac returns the default Home role to the vendor launcher.

## Verification

Signed and tested offline on an Android 11 simulation and a simulated phone remote. The included screenshots show the simulation. The actual projector still needs installation and verification of its hardware controls, standby and keyboard integration.

## Pair a phone

Press Home on the projector. On the same trusted Wi-Fi, scan the QR next to Pair phone and type the eight digits shown there. If you have an old DIRECT tab open, reload it once. The new header reads ASTER OS. The current address is http://192.168.1.212:8788/ and Direct.png opens that same page. Use the code displayed live. Scanning alone leaves the card on Home until a phone authenticates.

The page remembers pairing in that browser. The card should reappear about 32 seconds after the last active phone stops sending heartbeats. Tapping Disconnect clears that browser's token. Open Phone on the projector to show the code again or press OK there to disable the direct remote and revoke all direct pairings. Press OK again to get a fresh code.

* **Full remote** means the Mac helper is available. Use the same page for system navigation, including Home and Back in CastBay and projection settings.
* **Aster controls** means the projector is handling launcher controls itself. Keep the Mac awake and logged in with the helper running for control across other apps.
* **Mac offline** means another app has focus and the relay is unavailable. Press the physical Home button to return to Aster. If needed, run Stop Remote.command and then Start Remote.command on the Mac. After a projector reboot reconnect ADB through Start Remote.command and accept the Mac prompt if shown.

These remotes use local HTTP. Keep the PIN and network private. Phone.png is the separate legacy Mac-only remote with an embedded access key. Stop Remote.command turns off the Mac service and relay, independently of direct pairing. Never forward ports 5555, 8787 or 8788 to the internet. The helper is scoped to the projector address above. If that address changes, rescan the on-screen QR and update the Mac scripts. Keep the project folders together.

## Calibrate from your phone

If Home already looks right and other apps look skewed, open **Calibrate → Saved → Save Aster Home layout**. Select the new position to transfer the saved Home shape to the projector. This shortcut appears only when a Home correction is available. If a corner exceeds the T08 travel limit of 250, the helper tries centred enlargements up to 25% and labels the saved position with the size change.

For a new scan, open **Calibrate** on the phone remote with the Mac helper awake. No reset is needed for a new guided scan.

1. Tap **Show chart** and wait for the blue border.
2. Choose an original upright 1× photo from your seat. Include the ceiling seam above the chart. Choose the original iPhone JPEG so Aster can use gravity.
3. Check the four yellow dots and drag any that miss the blue corners.
4. Mark two widely separated points on the seam where the projection wall meets the ceiling. The seam can be far above the picture. Check the white line. **Mark again** resets both points. With iPhone sensor data, Aster corrects for camera perspective. **Photo only** matches the apparent seam slope without measuring wall level. If full wall alignment exceeds hardware travel, Aster previews the first fit in 5% steps toward the seat, up to 50%, and shows the mix before saving. If those fits fail, Aster can preview an **Approximate fit** within corner limits. Check the dashed outline before saving. Choose **From my seat** to skip the seam.
5. Check the dashed preview, name your position and tap **Save**.

**Saved** opens with the new position first. Tap **Select** to apply its stored hardware corners across apps. Wait for the grid before touching the remote. Saving alone leaves hardware unchanged. A changed tilt or display setting may require a fresh scan.

### Advanced controls

Open **Advanced controls** from step 1 for the previous manual workflow.

1. Keep the Mac logged in and awake. Open Aster Home once after an update, refresh the phone remote and choose **Calibrate · 邊位修正**. Full remote should appear. If the address changes, use the QR shown on the projector. The legacy Mac-only remote has no camera controls.
2. In **Adjust**, expand **Projector sensor** and wait for Stable. The X and Y readings are relative to the accelerometer mount. They detect tilt changes, including some bumps, while the panel is open. A match is a suggestion. The same tilt can occur at a different distance or direction.
3. In **Saved**, save a named profile before repositioning. If all-app correction is active, restore **Before all apps** to start a new scan. In **Scan**, **Show chart** displays a cyan frame and 144 targets. From your normal seat, hold the phone upright at 1× for ceiling alignment. Include all four corners, with a small margin. Face the wall as squarely as you can. Avoid overexposure, motion and shadows.
4. Tap **Take photo** or **Choose photo** and use a current shot of this chart. The browser analyses the image locally. On iOS the system camera opens for a still capture. There is no continuous camera permission or image upload. Use JPEG if your browser cannot decode the chosen file.
5. Check the four dots and drag them to the outside corners if needed. For **Mark ceiling seam**, use an original upright portrait 4:3 iPhone JPEG from the 1× rear camera with sensor metadata. Tap two widely separated points along the horizontal ceiling seam on the projection wall. This assumes a vertical wall. **Photo level** uses the phone roll when available, otherwise the photo edges. Choose this for a level phone or **Keep angle** to preserve the direction of the centre line at your chosen rotation. The dashed outline shows the Aster Home target. **Square from seat** previews it. Use the raw chart photographed at eye level from your usual seat. Press OK to save or Back to cancel. For a sloping frame, choose **Preview rotation** if the phone was level. Use **Rotate picture** to adjust the angle by eye. **Save for Aster** stores the angle and size. Aster reduces the width to keep the corners visible. The calibration chart and test grid stay full size for measuring the projector. Other apps and HDMI use the projector settings. The dashed rectangle shows the target. If the corners are at their limits, adjust the projector and take a fresh photo. This estimates a 16:9 shape from your camera viewpoint. It cannot independently recover the true wall plane. A tilted camera, ultrawide lens or distorted photo can bias the result.
6. **Apply one pass** asks for confirmation. Each axis changes by at most 28 units per camera pass. Leave Auto off and let the Mac drive the factory corner panel. If automatic entry fails, open Projection → Keystone Correction → Manual Down Keystonecorrection and retry. The helper reads the selected corner and checks each group of moves. A stop can leave intermediate values. Use **Undo** or **Before phone calibration** to recover. An interrupted correction should be inspected before another pass.
7. Tap **Test grid** and check the white outer border and circle from your seat. **Offsets verified** means the firmware retained the requested settings. A square-looking photo alone cannot confirm the shape on the wall.
8. The detail map uses local contrast transitions on the tilted bars. Grey is unreadable. Use the focus wheel and retake the same view to compare edge and centre scores. **Enhance text** applies a bounded stroke and alpha sharpening to smaller Aster labels using nearby measured detail. **Original text** resets it. Adjust focus first, then rescan and save your preferred result. This does not filter HDMI, Android system menus or other apps.

### Fine-tune by eye

Open **Calibrate → Test grid**. The phone opens **Fine-tune by eye**. Sit in your usual spot and choose the shape of the outer white frame. For example, **Top wider** brings both ends of the top edge in and keeps the bottom corners fixed. Choose **Fine · 2** for a small correction or **Small · 6** for a larger one. Confirm once and leave the phone page open. The blue factory screen appears briefly. Keep your hands off the controls until the grid returns. If you leave the page, tap Test grid again once the adjustment has finished.

Each change moves the two ends equally in firmware steps and stops at the first travel limit. Check the result from your seat before another adjustment. Tap **Undo** in Saved positions to reverse the last change. Save a named profile before experimenting with several changes. To check whether the picture itself is rectangular, compare opposite edge lengths and the two diagonals directly on the wall with a piece of string.

Named profiles store tilt, eight corner offsets and the current text map on this Mac. Restoring one changes projector geometry and Aster text. The initial profiles have original text. Profiles remain in the paired installation's work directory. Preserve that directory with the source files. There is no automatic adjustment while watching video. Keep the trusted Wi-Fi requirement in mind when using the HTTP remote.

## Phone typing and app shortcuts

Refresh the paired remote at http://192.168.1.212:8788/ once after upgrading. With Full remote active, select a text box on the projector, tap Keyboard on the phone, type and press Send. Enter is a separate button. English letters, numbers, spaces and common punctuation are supported up to 120 characters. Use Test field to practise and Back to dismiss it. Some apps use custom text boxes that ignore Android keyboard events. Never send passwords or verification codes through this HTTP interface.

The first row holds up to five favorite apps. Existing shortcuts keep their slots. Select **+ Add app** to fill an empty slot. Highlight a favorite and press Menu to change or remove it. Selecting an already pinned app swaps its position with the selected slot. Removing a pin leaves the app installed.

Refresh the paired web remote once after updating. Favorites appear above the D-pad with names and icons from the projector. Tap to launch. To edit, tap **Edit**, choose a slot and use the D-pad to select an app on the projected screen. The phone checks for changes every few seconds while visible. The separate legacy Mac remote does not show these shortcuts.

YouTube opens the [official Android TV listing](https://play.google.com/store/apps/details?id=com.google.android.youtube.tv) until installed. To check for a Play Store update after signing in, see [Google Play Help](https://support.google.com/googleplay/answer/15747876?hl=en).

## 邊位修正

1. Open Alignment or tap Test grid. Check from directly in front of the wall. The outer white frame should be visible on every side. The inner green frame helps show cropping.
2. Physically centre and level the projector first. Aim squarely at the wall. Minimise digital correction to preserve detail.
3. Choose Alignment → Factory controls → Keystone Correction for the original editor. Manual correction is currently active. Enabling Auto replaces the calibrated profile. If the edges stay uneven and the unit is stationary, check for manual four-point adjustment with Auto off. Move the offending corner a small step at a time and reopen Test grid to check. Re-enable Auto if manual adjustment is unavailable or worse.
4. Check that cells look square and the circle looks round. For equal cropping on all sides check Screen Zoom. Blurry edges also need physical focus and alignment.

Original-keystone.txt records the initial readings for reference. Calibrated-keystone.txt records the applied manual profile. The firmware is unchanged.

## Media and sound

Open AirPlay to use CastBay (HY300). The Mac detected its AirPlay service. Mirroring is set to 30 fps with Auto selecting 720p and H.264. Press Down during casting for playback statistics. Miracast and the original launcher are under Control center. Performance reports Aster frames, memory, storage and thermal status.

Audio starts with Dialogue selected. Select Original to turn off Aster audio processing. Night limits peaks. Effects depend on Android mixing and may be bypassed by HDMI or direct playback. No system-wide lip-sync change was made.

## Optional Mac camera calibration

The saved manual profile is tuned for the Mac camera viewpoint. If the projector moves, place the Mac facing the wall from the desired viewing position. Keep all four corners visible with margin, no occlusion and a level, stationary Mac. The camera must see a large blue correction panel against a contrasting background. Leave automatic correction off. Open Projection → Keystone Correction → Manual Down Keystonecorrection on the projector, then run Auto Calibrate.command on this Mac. Do not press remote keys during adjustment. The command uses temporary stills, saves starting values in last-offsets.txt, checks the active corner and limits changes per pass. It attempts up to four adjustment passes, then shows the grid. Inspect the result. If it stops mid-run, earlier changes may remain. To return to the built-in calibration, enable Auto. There is no continuous camera service.

Manual offsets in order top left, top right, bottom right, bottom left are (59,130), (63,130), (0,96), (0,77). Short OK cycles corners. Avoid long OK, which resets them.


## Firmware compatibility

This unit reports T08, H713 (sun50iw12p1), Android 11 API 30, build UI_Veng.projector.20240718.153405, security patch 2022-02-05, 32-bit ARM user space, 15,269,888 eMMC sectors and a locked bootloader. The Wi-Fi device on wlan0 is C8A1:0082 using aicwf_sdio. The [H713 Linux T08 profile](https://github.com/well0nez/allwinner-h713-linux/blob/main/boards/hy300-t08/README.md) lists 5449:0145. The model name alone is insufficient to choose a replacement image.

The [Linux project](https://github.com/well0nez/allwinner-h713-linux) depends on original board firmware and display data. Preserve those components and a tested recovery path before any OS replacement. These settings snapshots are not a full flash backup. [Android GSI requirements](https://source.android.com/docs/core/tests/vts/gsi) include an unlocked device and the installation process wipes data. No firmware was installed. No factory packages were disabled.

## Build

The Android project uses the Android SDK, JDK, and locally cached ZXing Core 3.5.3 for QR generation. See assets/ZXing-LICENSE.txt. The signing key and helper credentials stay outside the output directory. Keep the original signing key for in-place updates.
