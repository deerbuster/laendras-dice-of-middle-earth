import {LANDMARKS,LANDMARK_TYPES} from "./landmarks.mjs";
import {RIVENDELL_SYSTEM_ID, RIVENDELL_TYPES} from "./rivendell.mjs";
import {KHAZAD_SYSTEM_ID, KHAZAD_TYPES} from "./khazad.mjs";
import {ID, SYSTEM_ID, PRESETS} from "./register.mjs";

export const SETTING = "hideUnthemedPreviewDice";
export const COLLECTION_TYPES = Object.freeze(PRESETS.map(p => p.type));
const collectionTypes = new Map([[SYSTEM_ID, COLLECTION_TYPES], [KHAZAD_SYSTEM_ID, KHAZAD_TYPES], [RIVENDELL_SYSTEM_ID, RIVENDELL_TYPES], ...LANDMARKS.map(p=>[p.systemId,LANDMARK_TYPES])]);
const installed = new WeakSet();

/**
 * Scope the filter to basic user appearance with this collection as the
 * global preset. Do not mutate the input, stored appearance, role whitelist,
 * DSN dice registry, physics, or Roll terms.
 */
export function filterPreviewConfig(config, enabled = true) {
    if (!enabled || !config || (config.role != null && config.role !== "basic") ||
        !collectionTypes.has(config.appearance?.global?.system)) return config;
    const types = collectionTypes.get(config.appearance.global.system);
    const allowed = new Set(types);

    const existing = Array.isArray(config.dieTypes) && config.dieTypes.length
        ? config.dieTypes : null;
    const dieTypes = existing ? existing.filter(type => allowed.has(type)) : [...types];
    // In DSN 6.4.6 an empty whitelist means "no filter", not an empty view.
    // If another add-on supplied an incompatible list, respect that list.
    if (!dieTypes.length) return config;
    return {...config, dieTypes};
}

/**
 * The 6.4.6 showcase accepts config.dieTypes; it is not a public per-preset
 * hook. Wrap only the specific user-config showcase instance via Foundry's
 * render hook. The wrapper is removed with the window; no prototype changes.
 */
export function installPreviewFilter(app, enabled = () => true, report = console.warn) {
    if (!app || app.id !== "dice-config" || app.isUser !== true) return false;
    const view = app.showcaseView;
    if (!view || typeof view.showcase !== "function" || installed.has(view)) return false;
    const original = view.showcase;
    try {
        view.showcase = function(config, ...rest) {
            return original.call(this, filterPreviewConfig(config, enabled()), ...rest);
        };
        installed.add(view);
    } catch (err) {
        report("Laendra's Dice of Middle-earth | Preview filter could not be installed; using standard preview.", err);
        return false;
    }
    // The first render hook runs after DSN builds the preview. Refresh once if
    // the current global preset belongs to us and there are extras on screen.
    // Future DSN onApply calls automatically flow through the wrapper.
    try {
        const config = app.getShowcaseAppearance?.();
        const filtered = filterPreviewConfig(config, enabled());
        const visible = view.diceList;
        if (filtered !== config && Array.isArray(visible) &&
            visible.some(die => !filtered.dieTypes.includes(die.userData))) {
            Promise.resolve(view.showcase(config)).catch(err => {
                report("Laendra's Dice of Middle-earth | Preview refresh failed; reopen dice settings.", err);
            });
        }
    } catch (err) {
        report("Laendra's Dice of Middle-earth | Initial preview refresh unavailable; select the preset again.", err);
    }
    return true;
}

export function registerPreviewFilter() {
    game.settings.register(ID, SETTING, {
        name: "Show only matching dice in preview",
        hint: "When a Middle-earth collection is the global dice preset, hide unthemed dice in the 3D appearance preview only. All dice stay available for rolls and other presets. Reopen 3D Dice Settings after changing this option.",
        scope: "client",
        config: true,
        type: Boolean,
        default: true
    });
    const enabled = () => game.settings.get(ID, SETTING);
    const onRender = app => installPreviewFilter(app, enabled);
    // Specific hook plus generic AppV2 fallback; WeakSet prevents duplicate wrapping.
    Hooks.on("renderDiceConfig", onRender);
    Hooks.on("renderApplicationV2", onRender);
}
