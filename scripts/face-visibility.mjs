/** Dice So Nice 6.4.6 material hooks for the One Ring polyhedral collection only. */
const prefix = "One Ring dark numeral outline";
export function isFaceMaterial(material) {
    return (material.name ?? "").startsWith("Gold face numerals") || (material.name ?? "").startsWith(prefix) || /^(Ivy leaves \| revised|Erebor \| revised|One Ring \| revised rear-masked bevel)/.test(material.name ?? "");
}
export function markFaceMaterial(type, material) {
    if (!["d2","dc","d4","d6","d3","df","d8","d10","d5","d100","d1000","d10000","d12","d14","d7","d16","d20","d24","d30"].includes(type) || !isFaceMaterial(material)) return;
    // Isolate this program from ordinary ring and glass materials, even before
    // DSN derives its shader-source hash during beforeShaderCompile.
    material.customProgramCacheKey = () => "laendras-dice-of-middle-earth.one-ring-face-mask-v033";
}
export function maskRearFaces(shader, material, type) {
    if (!["d2","dc","d4","d6","d3","df","d8","d10","d5","d100","d1000","d10000","d12","d14","d7","d16","d20","d24","d30"].includes(type) || !isFaceMaterial(material)) return;
    const vertexAnchor = "#include <project_vertex>";
    const fragmentAnchor = "#include <clipping_planes_fragment>";
    if (!shader.vertexShader.includes(vertexAnchor) || !shader.fragmentShader.includes(fragmentAnchor)) {
        console.warn("Laendra's Dice of Middle-earth | Unsupported numeral shader; rear-face mask not applied.");
        return;
    }
    shader.vertexShader = `
        attribute vec3 _face_normal;
        varying vec3 vOneRingFaceNormal;
        ${shader.vertexShader}
    `.replace(vertexAnchor, `
// The face normal, not the curved glyph's own shading normal, defines visibility.
${vertexAnchor}
vOneRingFaceNormal = normalize(normalMatrix * _face_normal);
`);
    shader.fragmentShader = `
        varying vec3 vOneRingFaceNormal;
        ${shader.fragmentShader}
    `.replace(fragmentAnchor, `
${fragmentAnchor}
vec3 oneRingView = isOrthographic ? vec3(0.0, 0.0, 1.0) : normalize(vViewPosition);
float oneRingFacing = dot(normalize(vOneRingFaceNormal), oneRingView);
// Fully remove rear-facing labels; smoothly dither a narrow grazing-angle band.
// Discard rather than alpha blend, so far labels contribute neither color nor depth.
float oneRingCoverage = smoothstep(0.055, 0.22, oneRingFacing);
float oneRingDither = fract(52.9829189 * fract(dot(floor(gl_FragCoord.xy), vec2(0.06711056, 0.00583715))));
if (oneRingCoverage <= oneRingDither) discard;
`);
}
export function configureFaceVisibility(system) {
    system.registerProcessMaterialCallback(markFaceMaterial);
    system.registerBeforeShaderCompileCallback(maskRearFaces);
}
