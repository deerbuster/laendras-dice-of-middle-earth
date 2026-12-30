import {LANDMARKS} from "./landmarks.mjs";
import {RIVENDELL_SYSTEM_ID} from "./rivendell.mjs";
import {KHAZAD_SYSTEM_ID} from "./khazad.mjs";
import {DiceSystem} from "../../dice-so-nice/api.js";
import {registerPreviewFilter} from "./preview-filter.mjs";
import {ID, SYSTEM_ID, register} from "./register.mjs";
let status = "waiting";
  Hooks.once("init", () => {
    registerPreviewFilter();
    game.modules.get(ID).api = {get status(){return status;}, systemId:SYSTEM_ID, khazadSystemId:KHAZAD_SYSTEM_ID, rivendellSystemId:RIVENDELL_SYSTEM_ID, landmarkSystems:LANDMARKS.map(p=>p.systemId)};
  });
  Hooks.once("diceSoNiceReady", async (dice3d) => {
    if (status !== "waiting") return;
    status = "loading";
    try {
      await register(dice3d, DiceSystem);
      status = "ready";
      console.info(ID + " | Five complete Middle-earth dice collections registered", SYSTEM_ID, KHAZAD_SYSTEM_ID, RIVENDELL_SYSTEM_ID);
    } catch(error) {
      status = "error";
      console.error(ID + " | collection registration failed", error);
      ui.notifications?.error("Laendra's Dice of Middle-earth collection failed to load. See the browser console.");
    }
  });
