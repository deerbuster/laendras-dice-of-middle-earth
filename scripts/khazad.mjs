import {ID,TITLE} from "./identity.mjs";
import {shapes} from "./collection-shapes.mjs";
export const KHAZAD_SYSTEM_ID = ID + ".khazad-dum";
export const KHAZAD_TYPES = Object.freeze(["d2","dc","d4","d6","df","d8","d10","d100","d12","d20"]);
export const KHAZAD_MODEL = `modules/${ID}/assets/khazad-dum-d20-v051.glb`;

export function applyForgeGlow(type, material, appearance) {
    if (!KHAZAD_TYPES.includes(type) || !material.emissiveMap) return;
    const setting = appearance?.systemSettings?.forgeGlow;
    const intensity = setting == null || setting === "" ? 0.8 : Number(setting);
    material.emissiveIntensity = Number.isFinite(intensity) ? Math.min(2, Math.max(0, intensity)) : 0.8;
}
export function registerKhazad(dice3d, DiceSystem, colliderName) {
    const system = new DiceSystem(KHAZAD_SYSTEM_ID, "Khazad-dûm", "default", TITLE);
    system.addSettingRange({id:"forgeGlow",name:"Forge glow",defaultValue:0.8,min:0,max:2,step:0.1});
    system.registerProcessMaterialCallback(applyForgeGlow);
    dice3d.addSystem(system);
    // Match the proven standard/native and custom One Ring collider shapes.
    for (const type of KHAZAD_TYPES) {
        const shape = ["d2","dc","d4"].includes(type) ? null : type === "d20" ? colliderName :
            shapes[type === "df" ? "d6" : type === "d100" ? "d10" : type].name;
        const modelFile = type === "d20" ? KHAZAD_MODEL :
            `modules/${ID}/assets/khazad-dum-${type}-${["d2","dc","df"].includes(type)?"special":"v060"}.glb`;
        dice3d.addDicePreset({type,modelFile,system:KHAZAD_SYSTEM_ID},shape);
    }
    return system;
}
