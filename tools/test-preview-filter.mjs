import assert from "node:assert/strict";
import {filterPreviewConfig, installPreviewFilter, COLLECTION_TYPES, registerPreviewFilter, SETTING} from "../scripts/preview-filter.mjs";
import {SYSTEM_ID, ID} from "../scripts/register.mjs";
import {KHAZAD_SYSTEM_ID,KHAZAD_TYPES} from "../scripts/khazad.mjs";
const all=["d2","dc","d4","d6","df","d8","d10","d100","d12","d20","d30"];
const standard={role:"basic",appearance:{global:{system:"standard"}},dieTypes:null};
const one={role:"basic",appearance:{global:{system:SYSTEM_ID}},dieTypes:null};
const khazad={...one,appearance:{global:{system:KHAZAD_SYSTEM_ID}}};
assert.deepEqual(filterPreviewConfig(khazad).dieTypes,[...KHAZAD_TYPES]);
const snapshot=structuredClone(one);
assert.deepEqual(filterPreviewConfig(one).dieTypes,[...COLLECTION_TYPES]);
assert.deepEqual(one,snapshot);
assert.equal(filterPreviewConfig(standard),standard);
assert.equal(filterPreviewConfig(one,false),one);
const narrow={...one,dieTypes:["d4","d100","dc"]};
assert.deepEqual(filterPreviewConfig(narrow).dieTypes,["d4","d100","dc"]);
assert.deepEqual(narrow.dieTypes,["d4","d100","dc"]);
const incompatible={...one,dieTypes:["d30"]};
assert.equal(filterPreviewConfig(incompatible),incompatible);
const role={...one,role:"damage"};
assert.equal(filterPreviewConfig(role),role);
// Simulates the actual 6.4.6 showcase's optional whitelist.
const calls=[];
function makeView(){
    return {diceList:all.map(userData=>({userData})),async showcase(config){
        assert.equal(this,view);
        calls.push(config);
        const filtered=Array.isArray(config.dieTypes)&&config.dieTypes.length
            ? all.filter(type=>config.dieTypes.includes(type)) : all;
        this.diceList=filtered.map(userData=>({userData}));
        return filtered;
    }};
}
const view=makeView();
let config=one,enabled=true;
const app={id:"dice-config",isUser:true,showcaseView:view,getShowcaseAppearance:()=>config};
assert.equal(installPreviewFilter(app,()=>enabled),true);
assert.equal(installPreviewFilter(app,()=>enabled),false);
assert.equal(calls.length,1);
assert.deepEqual(view.diceList.map(d=>d.userData),all.filter(d=>COLLECTION_TYPES.includes(d)));
config=khazad;
await view.showcase(config);
assert.deepEqual(view.diceList.map(d=>d.userData),all.filter(d=>KHAZAD_TYPES.includes(d)));
config=standard;
await view.showcase(config);
assert.deepEqual(view.diceList.map(d=>d.userData),all);
config=one;
await view.showcase(config);
assert.deepEqual(view.diceList.map(d=>d.userData),all.filter(d=>COLLECTION_TYPES.includes(d)));
enabled=false;
await view.showcase(config);
assert.deepEqual(view.diceList.map(d=>d.userData),all);
assert.equal(installPreviewFilter({id:"dice-config-actor",isUser:false,showcaseView:makeView()}),false);
assert.equal(installPreviewFilter({id:"dice-config",isUser:true,showcaseView:null}),false);
// Mock settings/hook registration.
let settings,handlers={};
globalThis.game={settings:{register(...args){settings=args;},get:()=>true}};
globalThis.Hooks={on(name,fn){handlers[name]=fn;}};
registerPreviewFilter();
assert.equal(settings[0],ID);assert.equal(settings[1],SETTING);
assert.equal(settings[2].scope,"client");assert.equal(settings[2].default,true);
assert.equal(typeof handlers.renderDiceConfig,"function");
assert.equal(typeof handlers.renderApplicationV2,"function");
console.log("Preview filter: matching collection, unthemed/standard restore, role whitelist, disabled option, one-time instance wrapping, and settings hooks passed.");
