# FolioImpose

A desktop workbench for imposing an approved manuscript into nested single-fold booklets. The bundled job and artwork are synthetic. The app uses Python 3.11 and the standard library. Install Tk with your Python distribution if it is packaged separately (for example, `python3-tk` on Debian). Run from the repository root.

```text
python -B -m folioimpose
python -B -m unittest discover -s tests -v
```

A graphical desktop is required for the app. The tests run without a display or network.

## Review and release the sample

1. Select **Tide Window** in the approved manuscript. It belongs to signature 1, sheet 2, front right. Switch to **Back** and **Folded** to inspect the reverse and the binding order.
2. Use **Sign signature** for signature 1 and signature 2. The latter contains logical pages 9–11 followed by five padding slots.
3. Select logical page 3 and use **Replace selected page** with `samples/tide-window-r2.json`. Page 3 remains in front right on the second sheet. Signature 1 requires a new proof. Signature 2 keeps its approval. **Proof history** opens the original signed artwork and paper geometry. **Current layout** returns to the live project.
4. Sign signature 1 again, review **Preflight**, then choose **Export press package**. The resulting ZIP contains artwork in `imposed.ps` and the associated signed geometry in `manifest.json`. Save the working state with **Save as** and reopen the JSON project later.
5. The alternate material `samples/wide-tide-map-r3.json` exceeds its printable panel and causes preflight to block approval and export. **Paper & fold** lets you change dimensions, edge allowance, device turnover, grain direction, gripper depth and signature capacity.
6. **Orientation** lists every feed direction of the current sheet and marks each fold/grain, gripper and trim check as pass or block. If the loaded direction crosses the grain, use **Rotate paper 90°** in **Paper & fold** to re-impose the same stock turned. `samples/field-notes-rotate-to-grain.json` is fixed this way; `samples/field-notes-gripper-blocked.json` crosses the grain and, once rotated, loses the 200 mm trim to the gripper, so preflight keeps blocking and names the gripper step.

## Grain, gripper and orientation

- `grain` is `width`, `height` or `none` (undeclared). The single fold runs vertically across the sheet width, so a signature is only compliant when the grain runs along the sheet height. Undeclared grain is a warning the proofreader acknowledges by choosing an orientation, not a silent pass.
- `gripper` is the leading-edge strip the press cannot print on. It is honoured in trim placement and vertical centring, and reported separately because a sheet can fit the panel but lose it to the gripper.
- Rotating the stock swaps width and height and swaps the grain axis with them, so the same physical sheet fed turned keeps its grain relative to the fold. Both sides and the folded reading order are re-imposed by the same rules and cross-checked by `reading_order_issues`.
- When no direction complies, preflight reports the first blocking stage (fold/grain, then gripper, then trim) with the fold line and grain named. The current layout is not signed or exported; the previous signed proof stays in **Proof history** and can still be opened and reviewed.
- `grain` and `gripper` are optional in stored snapshots, so existing signed digests remain valid. When a project changes orientation, the previously signed signature drops out of the active set but its snapshot (including the old grain) remains in history.

## Project and press conventions

- V1 JSON projects embed the logical pages, current stock, signed history and the active approval digests. `samples/field-notes-v1-proof-history.json` is a V1 fixture with an active signature 2 proof and a superseded signature 1 proof after changing p03 to r2.
- The device convention starts with the laid-flat front face, origin at top left. Long turnover uses a vertical flip axis. Short turnover uses the horizontal flip axis, so viewing the reverse uses swapped slots and 180° artwork rotation relative to long turnover.
- Printed artwork is synthetic printable ASCII. The PostScript emits each sheet's front then back at media size. Feed orientation follows the manifest's turnover setting. Review duplex and media setup with the press operator.
- The sheet's fold bisects the stock. Trim is centered in the printable half after accounting for the outside allowance. The manifest uses top-left millimetres. PostScript converts them to bottom-left coordinates in printer points.
- Each binding slot appears once on a physical side. Unused end slots are padding. An edit invalidates each changed signature until it is signed again. The last approved artwork remains available in proof history, including after saving and reopening.
