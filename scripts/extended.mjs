/** Additional native DSN scoring shapes and themed model paths. */
export const TYPES = Object.freeze(["d2","dc","d4","d6","d3","df","d8","d10","d5","d100","d1000","d10000","d12","d14","d7","d16","d20","d24","d30"]);
export const EXTENDED_TYPES = Object.freeze(["d3","d5","d7","d14","d16","d24","d30","d1000","d10000"]);
export const isExtended = type => EXTENDED_TYPES.includes(type);
export function specialtyShape(type,shapes){
  if(type==="d3")return shapes.d6.name;
  if(["d5","d1000","d10000"].includes(type))return shapes.d10.name;
  // D7 is native D14; D14, D16, D24, D30 use DSN's native shape definitions.
  return null;
}
