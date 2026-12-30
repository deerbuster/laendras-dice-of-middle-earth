import {TYPES,EXTENDED_TYPES,specialtyShape} from "./extended.mjs";
import {registerLandmarks} from "./landmarks.mjs";
import {registerRivendell} from "./rivendell.mjs";
import {registerKhazad} from "./khazad.mjs";
import {configureFaceVisibility} from "./face-visibility.mjs";
import {shape} from "./shape.mjs";
import {shapes} from "./collection-shapes.mjs";
import {ID,TITLE} from "./identity.mjs";
export {ID};
export const SYSTEM_ID = ID + ".one-ring";
const originalPresets = [
  {type:"d2",shape:null},
  {type:"dc",shape:null},
  {type:"d4",shape:null},
  {type:"d6",shape:shapes.d6.name},
  {type:"df",shape:shapes.d6.name},
  {type:"d8",shape:shapes.d8.name},
  {type:"d10",shape:shapes.d10.name},
  {type:"d100",shape:shapes.d10.name},
  {type:"d12",shape:shapes.d12.name},
  {type:"d20",shape:shape.name}
].map(p=>({...p,modelFile:`modules/${ID}/assets/one-ring-${p.type}-${["d2","dc","df"].includes(p.type)?"special":"v072"}.glb`}));
export const PRESETS = TYPES.map(type=>originalPresets.find(p=>p.type===type)??{
 type,shape:specialtyShape(type,shapes),modelFile:`modules/${ID}/assets/one-ring-${type}-extended.glb`
});
export async function register(dice3d, DiceSystem) {
  if (typeof dice3d.addDiceShape !== "function") throw new Error("Dice So Nice custom physics API unavailable.");
  for (const s of [shape,...Object.values(shapes)]) {
    if (!dice3d.addDiceShape(s)) throw new Error("Dice So Nice rejected collider: "+s.name);
  }
  const system = new DiceSystem(SYSTEM_ID, "The One Ring", "default", TITLE);
  configureFaceVisibility(system);
  dice3d.addSystem(system);
  // DSN 6.4.6 adds presets synchronously. Register all before leaving the hook.
  for (const {type,modelFile,shape} of PRESETS) {
    dice3d.addDicePreset({type,modelFile,system:SYSTEM_ID},shape);
  }
  registerKhazad(dice3d, DiceSystem, shape.name);
  registerRivendell(dice3d, DiceSystem, shape.name);
  registerLandmarks(dice3d,DiceSystem,shape.name);
}
