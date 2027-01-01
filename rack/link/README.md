# Duet Rack Link

Turn **Link** on in the specific rack you want to edit. Give each instance a clear label, such as *Snare parallel* or *Main keys*. The commands below address plug-ins loaded **inside** that instance. Existing mixer inserts outside the rack stay independent. No server or account is required.

**Duet Rack FX** has six effect slots. **Duet Rack Instrument** takes a MIDI instrument in slot 1 followed by five effects. A plug-in must be installed, authorized and listed in the local catalog. Some instruments, including UVI Player, need a sound selected in their own editor first.

## First connection

Use PowerShell in the `Link` folder with Python 3.12. Check the ID, role and label against the intended project. Substitute the actual ID for `aabc1234` in the examples. The CLI accepts a complete ID or a unique prefix of at least four characters. Each new session or instance may have a different ID.

```powershell
py -3.12 .\rack.py list
$rack = 'aabc1234'
py -3.12 .\rack.py show $rack
py -3.12 .\rack.py label $rack 'Snare parallel'
py -3.12 .\rack.py catalog 'Focusrite'
py -3.12 .\rack.py catalog 'Waves' --role effect
```

Catalog searches match partial text. Loading requires the exact plug-in name or the full VST3 identifier shown by the search. Use the identifier when names repeat across WaveShell versions. A catalog match indicates discovery, and a separate load test confirms a plug-in can run.

## Try parallel compression

Choose an empty FX slot first. The following commands target slot 1 on **Duet Rack FX**. The initial `--dry-run` checks the request locally. The second load sends it. Inspect the published control names and values before making adjustments.

```powershell
$compressor = 'Focusrite Red 3 Compressor'
py -3.12 .\rack.py load $rack 1 $compressor --expected empty --dry-run
py -3.12 .\rack.py load $rack 1 $compressor --expected empty
py -3.12 .\rack.py show $rack 1
py -3.12 .\rack.py set $rack 1 Blend=0.35 Threshold=0.5 --expected $compressor
py -3.12 .\rack.py map $rack 1 Blend --expected $compressor
py -3.12 .\rack.py bypass $rack 1 on --expected $compressor
py -3.12 .\rack.py bypass $rack 1 off --expected $compressor
```

- Values use the plug-in's normalized 0–1 range. The read-back shows the vendor's displayed amount. Check it, especially for switches, stepped controls, logarithmic frequencies and time constants. Choose the final snare settings by ear in the mix.
- Use a parameter ID or exact name. Put assignments with spaces inside quotes. For example, `'Output Gain=0.48'`. A duplicate control name requires its ID. `show $rack 1 --filter gain` narrows the list.
- Each slot exposes one macro for DAW automation. Here, FL's **Slot 1 Macro** drives Blend. Use `unmap $rack 1` to disconnect it. Reassigning the macro also changes what any existing automation for that macro affects.
- To add space, put a wet reverb or delay in a separate FX rack on a send channel and route the desired tracks in FL. Rack commands affect its slots only.

## Inspect a Waves processor

In an empty slot on **Duet Rack FX**, use the stereo version for a stereo bus. Here slot 2 is unused. Wait for loading to finish. The installed SSLComp Stereo exposes its threshold as `Thresh`. This example takes the threshold to −4.5 dB and makeup to 0 dB on the tested WaveShell 10 version. Check the read-back on your version.

```powershell
$ssl = 'SSLComp Stereo'
py -3.12 .\rack.py load $rack 2 $ssl --expected empty
py -3.12 .\rack.py show $rack 2
py -3.12 .\rack.py set $rack 2 Thresh=0.35 Makeup=0.25 --expected $ssl
py -3.12 .\rack.py map $rack 2 Thresh --expected $ssl
```

## Start with DX Keys

Use an empty **Duet Rack Instrument** instance with its own Link ID. Choose a preset for the matching plug-in. Importing replaces its current patch, so save a version first if it contains edits.

```powershell
$keys = 'bbcc2345'
py -3.12 .\rack.py imports
py -3.12 .\rack.py load $keys 1 'UVI Player' --expected empty
py -3.12 .\rack.py import $keys 1 'DX Keys' --expected 'UVI Player'
py -3.12 .\rack.py show $keys 1 --filter Macro
```

On this program, the first four macros control cutoff, resonance, delay mix and reverb mix. Verify the names after the bank finishes loading. A new native preset belongs in `%LOCALAPPDATA%\Duet Lab\Rack\imports` with a simple filename and the `.vstpreset` extension. Only import presets you trust. Supply the name without the extension to the command.

## Keep a version before changing the chain

```powershell
py -3.12 .\rack.py save $rack 'Snare 01'
py -3.12 .\rack.py presets --role effect
py -3.12 .\rack.py recall $rack 'Snare 01' --replace
```

Chain presets live in `%LOCALAPPDATA%\Duet Lab\Rack\presets\<role>`. Use a new name for each saved version, with 1–64 English letters, numbers, spaces, dashes or underscores. A recall into occupied slots requires `--replace`. Removing or overwriting a single occupied slot requires `--expected` with its current name or identifier, for example `remove $rack 1 --expected $compressor`. Use the full identifier to guard a particular version. Saving an FL project and saving a named chain are independent actions.

## Reliable agent control

- Append `--json` for automation. A successful change returns a matching acknowledgement and the current state. A parameter change also returns `readback`. A zero exit status with `--dry-run` means only that local validation passed.
- Prefer a complete ID, `--expected` and an explicit revision for edits. For example, `$s = py -3.12 .\rack.py show $rack --json | ConvertFrom-Json` followed by `py -3.12 .\rack.py set $s.id 1 Blend=0.4 --expected $compressor --revision $s.revision`. Read the new revision after each change.
- Changes need a fresh state file, an enabled Link switch, an unchanged revision and an idle command queue. The CLI never replaces a pending command. Local state older than five seconds is ignored.
- If a command times out, check the open plug-in for a dialog and inspect the state again. The command may already have taken effect. Do not retry blindly. The acknowledgement timeout is 120 seconds for loading, recalling and importing, and 25 seconds otherwise. Use `--timeout 180` for a large chain. The first Waves load may take a while.
- If the catalog is missing or a new VST3 is absent, refresh the local index with the scanner in the adjacent `catalog` folder.
- The CLI and rack exchange local files under `%LOCALAPPDATA%\Duet Lab\Rack\live`. Anyone running software in this Windows account may be able to read or edit them. Keep Link off when you are done.
