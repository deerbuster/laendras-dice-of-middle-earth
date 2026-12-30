# Laendra's Dice of Middle-earth

## Installation using a manifest URL

1. Ensure Foundry VTT v14 and Dice So Nice 6.4.6 or later are installed.
2. In Foundry Setup, open **Add-on Modules > Install Module**.
3. Enter the following manifest URL:

   ```
   https://raw.githubusercontent.com/deerbuster/laendras-dice-of-middle-earth/main/module.json
   ```

4. Select **Install**, then enable Dice So Nice and **Laendra's Dice of Middle-earth** in your world.
5. Open **3D Dice Settings > Appearance**, select **Global**, and choose a collection under **Dice Pack** (called **Dice Presets (Faces)** in older versions). Enable **Show more dice types** to view all 19 supported dice types, then save your settings. If per-die appearance overrides exist, select the desired collection for those dice as well.

## Manual ZIP installation

1. Download the module ZIP from the [latest release](https://github.com/deerbuster/laendras-dice-of-middle-earth/releases/latest).
2. Close Foundry VTT or stop the server.
3. Extract the ZIP into your Foundry user data `Data/modules` directory. Verify that `module.json` is at `Data/modules/laendras-dice-of-middle-earth/module.json`.
4. Restart Foundry, open your world and enable Dice So Nice and **Laendra's Dice of Middle-earth** under Manage Modules.
5. Select your collection in **3D Dice Settings > Appearance** as described above.
