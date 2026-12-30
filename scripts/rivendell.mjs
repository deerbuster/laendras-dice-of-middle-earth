import {TYPES,isExtended,specialtyShape} from "./extended.mjs";
import {ID, TITLE} from "./identity.mjs";
import {shapes} from "./collection-shapes.mjs";
export const RIVENDELL_SYSTEM_ID = ID + ".rivendell";
export const RIVENDELL_TYPES = TYPES;
export const RIVENDELL_MODEL = `modules/${ID}/assets/rivendell-d20-v070.glb`;

export function applyMoonlight(type, material, appearance) {
    if (!RIVENDELL_TYPES.includes(type) || !material.emissiveMap) return;
    const setting = appearance?.systemSettings?.moonlight;
    const intensity = setting == null || setting === "" ? 0.65 : Number(setting);
    material.emissiveIntensity = Number.isFinite(intensity) ? Math.min(2, Math.max(0, intensity)) : 0.65;
}
export function registerRivendell(dice3d, DiceSystem, colliderName) {
    const system = new DiceSystem(RIVENDELL_SYSTEM_ID, "Rivendell", "default", TITLE);
    system.addSettingRange({id:"moonlight",name:"Moonlight shimmer",defaultValue:0.65,min:0,max:2,step:0.05});
    system.registerProcessMaterialCallback(applyMoonlight);
    dice3d.addSystem(system);
    for (const type of RIVENDELL_TYPES) {
        const shape = isExtended(type)?specialtyShape(type,shapes):["d2","dc","d4"].includes(type) ? null : type === "d20" ? colliderName :
            shapes[type === "df" ? "d6" : type === "d100" ? "d10" : type].name;
        const modelFile = type === "d20" ? RIVENDELL_MODEL :
            `modules/${ID}/assets/rivendell-${type}-${isExtended(type)?"extended":["d2","dc","df"].includes(type)?"special":"v071"}.glb`;
        dice3d.addDicePreset({type,modelFile,system:RIVENDELL_SYSTEM_ID},shape);
    }
    return system;
}
